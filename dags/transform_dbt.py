"""
DAG de transformação: roda o projeto dbt (bronze -> prata -> ouro).

É disparada automaticamente quando qualquer DAG de ingestão atualiza a bronze
(programas, discentes ou teses). Se duas ingestões terminarem perto uma da outra,
o Airflow junta os eventos numa execução só.

O `dbt build` executa modelos e testes na ordem do grafo; se algum teste falhar,
a DAG falha e os modelos que dependem dele não são atualizados. Fontes que ainda
não foram carregadas ficam de fora, junto com tudo o que depende delas: assim a
primeira ingestão de programas não falha por falta da tabela de teses.
"""

from __future__ import annotations

import logging
import os

import pendulum
from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator

from datasets import (
    BRONZE_CAPES_DISCENTES,
    BRONZE_CAPES_PROGRAMAS,
    BRONZE_CAPES_TESES,
    OURO_DIM_TESES,
)

log = logging.getLogger(__name__)

DBT_BIN = "/home/airflow/dbt-venv/bin/dbt"
DBT_DIR = "/opt/airflow/dbt"
WAREHOUSE_CONN = os.getenv(
    "WAREHOUSE_CONN", "postgresql+psycopg2://obs:obs@postgres:5432/observatorio"
)
FONTES = ["capes_programas", "capes_discentes", "capes_teses"]

# target/ e logs/ ficam fora da pasta montada para não sujar o repositório
DBT_ENV = {
    "DBT_PROFILES_DIR": DBT_DIR,
    "DBT_TARGET_PATH": "/tmp/dbt/target",
    "DBT_LOG_PATH": "/tmp/dbt/logs",
    "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
}


@dag(
    dag_id="transform_dbt",
    description="Transformações dbt das camadas prata e ouro",
    schedule=(BRONZE_CAPES_PROGRAMAS | BRONZE_CAPES_DISCENTES | BRONZE_CAPES_TESES),
    start_date=pendulum.datetime(2026, 1, 1, tz="America/Sao_Paulo"),
    catchup=False,
    max_active_runs=1,
    tags=["dbt", "prata", "ouro"],
)
def transform_dbt():
    @task
    def fontes_ausentes() -> str:
        """Argumento --exclude para as tabelas da bronze que ainda não existem."""
        from sqlalchemy import create_engine, inspect

        existentes = set(inspect(create_engine(WAREHOUSE_CONN)).get_table_names(schema="bronze"))
        ausentes = [f for f in FONTES if f not in existentes]
        if len(ausentes) == len(FONTES):
            raise ValueError("Nenhuma tabela da bronze foi carregada ainda")
        if ausentes:
            log.warning("Fontes ainda não carregadas, ficam fora do build: %s", ausentes)
            return "--exclude " + " ".join(f"source:bronze.{f}+" for f in ausentes)
        return ""

    dbt_deps = BashOperator(
        task_id="dbt_deps",
        bash_command=f"{DBT_BIN} deps",
        cwd=DBT_DIR,
        env=DBT_ENV,
        append_env=True,
    )

    # ao terminar, avisa a DAG de embeddings (que não faz nada se não houver teses)
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT_BIN} build {{{{ ti.xcom_pull(task_ids='fontes_ausentes') }}}}",
        cwd=DBT_DIR,
        env=DBT_ENV,
        append_env=True,
        outlets=[OURO_DIM_TESES],
    )

    [fontes_ausentes(), dbt_deps] >> dbt_build


transform_dbt()
