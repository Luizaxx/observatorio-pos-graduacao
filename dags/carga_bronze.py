"""Carga da camada bronze a partir da zona raw do data lake.

Sem dependência do Airflow: a DAG de ingestão e a CI (com as amostras de
tests/amostras) usam a mesma função.

- Cada CSV é lido do lake em streaming e entra com COPY, sem passar pelo pandas
  nem pelo disco: os CSVs de teses passam de 400 MB por ano.
- Colunas que mudam entre anos ficam alinhadas pela união dos cabeçalhos.
- A tabela é recriada numa única transação: se um arquivo falhar, a versão
  anterior continua valendo.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from capes_utils import LeitorCopy, abrir_csv, cabecalho_da_amostra, sql_copy, uniao_colunas
from datalake import abrir_objeto, ler_amostra, uri_s3

log = logging.getLogger(__name__)


def carregar_bronze(conn, s3, bucket: str, chaves: list[str], tabela: str) -> int:
    """Recria `tabela` (schema.nome) com os CSVs `chaves` do bucket. Devolve as
    linhas carregadas. `conn` é uma conexão psycopg2; o commit é feito aqui."""
    schema = tabela.split(".")[0]
    chaves = sorted(chaves)
    cabecalhos = {c: cabecalho_da_amostra(ler_amostra(s3, bucket, c), c) for c in chaves}
    colunas = uniao_colunas([cols for cols, _ in cabecalhos.values()])
    definicoes = ", ".join(f'"{c}" text' for c in colunas)

    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
            cur.execute(f"DROP TABLE IF EXISTS {tabela}")
            cur.execute(
                f"CREATE TABLE {tabela} ({definicoes}, "
                "_arquivo_origem text, _carregado_em timestamptz DEFAULT %s)",
                (datetime.now(timezone.utc),),
            )
            total = 0
            for chave in chaves:
                cols, encoding = cabecalhos[chave]
                # o COPY não preenche colunas fora do CSV; o default faz isso
                cur.execute(
                    f"ALTER TABLE {tabela} ALTER COLUMN _arquivo_origem SET DEFAULT %s",
                    (uri_s3(bucket, chave),),
                )
                with abrir_csv(abrir_objeto(s3, bucket, chave), encoding) as f:
                    leitor = LeitorCopy(f, len(cols))
                    cur.copy_expert(sql_copy(tabela, cols), leitor, size=1 << 16)
                log.info("%s: %d linhas (%s)", chave, cur.rowcount, encoding)
                if leitor.completadas:
                    log.warning(
                        "%s: %d linhas com campos faltando, completadas com nulos: %s",
                        chave, len(leitor.completadas), leitor.completadas[:20],
                    )
                total += cur.rowcount
            cur.execute(f"ALTER TABLE {tabela} ALTER COLUMN _arquivo_origem DROP DEFAULT")
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    log.info("Carregadas %d linhas em %s", total, tabela)
    return total
