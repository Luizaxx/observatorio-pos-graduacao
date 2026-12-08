-- Trabalhos defendidos por programa e ano-base. Os atributos do programa se
-- repetem em todas as linhas de um mesmo programa e ano; o min() só os carrega.
select
    ano_base,
    codigo_programa,
    min(nome_programa)                                          as nome_programa,
    min(sigla_ies)                                              as sigla_ies,
    min(regiao)                                                 as regiao,
    min(uf)                                                     as uf,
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
group by 1, 2
