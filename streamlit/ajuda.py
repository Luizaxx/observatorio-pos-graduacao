"""Textos de ajuda (tooltips) do painel, num lugar só para que a mesma coisa seja
explicada do mesmo jeito em todas as páginas. As chaves são os nomes das colunas
da camada ouro; as definições seguem dbt/models/marts/_metricas.md."""

import streamlit as st

AJUDA = {
    # filtros e recortes
    "ano_base": (
        "Ano a que os dados se referem. A CAPES coleta as informações dos programas "
        "uma vez por ano, na Plataforma Sucupira."
    ),
    "uf": "Estado da instituição onde o programa funciona.",
    "uf_rede": (
        "Estado da instituição. Programas em rede nacional, como o PROFMAT, contam "
        "em cada instituição associada, na UF dela."
    ),
    "regiao": "Região do Brasil da instituição.",
    "grande_area": (
        "Uma das nove grandes áreas do conhecimento da CAPES, como Ciências da Saúde "
        "ou Engenharias. Cada uma reúne várias áreas de avaliação."
    ),
    "area_avaliacao": (
        "Área em que a CAPES avalia o programa, como Computação ou Medicina I. "
        "Programas da mesma área são comparados entre si."
    ),
    "modalidade": (
        "Acadêmica: forma pesquisadores e docentes. Profissional: voltada à "
        "aplicação no mercado de trabalho."
    ),
    "conceito": (
        "Nota da CAPES na avaliação, de 1 a 7. 3 é o mínimo para o programa "
        "continuar funcionando, 5 é a nota máxima de quem só tem mestrado e 6 ou 7 "
        "indicam nível de excelência internacional. Sem avaliação: programa novo, "
        "que ainda não passou por uma avaliação."
    ),
    "grau": "Cursos que o programa oferece: mestrado, doutorado ou os dois.",
    "grau_trabalho": (
        "Nível do curso em que o trabalho foi defendido. Dissertações são de "
        "mestrado e teses, de doutorado."
    ),
    "situacao": "Em funcionamento ou em desativação, segundo a última coleta.",
    "indicador": "O que os gráficos desta seção comparam.",
    # programas
    "total_programas": (
        "Programas de pós-graduação no recorte, em qualquer situação. Um programa "
        "pode oferecer mestrado, doutorado ou os dois."
    ),
    "programas_avaliados": (
        "Programas com nota de 1 a 7. Programas novos, ainda sem avaliação, ficam fora."
    ),
    "conceito_medio": "Média da nota CAPES (1 a 7) entre os programas avaliados.",
    "pct_doutorado": "Percentual dos programas que oferecem doutorado, acadêmico ou profissional.",
    "pct_nota_6_7": (
        "Percentual dos programas avaliados com nota 6 ou 7, o nível de excelência "
        "internacional."
    ),
    "pct_profissionais": "Percentual dos programas da modalidade profissional.",
    # discentes
    "total_discentes": (
        "Vínculos de estudantes com cursos no ano-base, em qualquer situação. Quem "
        "passou do mestrado para o doutorado no ano conta uma vez em cada curso."
    ),
    "matriculados": "Discentes com situação MATRICULADO no fim do ano-base.",
    "ingressantes": "Discentes que entraram no curso durante o ano-base.",
    "titulados": "Discentes que defenderam e receberam o título no ano-base.",
    "titulados_mestrado": "Titulados no mestrado, acadêmico ou profissional.",
    "titulados_doutorado": "Titulados no doutorado, acadêmico ou profissional.",
    "pct_doutorado_discentes": "Percentual dos discentes que estão em cursos de doutorado.",
    "pct_desligados": (
        "Percentual dos discentes que foram desligados ou abandonaram o curso no ano-base."
    ),
    "pct_estrangeiros": "Percentual dos discentes de nacionalidade estrangeira.",
    "meses_medios_titulacao_mestrado": (
        "Tempo médio, em meses, entre a matrícula e a titulação de quem se titulou "
        "no mestrado no ano-base."
    ),
    "meses_medios_titulacao_doutorado": (
        "Tempo médio, em meses, entre a matrícula e a titulação de quem se titulou "
        "no doutorado no ano-base."
    ),
    # busca
    "busca_programa": (
        "Procura cada palavra no nome do programa, na sigla e no nome da instituição, "
        "sem diferenciar acentos e maiúsculas."
    ),
    "busca_tema": (
        "Busca semântica: compara o sentido do texto com o título, as palavras-chave "
        "e o resumo de cada trabalho. Não precisa usar as mesmas palavras do trabalho."
    ),
    "resultados": "Quantos trabalhos mostrar, do mais próximo do tema para o menos próximo.",
}


def coluna_numero(chave: str, rotulo: str, casas: int = 0, **kwargs):
    """Coluna numérica de tabela com o tooltip do glossário."""
    formato = f"%.{casas}f" if casas else None
    return st.column_config.NumberColumn(rotulo, format=formato, help=AJUDA.get(chave), **kwargs)


def coluna_texto(chave: str, rotulo: str, **kwargs):
    """Coluna de texto de tabela com o tooltip do glossário."""
    return st.column_config.TextColumn(rotulo, help=AJUDA.get(chave), **kwargs)
