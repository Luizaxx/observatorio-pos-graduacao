import pandas as pd
import streamlit as st

from ajuda import AJUDA
from busca_semantica import ANOS, vetor_da_consulta
from db import consultar, consultar_semelhantes
from graficos import FONTE, nome, numero

GRAUS = ["MESTRADO", "MESTRADO PROFISSIONAL", "DOUTORADO", "DOUTORADO PROFISSIONAL"]
TAMANHO_TRECHO = 400
EXEMPLOS = [
    "inteligência artificial na agricultura",
    "violência doméstica contra mulheres",
    "ensino de matemática para alunos surdos",
]

st.title("Busca de teses e dissertações")
st.caption(
    "Descreva um tema com suas palavras: a busca compara o sentido do texto com o "
    "título, as palavras-chave e o resumo de cada trabalho, mesmo sem as mesmas palavras."
)

# As tabelas só existem depois que as DAGs rodam; o Postgres reclama de tabela
# inexistente mesmo dentro de um where falso, por isso a checagem vem antes.
prontas = consultar(
    "select to_regclass('busca.teses_embeddings') is not null"
    " and to_regclass('ouro.dim_teses') is not null as prontas"
).loc[0, "prontas"]
situacao = (
    consultar(
        """
        with recorte as (
            select max(ano_base) - :anos + 1 as primeiro_ano from ouro.dim_teses
        )
        select
            (select primeiro_ano from recorte) as primeiro_ano,
            (select max(ano_base) from ouro.dim_teses) as ultimo_ano,
            (select count(*) from ouro.dim_teses
             where ano_base >= (select primeiro_ano from recorte)) as trabalhos,
            (select count(*) from busca.teses_embeddings) as indexados
        """,
        anos=ANOS,
    )
    if prontas
    else None
)
if situacao is None or situacao.loc[0, "indexados"] == 0:
    st.info(
        "A busca ainda não está pronta. Rode a DAG **ingest_capes_teses** no Airflow: "
        "depois dela a transform_dbt e a **embeddings_teses** rodam sozinhas."
    )
    st.stop()

primeiro_ano, ultimo_ano, trabalhos, indexados = situacao.loc[
    0, ["primeiro_ano", "ultimo_ano", "trabalhos", "indexados"]
].astype(int)
periodo = f"de {ultimo_ano}" if primeiro_ano == ultimo_ano else f"de {primeiro_ano} a {ultimo_ano}"
st.caption(f"A busca cobre os trabalhos do ano-base {periodo}.")
if indexados < trabalhos:
    st.warning(
        f"Busca parcial: {numero(indexados)} de {numero(trabalhos)} trabalhos já foram "
        "processados pela DAG embeddings_teses."
    )

filtros_disponiveis = consultar(
    """
    select distinct grande_area, uf
    from ouro.dim_teses
    """
)

consulta = st.text_input(
    "Tema", placeholder="Ex.: " + "; ".join(EXEMPLOS), max_chars=300,
    help=AJUDA["busca_tema"],
)

f1, f2, f3, f4 = st.columns([3, 2, 3, 1])
grandes_areas = f1.multiselect(
    "Grande área", sorted(filtros_disponiveis["grande_area"].unique()),
    format_func=nome, placeholder="Todas", help=AJUDA["grande_area"],
)
ufs = f2.multiselect(
    "UF", sorted(filtros_disponiveis["uf"].unique()), placeholder="Todas",
    help="Estado da instituição onde o trabalho foi defendido.",
)
graus = f3.multiselect(
    "Grau", GRAUS, format_func=str.capitalize, placeholder="Todos", help=AJUDA["grau_trabalho"]
)
limite = f4.selectbox("Resultados", [10, 25, 50, 100], index=1, help=AJUDA["resultados"])

if not consulta.strip():
    st.stop()

# Só os filtros escolhidos entram no SQL; os valores vão sempre como parâmetros.
condicoes, params = [], {"vetor": vetor_da_consulta(consulta), "limite": limite}
if grandes_areas:
    condicoes.append("d.grande_area = any(:grandes_areas)")
    params["grandes_areas"] = grandes_areas
if ufs:
    condicoes.append("d.uf = any(:ufs)")
    params["ufs"] = ufs
if graus:
    condicoes.append("d.grau_academico = any(:graus)")
    params["graus"] = graus

resultado = consultar_semelhantes(
    f"""
    select
        1 - (e.embedding <=> cast(:vetor as halfvec)) as similaridade,
        d.titulo, d.tipo_trabalho, d.grau_academico, d.ano_base, d.data_titulacao,
        d.nome_autor, d.nome_orientador, d.nome_programa, d.sigla_ies, d.uf,
        d.grande_area, d.area_avaliacao, d.palavras_chave, d.resumo, d.url_texto_completo
    from busca.teses_embeddings e
    join ouro.dim_teses d using (id_producao)
    {"where " + " and ".join(condicoes) if condicoes else ""}
    order by e.embedding <=> cast(:vetor as halfvec)
    limit :limite
    """,
    **params,
)
# o iterative_scan pode devolver vizinhos fora de ordem por pouco
resultado = resultado.sort_values("similaridade", ascending=False, ignore_index=True)

st.divider()

esq, dir_ = st.columns([4, 1], vertical_alignment="bottom")
total = len(resultado)
esq.markdown(
    f"**{numero(total)} {'trabalho mais próximo' if total == 1 else 'trabalhos mais próximos'}**"
    " do tema, do mais próximo para o menos próximo"
)
exportar = resultado.drop(columns=["resumo"])
exportar["similaridade"] = exportar["similaridade"].round(4)
# Separador ";" e BOM para o Excel em português abrir o arquivo direto
dir_.download_button(
    "Baixar CSV",
    exportar.to_csv(index=False, sep=";").encode("utf-8-sig"),
    file_name="teses_dissertacoes.csv",
    mime="text/csv",
    disabled=total == 0,
    use_container_width=True,
)

if not total:
    st.info("Nenhum trabalho encontrado com esses filtros.")
    st.stop()

for t in resultado.itertuples():
    with st.container(border=True):
        # Títulos ficam como a CAPES publica, pelo mesmo motivo dos nomes de
        # programas: siglas. A similaridade não aparece: no e5 ela fica quase toda
        # entre 0,8 e 0,9, e um percentual daria a impressão errada de precisão.
        st.markdown(f"**{t.titulo}**")
        data = t.data_titulacao.strftime("%d/%m/%Y") if pd.notna(t.data_titulacao) else t.ano_base
        st.caption(
            f"{t.tipo_trabalho.capitalize()} ({t.grau_academico.lower()}) · {data} · "
            f"{t.nome_autor} · orientação de {t.nome_orientador}  \n"
            f"{t.nome_programa} · {t.sigla_ies} ({t.uf}) · "
            f"{nome(t.area_avaliacao or t.grande_area)}"
        )
        resumo = t.resumo or "Resumo não informado."
        # trecho cortado no fim de uma palavra; o resto fica no expander
        if len(resumo) > TAMANHO_TRECHO:
            st.write(resumo[:TAMANHO_TRECHO].rsplit(" ", 1)[0] + "…")
        else:
            st.write(resumo)
        with st.expander("Resumo completo e palavras-chave"):
            if t.palavras_chave:
                st.markdown("**Palavras-chave:** " + t.palavras_chave.replace(";", "; "))
            st.write(resumo)
        st.link_button("Ver na Plataforma Sucupira", t.url_texto_completo)

st.caption(FONTE + " Catálogo de Teses e Dissertações.")
