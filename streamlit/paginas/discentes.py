import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ajuda import AJUDA, coluna_numero, coluna_texto
from db import consultar
from graficos import AZUL, CINZA, FONTE, estilo, nome, numero
from indicadores import (
    INDICADORES_DISCENTES,
    SOMAS_DISCENTES,
    agregar_discentes,
    com_percentuais_discentes,
)

# Segunda e terceira séries dos gráficos de linha, em tons do mesmo azul
AZUL_ESCURO = "#0d366b"
AZUL_CLARO = "#9ec5f4"

dados = consultar("select * from ouro.fct_discentes_por_programa_ano order by ano_base")
dados["grande_area"] = dados["grande_area"].map(nome)
dados["area_avaliacao"] = dados["area_avaliacao"].map(nome)


def ajuda(coluna: str) -> str:
    # aqui o % no doutorado é de discentes, não de programas como nas outras páginas
    return AJUDA["pct_doutorado_discentes" if coluna == "pct_doutorado" else coluna]


st.title("Discentes")
st.caption(
    "Estudantes de mestrado e doutorado no Brasil. Cada vínculo com um curso conta "
    "uma vez: quem passou do mestrado para o doutorado no ano aparece nos dois."
)

anos = sorted(dados["ano_base"].unique(), reverse=True)
f1, f2, f3 = st.columns([1, 2, 3])
ano = f1.selectbox("Ano-base", anos, help=AJUDA["ano_base"])
ufs = f2.multiselect(
    "UF", sorted(dados["uf"].unique()), placeholder="Todas", help=AJUDA["uf_rede"]
)
grandes_areas = f3.multiselect(
    "Grande área", sorted(dados["grande_area"].unique(), key=str.lower), placeholder="Todas",
    help=AJUDA["grande_area"],
)

filtro = pd.Series(True, index=dados.index)
if ufs:
    filtro &= dados["uf"].isin(ufs)
if grandes_areas:
    filtro &= dados["grande_area"].isin(grandes_areas)
recorte = dados[filtro]
if recorte.empty:
    st.info("Nenhum programa com discentes nesse recorte.")
    st.stop()

por_ano = agregar_discentes(recorte, "ano_base")
if ano not in por_ano.index:
    st.info(f"Nenhum programa com discentes nesse recorte em {ano}.")
    st.stop()
atual = por_ano.loc[ano]
anterior = por_ano.loc[ano - 1] if ano - 1 in por_ano.index else None


def variacao(coluna: str, casas: int = 0) -> str | None:
    if anterior is None or pd.isna(anterior[coluna]) or pd.isna(atual[coluna]):
        return None
    return numero(atual[coluna] - anterior[coluna], casas, sinal=True)


def valor(coluna: str, casas: int = 0) -> str:
    return "–" if pd.isna(atual[coluna]) else numero(atual[coluna], casas)


st.divider()

st.caption(f"Ano-base {ano}" + (f", comparado com {ano - 1}." if anterior is not None else "."))
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Matriculados", valor("matriculados"), variacao("matriculados"),
          help=AJUDA["matriculados"])
c2.metric("Ingressantes", valor("ingressantes"), variacao("ingressantes"),
          help=AJUDA["ingressantes"])
c3.metric("Titulados", valor("titulados"), variacao("titulados"), help=AJUDA["titulados"])
c4.metric("Meses até titular no mestrado", valor("meses_medios_titulacao_mestrado", 1),
          variacao("meses_medios_titulacao_mestrado", 1), delta_color="inverse",
          help=AJUDA["meses_medios_titulacao_mestrado"])
c5.metric("Meses até titular no doutorado", valor("meses_medios_titulacao_doutorado", 1),
          variacao("meses_medios_titulacao_doutorado", 1), delta_color="inverse",
          help=AJUDA["meses_medios_titulacao_doutorado"])


def linhas(series: list[tuple[str, str, str]], formato: str, zero: bool = True) -> go.Figure:
    fig = go.Figure()
    for coluna, rotulo, cor in series:
        fig.add_trace(
            go.Scatter(
                x=por_ano.index,
                y=por_ano[coluna],
                name=rotulo,
                mode="lines+markers",
                line=dict(color=cor, width=2),
                marker=dict(size=9),
                hovertemplate=f"{rotulo} em %{{x}}: %{{y:{formato}}}<extra></extra>",
            )
        )
    fig.update_xaxes(tickmode="array", tickvals=por_ano.index)
    fig.update_yaxes(tickformat=formato, rangemode="tozero" if zero else "normal")
    estilo(fig)
    fig.update_layout(showlegend=True, legend=dict(orientation="h", y=1.08, x=0), margin=dict(t=40))
    return fig


esq, dir_ = st.columns(2, gap="large")
with esq:
    st.subheader("Evolução")
    st.plotly_chart(
        linhas(
            [
                ("matriculados", "Matriculados", AZUL_ESCURO),
                ("ingressantes", "Ingressantes", AZUL),
                ("titulados", "Titulados", AZUL_CLARO),
            ],
            ",.0f",
        ),
        use_container_width=True,
    )
