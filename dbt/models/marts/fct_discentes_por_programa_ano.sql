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

-- Uma linha por programa, instituição e ano. Programas em rede nacional
-- (PROFMAT, PROFLETRAS, PROFNIT...) têm discentes em dezenas de instituições
-- associadas, cada uma na sua UF: agrupar só por programa somava todos numa UF
-- só. Dentro de programa e instituição os demais atributos não variam; o min()
-- só os carrega para o agrupamento.
select
    d.ano_base,
    d.codigo_programa,
    d.codigo_ies_capes,
    d.sigla_ies,
    d.regiao,
    d.uf,
    min(d.nome_programa)        as nome_programa,
    min(d.modalidade)           as modalidade,
    min(d.grande_area)          as grande_area,
    min(d.codigo_area_avaliacao) as codigo_area_avaliacao,
    min(n.area_avaliacao)       as area_avaliacao,
{{ metricas_discentes() }}
from discentes d
join nome_atual_area n using (codigo_area_avaliacao)
group by 1, 2, 3, 4, 5, 6
