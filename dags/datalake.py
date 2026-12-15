"""Data lake (MinIO, API S3): zona raw com os CSVs da CAPES como foram publicados.

    s3://<bucket>/raw/capes/<conjunto>/<arquivo>.csv

As funções recebem um cliente boto3 e não dependem do Airflow: as DAGs pegam o
cliente da conexão "datalake" (S3Hook) e a CI cria um direto com boto3.
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import BinaryIO
from urllib.parse import quote

from capes_utils import TAMANHO_AMOSTRA, normalizar_coluna

PREFIXO_RAW = "raw/capes"


def cliente_s3(endpoint: str, usuario: str, senha: str):
    """Cliente boto3 para o MinIO, para uso fora do Airflow (CI e scripts)."""
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=usuario,
        aws_secret_access_key=senha,
        region_name="us-east-1",
    )


def chave_raw(conjunto: str, nome_arquivo: str) -> str:
    """'teses', 'Catálogo 2024' -> 'raw/capes/teses/catalogo_2024.csv'."""
    return f"{PREFIXO_RAW}/{conjunto}/{normalizar_coluna(nome_arquivo)}.csv"


def uri_s3(bucket: str, chave: str) -> str:
    return f"s3://{bucket}/{chave}"


def metadados_de_origem(url: str, coletado_em: datetime) -> dict[str, str]:
    """Metadados gravados junto do objeto. O S3 só aceita ASCII neles."""
    return {
        "origem": quote(url, safe=":/?&=%#+@,;~"),
        "coletado-em": coletado_em.isoformat(timespec="seconds"),
    }


def tamanho_no_lake(s3, bucket: str, chave: str) -> int | None:
    """Tamanho do objeto em bytes, ou None se ele não existe."""
    from botocore.exceptions import ClientError

    try:
        return s3.head_object(Bucket=bucket, Key=chave)["ContentLength"]
    except ClientError as erro:
        if erro.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            return None
        raise


class LeituraConferida(io.RawIOBase):
    """Repassa um fluxo de bytes contando o que passou. No fim do fluxo, se o total
    não bate com o esperado (conexão encerrada antes da hora), levanta um erro: o
    envio ao lake é abortado em vez de gravar um CSV pela metade."""

    def __init__(self, fonte: BinaryIO, esperado: int | None, nome: str = "arquivo"):
        self._fonte = fonte
        self._esperado = esperado
        self._nome = nome
        self.lidos = 0

    def readable(self) -> bool:
        return True

    def readinto(self, destino) -> int:
        bloco = self._fonte.read(len(destino))
        if not bloco:
            if self._esperado is not None and self.lidos != self._esperado:
                raise OSError(f"{self._nome}: recebidos {self.lidos} de {self._esperado} bytes")
            return 0
        destino[: len(bloco)] = bloco
        self.lidos += len(bloco)
        return len(bloco)


def enviar_ao_lake(
    s3, bucket: str, chave: str, fonte: BinaryIO, tamanho: int | None, metadados: dict[str, str]
) -> int:
    """Envia um fluxo (por exemplo, o download da CAPES) direto para o lake, em
    partes, sem gravar no disco. Devolve o número de bytes enviados."""
    leitura = LeituraConferida(fonte, tamanho, chave)
    s3.upload_fileobj(
        leitura,
        bucket,
        chave,
        ExtraArgs={"Metadata": metadados, "ContentType": "text/csv"},
    )
    return leitura.lidos


def ler_amostra(s3, bucket: str, chave: str, tamanho: int = TAMANHO_AMOSTRA) -> bytes:
    """Só o começo do objeto, para descobrir o encoding e as colunas."""
    resposta = s3.get_object(Bucket=bucket, Key=chave, Range=f"bytes=0-{tamanho - 1}")
    return resposta["Body"].read()


def abrir_objeto(s3, bucket: str, chave: str) -> BinaryIO:
    """Fluxo binário com o conteúdo do objeto, lido aos poucos."""
    corpo = s3.get_object(Bucket=bucket, Key=chave)["Body"]
    return io.BufferedReader(LeituraConferida(corpo, None, chave), buffer_size=1 << 20)