with dir_:
    st.subheader("Meses até a titulação")
    st.plotly_chart(
        linhas(
            [
                ("meses_medios_titulacao_mestrado", "Mestrado", AZUL),
                ("meses_medios_titulacao_doutorado", "Doutorado", AZUL_ESCURO),
            ],
            ",.1f",
        ),
        use_container_width=True,
    )

st.divider()

# Sem grande área escolhida, compara as grandes áreas; com ela, as áreas de avaliação.
nivel_area = "area_avaliacao" if grandes_areas else "grande_area"
st.subheader(
    f"Meses até a titulação por {'área de avaliação' if grandes_areas else 'grande área'} em {ano}"
)
por_area = (
    agregar_discentes(recorte[recorte["ano_base"] == ano], nivel_area)
    .reset_index()
    .sort_values("meses_medios_titulacao_doutorado", na_position="first")
)
fig = go.Figure()
for coluna, rotulo, cor in [
    ("meses_medios_titulacao_mestrado", "Mestrado", AZUL),
    ("meses_medios_titulacao_doutorado", "Doutorado", AZUL_ESCURO),
]:
    fig.add_trace(
        go.Bar(
            x=por_area[coluna],
            y=por_area[nivel_area],
            name=rotulo,
            orientation="h",
            marker=dict(color=cor, cornerradius=3),
            hovertemplate=f"%{{y}} ({rotulo.lower()}): %{{x:,.1f}} meses<extra></extra>",
        )
    )
fig.update_xaxes(tickformat=",.0f", ticksuffix=" meses", gridcolor="rgba(128,128,128,0.15)")
fig.update_yaxes(showgrid=False)
estilo(fig, altura=120 + 44 * len(por_area))
fig.update_layout(
    barmode="group", bargap=0.25, showlegend=True,
    legend=dict(orientation="h", y=1.02, x=0, yanchor="bottom"), margin=dict(t=40),
)
st.plotly_chart(fig, use_container_width=True)

st.divider()

st.subheader(f"Comparação entre as UFs em {ano}", help=AJUDA["uf_rede"])
indicador = st.columns([2, 4])[0].selectbox(
    "Indicador", list(INDICADORES_DISCENTES), format_func=lambda c: INDICADORES_DISCENTES[c][0],
)
st.caption(ajuda(indicador))
rotulo, casas, sufixo = INDICADORES_DISCENTES[indicador]
formato = f",.{casas}f"

do_ano = agregar_discentes(recorte[recorte["ano_base"] == ano], ["regiao", "uf"]).reset_index()
ranking = do_ano[["uf", indicador]].dropna()
# Para as somas, o total do recorte não serve de referência ao lado de uma UF
if indicador not in SOMAS_DISCENTES and len(ranking) > 1:
    ranking = pd.concat(
        [ranking, pd.DataFrame({"uf": ["Recorte"], indicador: [atual[indicador]]})]
    )
    st.caption("Barra cinza: todas as UFs do recorte juntas.")
ranking = ranking.sort_values(indicador)
cores = [CINZA if uf == "Recorte" else AZUL for uf in ranking["uf"]]
fig = go.Figure(
    go.Bar(
        x=ranking[indicador],
        y=ranking["uf"],
        orientation="h",
        marker=dict(color=cores, cornerradius=4),
        text=ranking[indicador],
        texttemplate=f"%{{text:{formato}}}{sufixo}",
        textposition="outside",
        cliponaxis=False,
        hovertemplate=f"%{{y}}: %{{x:{formato}}}{sufixo}<extra></extra>",
    )
)
fig.update_xaxes(visible=False, range=[0, ranking[indicador].max() * 1.18])
fig.update_yaxes(showgrid=False)
fig.update_layout(bargap=0.3)
st.plotly_chart(estilo(fig, altura=80 + 22 * len(ranking)), use_container_width=True)

with st.expander(f"Ver todos os indicadores das UFs em {ano}"):
    colunas = ["uf", "regiao", "matriculados", "titulados_mestrado", "titulados_doutorado",
               *INDICADORES_DISCENTES]
    formatos = {
        c: st.column_config.NumberColumn(r, format=f"%.{k}f" if k else None, help=ajuda(c))
        for c, (r, k, _) in INDICADORES_DISCENTES.items()
    }
    st.dataframe(
        com_percentuais_discentes(do_ano).sort_values("total_discentes", ascending=False)[colunas],
        hide_index=True,
        use_container_width=True,
        column_config={
            "uf": coluna_texto("uf_rede", "UF"),
            "regiao": coluna_texto("regiao", "Região"),
            "matriculados": coluna_numero("matriculados", "Matriculados"),
            "titulados_mestrado": coluna_numero("titulados_mestrado", "Titulados no mestrado"),
            "titulados_doutorado": coluna_numero("titulados_doutorado", "Titulados no doutorado"),
            **formatos,
        },
    )

st.caption(FONTE)
