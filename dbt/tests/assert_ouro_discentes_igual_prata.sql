-- O total de discentes por ano na tabela por programa tem que ser igual ao da prata.
-- Retorna os anos em que ela diverge.
with prata as (
    select ano_base, count(*) as total
    from {{ ref('stg_capes__discentes') }}
    group by 1
),

por_programa as (
    select ano_base, sum(total_discentes) as total
    from {{ ref('fct_discentes_por_programa_ano') }}
    group by 1
)

select
    p.ano_base,
    p.total     as total_prata,
    g.total     as total_por_programa
from prata p
left join por_programa g using (ano_base)
where g.total is distinct from p.total
