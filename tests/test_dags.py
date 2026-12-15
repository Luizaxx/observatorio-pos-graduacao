"""As DAGs carregam no Airflow sem erro de importação e com a estrutura esperada.

Precisa do Airflow instalado (requirements-dev.txt); sem ele, o teste é pulado.
"""

import sys
from pathlib import Path

import pytest

pytest.importorskip("airflow")

PASTA_DAGS = Path(__file__).resolve().parents[1] / "dags"

DAGS_ESPERADAS = {
    "ingest_capes_programas",
    "ingest_capes_discentes",
    "ingest_capes_teses",
    "transform_dbt",
    "embeddings_teses",
}


@pytest.fixture(scope="module")
def dagbag():
    from airflow.models import DagBag

    # o Airflow põe a pasta das DAGs no sys.path; os módulos auxiliares dependem disso
    sys.path.insert(0, str(PASTA_DAGS))
    return DagBag(dag_folder=str(PASTA_DAGS), include_examples=False)


def test_dags_sem_erro_de_importacao(dagbag):
    assert dagbag.import_errors == {}


def test_todas_as_dags_carregadas(dagbag):
    assert set(dagbag.dag_ids) == DAGS_ESPERADAS


@pytest.mark.parametrize("dag_id", sorted(d for d in DAGS_ESPERADAS if d.startswith("ingest_")))
def test_ingestao_passa_pelo_lake(dagbag, dag_id):
    dag = dagbag.dags[dag_id]
    assert [t.task_id for t in dag.topological_sort()] == [
        "descobrir_recursos",
        "baixar_para_lake",
        "carregar_bronze",
        "validar_bronze",
    ]
    assert dag.get_task("validar_bronze").outlets, "a ingestão precisa publicar o Dataset da bronze"


def test_transform_dbt_disparada_pelas_bronzes(dagbag):
    condicao = dagbag.dags["transform_dbt"].timetable.dataset_condition
    tabelas = {uri.rsplit("/", 1)[-1] for uri, _ in condicao.iter_datasets()}
    assert tabelas == {"capes_programas", "capes_discentes", "capes_teses"}


def test_embeddings_disparada_pela_dim_teses(dagbag):
    condicao = dagbag.dags["embeddings_teses"].timetable.dataset_condition
    assert [uri.rsplit("/", 1)[-1] for uri, _ in condicao.iter_datasets()] == ["dim_teses"]
