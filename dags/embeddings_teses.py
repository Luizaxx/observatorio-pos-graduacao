"""
DAG de embeddings: prepara a busca semântica do catálogo de teses e dissertações.

    gerar_embeddings  ->  criar_indice

- É disparada quando a transform_dbt atualiza ouro.dim_teses.
- Cada trabalho do último ano-base (ou dos últimos EMBEDDINGS_ANOS anos-base) vira
  um vetor a partir do título, das palavras-chave e do começo do resumo
  (embeddings_utils.texto_para_embedding), com o multilingual-e5-small, um modelo
  open source que roda em CPU (fastembed/ONNX). O modelo é baixado uma vez para
  data/modelos e compartilhado com o painel, que usa o mesmo modelo nas consultas.
- É incremental: só calcula trabalhos que ainda não têm vetor, com texto alterado
  (hash_texto da dim_teses) ou gerados por outro modelo; trabalhos fora do recorte
  são apagados. Grava em lotes, então uma execução interrompida continua de onde parou.
- Os vetores ficam em busca.teses_embeddings (pgvector, halfvec), fora dos schemas
  do dbt, com um índice HNSW para a busca por similaridade de cosseno.
- O fastembed roda num venv próprio da imagem, como o dbt, para não misturar
  dependências com o Airflow.
"""

from __future__ import annotations

import os

import pendulum
from airflow.decorators import dag, task

from datasets import OURO_DIM_TESES

EMBEDDINGS_PYTHON = os.getenv("EMBEDDINGS_PYTHON", "/home/airflow/embeddings-venv/bin/python")
DAGS_DIR = os.path.dirname(os.path.abspath(__file__))
WAREHOUSE_CONN = os.getenv(
    "WAREHOUSE_CONN", "postgresql+psycopg2://obs:obs@postgres:5432/observatorio"
).replace("+psycopg2", "")
MODELO = os.getenv("EMBEDDINGS_MODELO", "intfloat/multilingual-e5-small")
# quantos anos-base, a partir do mais recente, entram na busca
ANOS = int(os.getenv("EMBEDDINGS_ANOS", "1"))
PASTA_MODELOS = os.getenv("EMBEDDINGS_CACHE", "/opt/airflow/data/modelos")


