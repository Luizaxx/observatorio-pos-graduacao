import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))

from embeddings_utils import (  # noqa: E402
    LIMITE_CARACTERES,
    identificador_modelo,
    texto_da_consulta,
    texto_para_embedding,
    vetor_pgvector,
)


def test_texto_para_embedding_junta_e_poe_em_minusculas():
    texto = texto_para_embedding(
        "EDUCAÇÃO DE SURDOS", "LIBRAS;ENSINO;  INCLUSÃO", "ESTE  ESTUDO\nANALISA..."
    )
    assert texto == "passage: educação de surdos. libras, ensino, inclusão. este estudo analisa..."


def test_texto_para_embedding_ignora_partes_vazias():
    assert texto_para_embedding("TÍTULO", None, "   ") == "passage: título"
    assert texto_para_embedding(None, "", "RESUMO") == "passage: resumo"


def test_texto_para_embedding_corta_resumos_longos():
    texto = texto_para_embedding("T", None, "A" * 50_000)
    assert len(texto) == len("passage: ") + LIMITE_CARACTERES


def test_texto_da_consulta():
    consulta = texto_da_consulta("  Ensino de MATEMÁTICA\tpara surdos ")
    assert consulta == "query: ensino de matemática para surdos"


def test_identificador_modelo_inclui_versao_do_texto():
    assert identificador_modelo("org/modelo").startswith("org/modelo@v")


def test_vetor_pgvector():
    assert vetor_pgvector([0.5, -1, 1e-7]) == "[0.5,-1,1e-07]"
