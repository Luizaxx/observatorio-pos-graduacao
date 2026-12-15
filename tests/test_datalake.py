import io
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))

from capes_utils import abrir_csv, cabecalho_da_amostra  # noqa: E402
from datalake import (  # noqa: E402
    LeituraConferida,
    chave_raw,
    metadados_de_origem,
    tamanho_no_lake,
    uri_s3,
)


def test_chave_raw_normaliza_nome_do_arquivo():
    assert chave_raw("teses", "Catálogo de Teses 2024") == "raw/capes/teses/catalogo_de_teses_2024.csv"
    assert uri_s3("datalake", "raw/capes/x.csv") == "s3://datalake/raw/capes/x.csv"


def test_metadados_de_origem_so_ascii():
    meta = metadados_de_origem(
        "https://dadosabertos.capes.gov.br/arquivo de programação.csv",
        datetime(2026, 12, 15, 10, 30, tzinfo=timezone.utc),
    )
    assert meta["origem"].isascii()
    assert meta["origem"].startswith("https://dadosabertos.capes.gov.br/arquivo%20de%20")
    assert meta["coletado-em"] == "2026-12-15T10:30:00+00:00"


def test_leitura_conferida_repassa_e_conta():
    leitura = LeituraConferida(io.BytesIO(b"abcdef"), 6)
    assert io.BufferedReader(leitura, buffer_size=4).read() == b"abcdef"
    assert leitura.lidos == 6


def test_leitura_conferida_recusa_fluxo_incompleto():
    leitura = io.BufferedReader(LeituraConferida(io.BytesIO(b"abc"), 10, "x.csv"))
    with pytest.raises(OSError, match="x.csv: recebidos 3 de 10 bytes"):
        leitura.read()


def test_leitura_conferida_sem_tamanho_conhecido():
    assert io.BufferedReader(LeituraConferida(io.BytesIO(b"abc"), None)).read() == b"abc"


def test_abrir_csv_de_fluxo_binario_cp1252():
    fluxo = io.BytesIO("AN_BASE;NM_TITULO\n2024;“SAÚDE”\n".encode("cp1252"))
    with abrir_csv(fluxo, "cp1252") as f:
        assert f.read().splitlines()[1] == "2024;“SAÚDE”"


def test_cabecalho_da_amostra_cortada_no_meio():
    conteudo = "﻿AN_BASE;NM_ÁREA AVALIAÇÃO\n2024;EDUCAÇÃO\n".encode("utf-8")
    # a amostra termina no meio do "Ç", como um Range que corta um caractere
    amostra = conteudo[: conteudo.rindex("Ç".encode()) + 1]
    assert cabecalho_da_amostra(amostra) == (["an_base", "nm_area_avaliacao"], "utf-8")


class S3Falso:
    def __init__(self, objetos, erro=None):
        self._objetos = objetos
        self._erro = erro

    def head_object(self, Bucket, Key):
        from botocore.exceptions import ClientError

        if self._erro:
            raise ClientError({"Error": {"Code": self._erro}}, "HeadObject")
        if Key not in self._objetos:
            raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
        return {"ContentLength": len(self._objetos[Key])}


def test_tamanho_no_lake():
    pytest.importorskip("botocore")
    from botocore.exceptions import ClientError

    s3 = S3Falso({"raw/a.csv": b"12345"})
    assert tamanho_no_lake(s3, "b", "raw/a.csv") == 5
    assert tamanho_no_lake(s3, "b", "raw/outro.csv") is None
    with pytest.raises(ClientError):
        tamanho_no_lake(S3Falso({}, erro="403"), "b", "raw/a.csv")
