"""Indicadores que o painel calcula a partir das contagens da camada ouro."""

import pandas as pd

# coluna -> (rótulo, casas decimais, sufixo)
INDICADORES = {
    "total_programas": ("Programas", 0, ""),
    "conceito_medio": ("Conceito médio", 2, ""),
    "pct_doutorado": ("% com doutorado", 1, "%"),
    "pct_nota_6_7": ("% nota 6 ou 7", 1, "%"),
    "pct_profissionais": ("% profissionais", 1, "%"),
}

CONTAGENS = [
    "total_programas",
    "programas_profissionais",
    "programas_com_doutorado",
    "programas_avaliados",
    "programas_nota_6_7",
]


def com_percentuais(df: pd.DataFrame) -> pd.DataFrame:
    """Acrescenta os percentuais que não vêm prontos da camada ouro."""
    return df.assign(
        pct_doutorado=100 * df["programas_com_doutorado"] / df["total_programas"],
        pct_profissionais=100 * df["programas_profissionais"] / df["total_programas"],
    )


def agregar(df: pd.DataFrame, por: str | list[str]) -> pd.DataFrame:
    """Soma as contagens por grupo e refaz médias e percentuais. O conceito
    médio é ponderado pelos programas avaliados, o que equivale à média sobre
    todos os programas do grupo."""
    grupos = (
        df.assign(peso=df["conceito_medio"] * df["programas_avaliados"])
        .groupby(por)[[*CONTAGENS, "peso"]]
        .sum()
    )
    grupos["conceito_medio"] = grupos.pop("peso") / grupos["programas_avaliados"]
    grupos["pct_nota_6_7"] = 100 * grupos["programas_nota_6_7"] / grupos["programas_avaliados"]
    return com_percentuais(grupos)


# Discentes: coluna -> (rótulo, casas decimais, sufixo)
INDICADORES_DISCENTES = {
    "total_discentes": ("Discentes", 0, ""),
    "ingressantes": ("Ingressantes", 0, ""),
    "titulados": ("Titulados", 0, ""),
    "pct_doutorado": ("% no doutorado", 1, "%"),
    "pct_desligados": ("% desligados ou abandonos", 1, "%"),
    "pct_estrangeiros": ("% estrangeiros", 1, "%"),
    "meses_medios_titulacao_mestrado": ("Meses até titular no mestrado", 1, ""),
    "meses_medios_titulacao_doutorado": ("Meses até titular no doutorado", 1, ""),
}

# Indicadores que são somas: a soma do país não serve de referência ao lado de uma UF
SOMAS_DISCENTES = {"total_discentes", "ingressantes", "titulados"}

CONTAGENS_DISCENTES = [
    "total_discentes",
    "matriculados",
    "ingressantes",
    "titulados",
    "desligados_ou_abandonos",
    "discentes_mestrado",
    "discentes_doutorado",
    "titulados_mestrado",
    "titulados_doutorado",
    "estrangeiros",
    "titulados_mestrado_com_tempo",
    "titulados_doutorado_com_tempo",
]

# média -> quantidade de titulados que pesa a média
MEDIAS_DISCENTES = {
    "meses_medios_titulacao_mestrado": "titulados_mestrado_com_tempo",
    "meses_medios_titulacao_doutorado": "titulados_doutorado_com_tempo",
}


def com_percentuais_discentes(df: pd.DataFrame) -> pd.DataFrame:
    """Percentuais de discentes a partir das contagens da camada ouro."""
    return df.assign(
        pct_doutorado=100 * df["discentes_doutorado"] / df["total_discentes"],
        pct_desligados=100 * df["desligados_ou_abandonos"] / df["total_discentes"],
        pct_estrangeiros=100 * df["estrangeiros"] / df["total_discentes"],
    )


def agregar_discentes(df: pd.DataFrame, por: str | list[str]) -> pd.DataFrame:
    """Soma as contagens de discentes por grupo e refaz médias e percentuais.
    O tempo médio de titulação é ponderado pelos titulados com tempo informado."""
    pesos = {f"peso_{m}": df[m].fillna(0) * df[n] for m, n in MEDIAS_DISCENTES.items()}
    grupos = df.assign(**pesos).groupby(por)[[*CONTAGENS_DISCENTES, *pesos]].sum()
    for media, n in MEDIAS_DISCENTES.items():
        grupos[media] = grupos.pop(f"peso_{media}") / grupos[n].where(grupos[n] > 0)
    return com_percentuais_discentes(grupos)