@dag(
    dag_id="embeddings_teses",
    description="Embeddings das teses e dissertações para a busca semântica",
    schedule=[OURO_DIM_TESES],
    start_date=pendulum.datetime(2026, 1, 1, tz="America/Sao_Paulo"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": pendulum.duration(minutes=5)},
    tags=["busca", "embeddings", "ouro"],
)
def embeddings_teses():
    # O corpo roda no venv dos embeddings: só enxerga os argumentos e o que importar.
    @task.external_python(python=EMBEDDINGS_PYTHON, expect_airflow=False)
    def gerar_embeddings(
        conn_str: str, modelo: str, anos: int, pasta_modelos: str, dags_dir: str
    ) -> int:
        import logging
        import sys
        import time

        import psycopg2
        from fastembed import TextEmbedding
        from psycopg2.extras import execute_values

        sys.path.insert(0, dags_dir)
        from embeddings_utils import (
            identificador_modelo,
            registrar_modelo,
            texto_para_embedding,
            vetor_pgvector,
        )

        log = logging.getLogger("embeddings_teses")
        logging.basicConfig(level=logging.INFO)
        lote = 2000
        versao = identificador_modelo(modelo)

        conn = psycopg2.connect(conn_str)
        cur = conn.cursor()
        cur.execute("select to_regclass('ouro.dim_teses')")
        if cur.fetchone()[0] is None:
            log.warning("ouro.dim_teses não existe: rode a ingestão de teses e a transform_dbt")
            return 0

        registrar_modelo(modelo)
        embedder = TextEmbedding(modelo, cache_dir=pasta_modelos)
        dimensao = len(next(iter(embedder.embed(["teste"]))))

        cur.execute("create extension if not exists vector")
        cur.execute("create schema if not exists busca")
        # se o modelo mudou de dimensão, os vetores antigos não servem mais
        cur.execute(
            """
            select format_type(atttypid, atttypmod)
            from pg_attribute
            where attrelid = to_regclass('busca.teses_embeddings') and attname = 'embedding'
            """
        )
        tipo = cur.fetchone()
        if tipo and tipo[0] != f"halfvec({dimensao})":
            log.warning("Dimensão mudou (%s -> %d): recriando a tabela", tipo[0], dimensao)
            cur.execute("drop table busca.teses_embeddings")
        cur.execute(
            f"""
            create table if not exists busca.teses_embeddings (
                id_producao bigint primary key,
                hash_texto  text not null,
                modelo      text not null,
                embedding   halfvec({dimensao}) not null,
                gerado_em   timestamptz not null default now()
            )
            """
        )
        cur.execute("select max(ano_base) - %s + 1 from ouro.dim_teses", (anos,))
        primeiro_ano = cur.fetchone()[0]
        # trabalhos que saíram da base ou do recorte de anos
        cur.execute(
            """
            delete from busca.teses_embeddings e
            where not exists (
                select 1 from ouro.dim_teses d
                where d.id_producao = e.id_producao and d.ano_base >= %s
            )
            """,
            (primeiro_ano,),
        )
        log.info("%d embeddings fora do recorte apagados", cur.rowcount)
        conn.commit()

        pendentes_sql = """
            from ouro.dim_teses d
            left join busca.teses_embeddings e using (id_producao)
            where d.ano_base >= %(primeiro_ano)s
              and (e.id_producao is null
                   or e.hash_texto <> d.hash_texto
                   or e.modelo <> %(versao)s)
        """
        params = {"versao": versao, "primeiro_ano": primeiro_ano}
        cur.execute(f"select count(*) {pendentes_sql}", params)
        total = cur.fetchone()[0]
        log.info("%d trabalhos a partir de %d para calcular com %s", total, primeiro_ano, versao)

        feitos, inicio = 0, time.monotonic()
        while True:
            cur.execute(
                f"""
                select d.id_producao, d.hash_texto, d.titulo, d.palavras_chave, d.resumo
                {pendentes_sql}
                order by d.id_producao
                limit %(lote)s
                """,
                {**params, "lote": lote},
            )
            linhas = cur.fetchall()
            if not linhas:
                break
            textos = [texto_para_embedding(t, p, r) for _, _, t, p, r in linhas]
            vetores = embedder.embed(textos, batch_size=32)
            execute_values(
                cur,
                """
                insert into busca.teses_embeddings (id_producao, hash_texto, modelo, embedding)
                values %s
                on conflict (id_producao) do update set
                    hash_texto = excluded.hash_texto,
                    modelo     = excluded.modelo,
                    embedding  = excluded.embedding,
                    gerado_em  = now()
                """,
                [
                    (id_, hash_, versao, vetor_pgvector(v))
                    for (id_, hash_, *_), v in zip(linhas, vetores, strict=True)
                ],
                template="(%s, %s, %s, %s::halfvec)",
            )
            conn.commit()
            feitos += len(linhas)
            ritmo = feitos / (time.monotonic() - inicio)
            log.info(
                "%d de %d (%.0f por segundo, faltam uns %.0f minutos)",
                feitos, total, ritmo, (total - feitos) / ritmo / 60,
            )

        conn.close()
        return feitos

    @task
    def criar_indice(calculados: int | None) -> None:
        """O índice HNSW é criado depois da primeira carga (bem mais rápido do que
        mantê-lo durante milhares de inserções) e depois só é atualizado."""
        import logging

        import psycopg2

        log = logging.getLogger(__name__)
        with psycopg2.connect(WAREHOUSE_CONN) as conn, conn.cursor() as cur:
            cur.execute("select to_regclass('busca.teses_embeddings')")
            if cur.fetchone()[0] is None:
                log.warning("busca.teses_embeddings ainda não existe")
                return
            cur.execute("set maintenance_work_mem = '512MB'")
            cur.execute(
                """
                create index if not exists teses_embeddings_hnsw
                on busca.teses_embeddings using hnsw (embedding halfvec_cosine_ops)
                """
            )
            cur.execute("analyze busca.teses_embeddings")
            cur.execute("select count(*) from busca.teses_embeddings")
            log.info(
                "%s embeddings calculados nesta execução; %s no total",
                calculados, cur.fetchone()[0],
            )

    criar_indice(
        gerar_embeddings(
            conn_str=WAREHOUSE_CONN,
            modelo=MODELO,
            anos=ANOS,
            pasta_modelos=PASTA_MODELOS,
            dags_dir=DAGS_DIR,
        )
    )


embeddings_teses()
