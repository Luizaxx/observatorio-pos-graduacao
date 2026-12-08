"""Funções puras da busca semântica (sem dependência do Airflow).

Rodam tanto no Airflow quanto no venv dos embeddings, por isso usam só a
biblioteca padrão (o fastembed só é importado dentro de registrar_modelo).
"""

from __future__ import annotations

from collections.abc import Iterable

MODELO_PADRAO = "intfloat/multilingual-e5-small"

# Mude ao alterar texto_para_embedding: os embeddings gravados com outra versão
# são recalculados na próxima execução da DAG.
VERSAO_TEXTO = 1

# Título, palavras-chave e o começo do resumo (uns 200 tokens). O modelo aceita
# até 512 tokens, mas o tempo cresce com o tamanho do texto e o começo do resumo
# já diz do que o trabalho trata; os resumos chegam a 20 mil caracteres.
LIMITE_CARACTERES = 800


def texto_para_embedding(
    titulo: str | None, palavras_chave: str | None, resumo: str | None
) -> str:
    """Texto de um trabalho como o modelo espera: prefixo "passage: " e minúsculas.

    A CAPES publica tudo em caixa alta, e o modelo entende pior texto em
    maiúsculas: nos testes, as buscas acharam trabalhos mais pertinentes quando
    os dois lados estavam em minúsculas."""
    partes = [
        titulo,
        palavras_chave.replace(";", ", ") if palavras_chave else None,
        resumo,
    ]
    texto = ". ".join(" ".join(p.split()) for p in partes if p and p.strip())
    return "passage: " + texto[:LIMITE_CARACTERES].lower()


def texto_da_consulta(consulta: str) -> str:
    """O que a pessoa digitou, como o modelo espera: prefixo "query: " e minúsculas."""
    return "query: " + " ".join(consulta.split()).lower()


def identificador_modelo(modelo: str) -> str:
    """O que fica gravado em cada embedding: modelo e versão do texto."""
    return f"{modelo}@v{VERSAO_TEXTO}"


def vetor_pgvector(valores: Iterable[float]) -> str:
    """Formato de texto que o pgvector aceita: [0.1,0.2,...]."""
    return "[" + ",".join(f"{v:.6g}" for v in valores) + "]"


def registrar_modelo(modelo: str) -> None:
    """O fastembed não traz o multilingual-e5-small na lista dele; aqui ele é
    registrado a partir do ONNX que o próprio repositório do modelo publica.
    Outros modelos da lista do fastembed não precisam de registro."""
    from fastembed import TextEmbedding
    from fastembed.common.model_description import ModelSource, PoolingType

    conhecidos = {m["model"] for m in TextEmbedding.list_supported_models()}
    if modelo != MODELO_PADRAO or modelo in conhecidos:
        return
    TextEmbedding.add_custom_model(
        model=modelo,
        pooling=PoolingType.MEAN,
        normalization=True,
        sources=ModelSource(hf=modelo),
        dim=384,
        model_file="onnx/model.onnx",
    )
