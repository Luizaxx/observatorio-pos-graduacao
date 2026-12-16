-- Trabalhos defendidos por programa, instituição e ano-base. Como em
-- fct_discentes_por_programa_ano: num programa em rede nacional cada instituição
-- associada fica numa linha, com a sua UF. Dentro de programa e instituição os
-- demais atributos não variam; o min() só os carrega para o agrupamento.
select
    ano_base,
    codigo_programa,
    codigo_ies_capes,
    sigla_ies,
    regiao,
    uf,
    min(nome_programa)                                          as nome_programa,
    min(grande_area)                                            as grande_area,
    min(codigo_area_avaliacao)                                  as codigo_area_avaliacao,
    min(area_avaliacao)                                         as area_avaliacao,
    count(*)                                                    as total_trabalhos,
    count(*) filter (where tipo_trabalho = 'TESE')              as teses,
    count(*) filter (where tipo_trabalho = 'DISSERTAÇÃO')       as dissertacoes,
    count(*) filter (where tipo_trabalho not in ('TESE', 'DISSERTAÇÃO')) as outros_formatos,
    count(*) filter (where idioma = 'INGLES')                   as em_ingles,
    count(paginas)                                              as trabalhos_com_paginas,
    round(avg(paginas), 0)                                      as paginas_medias
from {{ ref('dim_teses') }}
group by 1, 2, 3, 4, 5, 6
