with discentes as (

    select * from {{ ref('stg_capes__discentes') }}

),

-- Como em fct_programas_por_area_ano: o nome mais recente de cada área de
-- avaliação, para a série histórica não quebrar quando uma área é renomeada.
nome_atual_area as (

    select distinct on (codigo_area_avaliacao)
        codigo_area_avaliacao,
        area_avaliacao
    from discentes
    order by codigo_area_avaliacao, ano_base desc

)

-- Os atributos do programa se repetem em todas as linhas de um mesmo programa
-- e ano; o min() só os carrega para o agrupamento por programa.
select
    d.ano_base,
    d.codigo_programa,
    min(d.nome_programa)        as nome_programa,
    min(d.sigla_ies)            as sigla_ies,
    min(d.modalidade)           as modalidade,
    min(d.regiao)               as regiao,
    min(d.uf)                   as uf,
    min(d.grande_area)          as grande_area,
    min(d.codigo_area_avaliacao) as codigo_area_avaliacao,
    min(n.area_avaliacao)       as area_avaliacao,
{{ metricas_discentes() }}
from discentes d
join nome_atual_area n using (codigo_area_avaliacao)
group by 1, 2
