"""Embeddings das consultas da busca semântica.

O modelo e o tratamento do texto têm que ser os mesmos da DAG embeddings_teses
(dags/embeddings_utils.py), senão a consulta e os trabalhos ficam em espaços
diferentes e a similaridade perde o sentido. O painel não enxerga a pasta dags/,
por isso o prefixo e o registro do modelo estão repetidos aqui.
"""

import os

import streamlit as st

MODELO = os.getenv("EMBEDDINGS_MODELO", "intfloat/multilingual-e5-small")
# quantos anos-base, a partir do mais recente, a DAG embeddings_teses cobre
ANOS = int(os.getenv("EMBEDDINGS_ANOS", "1"))
# A mesma pasta em que o Airflow baixa o modelo (data/modelos)
PASTA_MODELOS = os.getenv("EMBEDDINGS_CACHE", "../data/modelos")


@st.cache_resource(show_spinner="Carregando o modelo de linguagem...")
def _modelo():
    from fastembed import TextEmbedding
    from fastembed.common.model_description import ModelSource, PoolingType

    # Como em embeddings_utils.registrar_modelo: o fastembed não traz o
    # multilingual-e5-small na lista dele, então ele é registrado pelo ONNX do repositório.
    conhecidos = {m["model"] for m in TextEmbedding.list_supported_models()}
    if MODELO == "intfloat/multilingual-e5-small" and MODELO not in conhecidos:
        TextEmbedding.add_custom_model(
            model=MODELO,
            pooling=PoolingType.MEAN,
            normalization=True,
            sources=ModelSource(hf=MODELO),
            dim=384,
            model_file="onnx/model.onnx",
        )
    return TextEmbedding(MODELO, cache_dir=PASTA_MODELOS)


def texto_da_consulta(consulta: str) -> str:
    """Igual a embeddings_utils.texto_da_consulta: prefixo "query: " e minúsculas."""
    return "query: " + " ".join(consulta.split()).lower()


@st.cache_data(ttl=3600, show_spinner=False)
def vetor_da_consulta(consulta: str) -> str:
    """Embedding da consulta no formato de texto do pgvector."""
    vetor = next(iter(_modelo().embed([texto_da_consulta(consulta)])))
    return "[" + ",".join(f"{v:.6g}" for v in vetor) + "]"
