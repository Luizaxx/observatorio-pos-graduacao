"""Carrega as amostras de tests/amostras no data lake e na bronze, como a ingestão faria.

Usa as mesmas funções das DAGs (datalake.py e carga_bronze.py), só que sem o
Airflow e sem baixar nada da CAPES. A CI roda este script antes do dbt build.

    DATALAKE_ENDPOINT=http://localhost:9000 DATALAKE_USUARIO=minio DATALAKE_SENHA=minio12345 \\
    POSTGRES_DSN="host=localhost port=5434 dbname=observatorio user=obs password=obs" \\
    python scripts/carregar_amostras.py
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "dags"))

from carga_bronze import carregar_bronze  # noqa: E402
from datalake import (  # noqa: E402
    chave_raw,
    cliente_s3,
    enviar_ao_lake,
    metadados_de_origem,
)

AMOSTRAS = RAIZ / "tests" / "amostras"


def main() -> None:
    import psycopg2

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    s3 = cliente_s3(
        *(os.environ[v] for v in ("DATALAKE_ENDPOINT", "DATALAKE_USUARIO", "DATALAKE_SENHA"))
    )
    bucket = os.getenv("DATALAKE_BUCKET", "datalake")
    if bucket not in {b["Name"] for b in s3.list_buckets()["Buckets"]}:
        s3.create_bucket(Bucket=bucket)

    conn = psycopg2.connect(os.environ["POSTGRES_DSN"])
    try:
        for pasta in sorted(p for p in AMOSTRAS.iterdir() if p.is_dir()):
            chaves = []
            for arquivo in sorted(pasta.glob("*.csv")):
                # o nome da amostra já é o nome normalizado do arquivo da CAPES
                chave = chave_raw(pasta.name, arquivo.stem)
                with open(arquivo, "rb") as f:
                    meta = metadados_de_origem(arquivo.relative_to(RAIZ).as_posix(),
                                               datetime.now(UTC))
                    enviar_ao_lake(s3, bucket, chave, f, arquivo.stat().st_size, meta)
                chaves.append(chave)
            carregar_bronze(conn, s3, bucket, chaves, f"bronze.capes_{pasta.name}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
