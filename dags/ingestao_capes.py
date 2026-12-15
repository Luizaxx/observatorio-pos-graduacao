"""
Fluxo de ingestão comum aos conjuntos de dados da CAPES (Plataforma Sucupira).

    descobrir_recursos -> baixar_para_lake (mapeada, 1 task por arquivo)
                       -> carregar_bronze -> validar_bronze

- Os arquivos são descobertos via API CKAN do portal de dados abertos da CAPES,
  então novos anos publicados entram no pipeline sem mudar código.
- Cada CSV vai da CAPES direto para a zona raw do data lake (MinIO), em streaming,
  sem passar pelo disco do Airflow: raw/capes/<conjunto>/<arquivo>.csv.
- A bronze é carregada a partir do lake (carga_bronze.py): todas as colunas como
  texto, mais metadados de carga, numa única transação.
- Ao final, validar_bronze atualiza o Dataset da tabela, o que dispara a transform_dbt.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

import pendulum
import requests
from airflow.datasets import Dataset
from airflow.decorators import dag, task

from capes_utils import filtrar_csvs
from carga_bronze import carregar_bronze as carregar_do_lake
from datalake import chave_raw, enviar_ao_lake, metadados_de_origem, tamanho_no_lake, uri_s3

log = logging.getLogger(__name__)

CKAN_API = os.getenv("CAPES_CKAN_API", "https://dadosabertos.capes.gov.br/api/3/action")
WAREHOUSE_CONN = os.getenv(
    "WAREHOUSE_CONN", "postgresql+psycopg2://obs:obs@postgres:5432/observatorio"
)
# conexão do Airflow com o MinIO (AIRFLOW_CONN_DATALAKE no docker-compose)
DATALAKE_CONN_ID = os.getenv("DATALAKE_CONN_ID", "datalake")
DATALAKE_BUCKET = os.getenv("DATALAKE_BUCKET", "datalake")
BRONZE_SCHEMA = "bronze"
HTTP_TIMEOUT = 120


def _cliente_s3():
    from airflow.providers.amazon.aws.hooks.s3 import S3Hook

    return S3Hook(aws_conn_id=DATALAKE_CONN_ID).get_conn()


def criar_dag_ingestao(
    *, dag_id: str, descricao: str, dataset_ckan: str, tabela: str, dataset: Dataset
):
    """Cria a DAG que leva um conjunto de dados da CAPES para bronze.<tabela>."""
    conjunto = tabela.removeprefix("capes_")
    tabela_bronze = f"{BRONZE_SCHEMA}.{tabela}"

    @dag(
        dag_id=dag_id,
        description=descricao,
        schedule="@weekly",
        start_date=pendulum.datetime(2026, 1, 1, tz="America/Sao_Paulo"),
        catchup=False,
        max_active_runs=1,
        default_args={"retries": 2, "retry_delay": pendulum.duration(minutes=5)},
        tags=["capes", "bronze", "ingestao"],
    )
    def ingestao():
        @task
        def descobrir_recursos() -> list[dict]:
            resp = requests.get(
                f"{CKAN_API}/package_show", params={"id": dataset_ckan}, timeout=HTTP_TIMEOUT
            )
            resp.raise_for_status()
            csvs = filtrar_csvs(resp.json()["result"]["resources"])
            if not csvs:
                raise ValueError(f"Nenhum CSV encontrado no dataset {dataset_ckan}")
            log.info("%d arquivos CSV encontrados: %s", len(csvs), [c["nome"] for c in csvs])
            return csvs

        # O servidor da CAPES derruba conexões longas e não aceita Range, então
        # não dá para retomar: a task tenta de novo, com poucos downloads por vez.
        @task(
            retries=6,
            retry_delay=pendulum.duration(minutes=1),
            max_active_tis_per_dagrun=2,
        )
        def baixar_para_lake(recurso: dict) -> str:
            s3 = _cliente_s3()
            chave = chave_raw(conjunto, recurso["nome"])
            destino = uri_s3(DATALAKE_BUCKET, chave)
            cabeca = requests.head(recurso["url"], allow_redirects=True, timeout=HTTP_TIMEOUT)
            cabeca.raise_for_status()
            tamanho = cabeca.headers.get("Content-Length")
            tamanho = int(tamanho) if tamanho else None
            if tamanho and tamanho_no_lake(s3, DATALAKE_BUCKET, chave) == tamanho:
                log.info("%s já está no lake (%.1f MB); download pulado", destino, tamanho / 1e6)
                return chave

            # o download vai em partes direto para o lake; se a conexão cair, o
            # envio é abortado e o objeto anterior, se houver, continua lá
            with requests.get(
                recurso["url"],
                stream=True,
                timeout=HTTP_TIMEOUT,
                headers={"Accept-Encoding": "identity"},
            ) as resp:
                resp.raise_for_status()
                enviados = enviar_ao_lake(
                    s3,
                    DATALAKE_BUCKET,
                    chave,
                    resp.raw,
                    tamanho,
                    metadados_de_origem(recurso["url"], datetime.now(timezone.utc)),
                )
            log.info("Enviado %s (%.1f MB)", destino, enviados / 1e6)
            return chave

        @task
        def carregar_bronze(chaves: list[str]) -> int:
            from sqlalchemy import create_engine

            conn = create_engine(WAREHOUSE_CONN).raw_connection()
            try:
                return carregar_do_lake(
                    conn, _cliente_s3(), DATALAKE_BUCKET, list(chaves), tabela_bronze
                )
            finally:
                conn.close()

        # ao terminar com sucesso, atualiza o Dataset e dispara a DAG transform_dbt
        @task(outlets=[dataset])
        def validar_bronze(linhas_carregadas: int) -> None:
            from sqlalchemy import create_engine, text

            with create_engine(WAREHOUSE_CONN).connect() as conn:
                linhas = conn.execute(text(f"SELECT COUNT(*) FROM {tabela_bronze}")).scalar_one()
                por_arquivo = conn.execute(
                    text(
                        f"SELECT _arquivo_origem, COUNT(*) FROM {tabela_bronze} "
                        "GROUP BY 1 ORDER BY 1"
                    )
                ).all()

            if linhas == 0 or linhas != linhas_carregadas:
                raise ValueError(
                    f"Validação falhou: esperado {linhas_carregadas}, encontrado {linhas}"
                )
            for arquivo, qtd in por_arquivo:
                log.info("  %s -> %d linhas", arquivo, qtd)
            log.info("Validação OK: %d linhas em %s", linhas, tabela_bronze)

        recursos = descobrir_recursos()
        chaves = baixar_para_lake.expand(recurso=recursos)
        validar_bronze(carregar_bronze(chaves))

    return ingestao()
