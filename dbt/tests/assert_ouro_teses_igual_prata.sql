-- Todo trabalho da prata tem que chegar à dim_teses e à tabela por programa.
-- Retorna os anos em que alguma das tabelas diverge.
with prata as (
    select ano_base, count(*) as total
    from {{ ref('stg_capes__teses') }}
    group by 1
),

dim as (
    select ano_base, count(*) as total
    from {{ ref('dim_teses') }}
    group by 1
),

por_programa as (
    select ano_base, sum(total_trabalhos) as total
    from {{ ref('fct_teses_por_programa_ano') }}
    group by 1
)

select
    p.ano_base,
    p.total     as total_prata,
    d.total     as total_dim,
    a.total     as total_por_programa
from prata p
left join dim d using (ano_base)
left join por_programa a using (ano_base)
where d.total is distinct from p.total
   or a.total is distinct from p.total
