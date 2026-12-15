import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))

from capes_utils import (  # noqa: E402
    LeitorCopy,
    abrir_csv,
    detectar_encoding,
    filtrar_csvs,
    ler_cabecalho,
    normalizar_coluna,
    sql_copy,
    uniao_colunas,
)


def test_normalizar_coluna_remove_acentos_e_espacos():
    assert normalizar_coluna("NM_ÁREA AVALIAÇÃO") == "nm_area_avaliacao"
    assert normalizar_coluna("  CD_PROGRAMA_IES ") == "cd_programa_ies"


def test_filtrar_csvs_ignora_pdf():
    recursos = [
        {"name": "Programas 2022", "format": "CSV", "url": "https://x/p2022.csv"},
        {"name": "Metadados", "format": "PDF", "url": "https://x/meta.pdf"},
        {"name": "Programas 2023", "format": "", "url": "https://x/p2023.CSV"},
    ]
    assert [r["nome"] for r in filtrar_csvs(recursos)] == ["Programas 2022", "Programas 2023"]


def test_detectar_encoding(tmp_path):
    latin = tmp_path / "latin.csv"
    latin.write_bytes("NM_REGIAO\nNORDESTE;SÃO LUÍS\n".encode("latin-1"))
    utf8 = tmp_path / "utf8.csv"
    utf8.write_bytes("NM_REGIAO\nNORDESTE;SÃO LUÍS\n".encode())
    assert detectar_encoding(latin) == "cp1252"
    assert detectar_encoding(utf8) == "utf-8"


def test_abrir_csv_cp1252_le_aspas_curvas(tmp_path):
    arquivo = tmp_path / "cp1252.csv"
    # 0x93 e 0x94 são aspas curvas no cp1252; 0x81 não existe nele
    arquivo.write_bytes(b"NM_PRODUCAO\n\x93MEXER COM ELES\x94 \x96 SA\xdaDE\x81\n")
    assert detectar_encoding(arquivo) == "cp1252"
    with abrir_csv(arquivo, "cp1252") as f:
        assert f.read().splitlines()[1] == "\u201cMEXER COM ELES\u201d \u2013 SAÚDE\x81"


def test_detectar_encoding_amostra_cortando_caractere(tmp_path):
    # "Ã" ocupa 2 bytes em utf-8; a amostra de 2 bytes corta no meio dele
    arquivo = tmp_path / "corte.csv"
    arquivo.write_bytes("AÃ".encode())
    assert detectar_encoding(arquivo, amostra=2) == "utf-8"


def test_ler_cabecalho_normaliza_e_ignora_bom(tmp_path):
    arquivo = tmp_path / "bom.csv"
    arquivo.write_bytes("﻿AN_BASE;NM_ÁREA AVALIAÇÃO\n2024;EDUCAÇÃO\n".encode())
    assert ler_cabecalho(arquivo) == (["an_base", "nm_area_avaliacao"], "utf-8")


def test_ler_cabecalho_recusa_colunas_repetidas(tmp_path):
    arquivo = tmp_path / "repetida.csv"
    arquivo.write_bytes("NM_AREA;NM ÁREA\nx;y\n".encode("latin-1"))
    with pytest.raises(ValueError, match="nm_area"):
        ler_cabecalho(arquivo)


def test_uniao_colunas_mantem_ordem_e_inclui_colunas_novas():
    assert uniao_colunas([["a", "b"], ["a", "c", "b"], ["d"]]) == ["a", "b", "c", "d"]


def ler_tudo(leitor, tamanho):
    partes = []
    while bloco := leitor.read(tamanho):
        partes.append(bloco)
    return b"".join(partes)


def test_leitor_copy_converte_para_utf8_e_pula_cabecalho(tmp_path):
    arquivo = tmp_path / "latin.csv"
    conteudo = 'AN_BASE;NM_PRODUCAO\n2024;"EDUCAÇÃO; ""SAÚDE""\nE MAIS"\n'
    arquivo.write_bytes(conteudo.encode("latin-1"))
    with abrir_csv(arquivo, "latin-1") as f:
        # blocos de 5 bytes forçam leituras que cortam linhas e caracteres
        saida = ler_tudo(LeitorCopy(f, 2, linhas_por_lote=1), 5)
    assert saida.decode("utf-8") == '2024;"EDUCAÇÃO; ""SAÚDE""\nE MAIS"\n'


def test_leitor_copy_completa_linha_truncada(tmp_path):
    arquivo = tmp_path / "truncada.csv"
    arquivo.write_bytes(b"A;B;C\n1;2;3\n4;5\n6;7;8\n")
    with abrir_csv(arquivo, "utf-8") as f:
        leitor = LeitorCopy(f, 3)
        assert ler_tudo(leitor, 8192) == b"1;2;3\n4;5;\n6;7;8\n"
    assert leitor.completadas == [3]


def test_leitor_copy_recusa_campos_a_mais(tmp_path):
    arquivo = tmp_path / "longa.csv"
    arquivo.write_bytes(b"A;B\n1;2;3\n")
    with abrir_csv(arquivo, "utf-8") as f, pytest.raises(ValueError, match="linha 2"):
        ler_tudo(LeitorCopy(f, 2), 8192)


def test_sql_copy():
    sql = sql_copy("bronze.capes_teses", ["an_base", "nm_producao"])
    assert sql == (
        'COPY bronze.capes_teses ("an_base", "nm_producao") FROM STDIN '
        "WITH (FORMAT csv, DELIMITER ';', ENCODING 'UTF8')"
    )
