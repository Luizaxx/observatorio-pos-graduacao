"""Teste de integração da carga lake -> bronze, com MinIO e Postgres de verdade.

Roda quando as variáveis abaixo estão definidas (a CI define); senão é pulado:

    DATALAKE_ENDPOINT=http://localhost:9000 DATALAKE_USUARIO=minio DATALAKE_SENHA=minio12345
    TESTE_POSTGRES_DSN="host=localhost port=5434 dbname=observatorio user=obs password=obs"
"""

import io
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))

VARIAVEIS = ("DATALAKE_ENDPOINT", "DATALAKE_USUARIO", "DATALAKE_SENHA", "TESTE_POSTGRES_DSN")
pytestmark = pytest.mark.skipif(
    not all(os.getenv(v) for v in VARIAVEIS), reason="MinIO e Postgres não configurados"
)


@pytest.fixture
def s3_e_bucket():
    from datalake import cliente_s3

    s3 = cliente_s3(
        os.environ["DATALAKE_ENDPOINT"], os.environ["DATALAKE_USUARIO"], os.environ["DATALAKE_SENHA"]
    )
    bucket = f"teste-{uuid.uuid4().hex[:12]}"
    s3.create_bucket(Bucket=bucket)
    yield s3, bucket
    for obj in s3.list_objects_v2(Bucket=bucket).get("Contents", []):
        s3.delete_object(Bucket=bucket, Key=obj["Key"])
    s3.delete_bucket(Bucket=bucket)


@pytest.fixture
def conn():
    import psycopg2

    conexao = psycopg2.connect(os.environ["TESTE_POSTGRES_DSN"])
    schema = f"teste_{uuid.uuid4().hex[:12]}"
    yield conexao, schema
    conexao.rollback()
    with conexao.cursor() as cur:
        cur.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    conexao.commit()
    conexao.close()


def enviar(s3, bucket, chave, conteudo: bytes):
    from datalake import enviar_ao_lake, metadados_de_origem

    meta = metadados_de_origem("https://exemplo/x.csv", datetime.now(timezone.utc))
    return enviar_ao_lake(s3, bucket, chave, io.BytesIO(conteudo), len(conteudo), meta)


def test_envio_ao_lake_guarda_metadados(s3_e_bucket):
    from datalake import tamanho_no_lake

    s3, bucket = s3_e_bucket
    assert enviar(s3, bucket, "raw/capes/x/a.csv", b"A;B\n1;2\n") == 8
    assert tamanho_no_lake(s3, bucket, "raw/capes/x/a.csv") == 8
    meta = s3.head_object(Bucket=bucket, Key="raw/capes/x/a.csv")["Metadata"]
    assert meta["origem"] == "https://exemplo/x.csv"


def test_envio_incompleto_nao_grava_objeto(s3_e_bucket):
    from datalake import enviar_ao_lake, tamanho_no_lake

    s3, bucket = s3_e_bucket
    with pytest.raises(OSError):
        enviar_ao_lake(s3, bucket, "raw/capes/x/b.csv", io.BytesIO(b"A;B\n"), 100, {})
    assert tamanho_no_lake(s3, bucket, "raw/capes/x/b.csv") is None


def test_carga_bronze_le_do_lake(s3_e_bucket, conn):
    from carga_bronze import carregar_bronze

    s3, bucket = s3_e_bucket
    conexao, schema = conn
    # 2023 em cp1252 com uma linha truncada; 2024 em utf-8 com BOM e uma coluna a mais
    enviar(s3, bucket, "raw/capes/x/ano_2023.csv",
           "AN_BASE;NM_TÍTULO\n2023;“SAÚDE”\n2023\n".encode("cp1252"))
    enviar(s3, bucket, "raw/capes/x/ano_2024.csv",
           "﻿AN_BASE;NM_TÍTULO;DS_NOVA\n2024;EDUCAÇÃO;sim\n".encode("utf-8"))

    tabela = f"{schema}.capes_x"
    total = carregar_bronze(
        conexao, s3, bucket, ["raw/capes/x/ano_2024.csv", "raw/capes/x/ano_2023.csv"], tabela
    )
    assert total == 3

    with conexao.cursor() as cur:
        cur.execute(f"SELECT an_base, nm_titulo, ds_nova, _arquivo_origem FROM {tabela} ORDER BY 1, 2 NULLS FIRST")
        linhas = cur.fetchall()
    assert linhas == [
        ("2023", None, None, f"s3://{bucket}/raw/capes/x/ano_2023.csv"),
        ("2023", "“SAÚDE”", None, f"s3://{bucket}/raw/capes/x/ano_2023.csv"),
        ("2024", "EDUCAÇÃO", "sim", f"s3://{bucket}/raw/capes/x/ano_2024.csv"),
    ]


def test_carga_com_erro_mantem_bronze_anterior(s3_e_bucket, conn):
    from carga_bronze import carregar_bronze

    s3, bucket = s3_e_bucket
    conexao, schema = conn
    tabela = f"{schema}.capes_x"
    enviar(s3, bucket, "raw/capes/x/bom.csv", b"A;B\n1;2\n")
    carregar_bronze(conexao, s3, bucket, ["raw/capes/x/bom.csv"], tabela)

    enviar(s3, bucket, "raw/capes/x/ruim.csv", b"A;B\n1;2;3\n")
    # o erro do LeitorCopy chega pelo COPY, embrulhado pelo psycopg2
    with pytest.raises(Exception, match="linha 2: 3 campos"):
        carregar_bronze(conexao, s3, bucket, ["raw/capes/x/ruim.csv"], tabela)

    with conexao.cursor() as cur:
        cur.execute(f"SELECT a, b FROM {tabela}")
        assert cur.fetchall() == [("1", "2")]
