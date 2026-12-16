-- O total de discentes por ano e UF na tabela por programa tem que ser igual ao
-- da prata. Comparar por UF pega programas em rede somados na UF errada, o que o
-- total nacional não mostra. Retorna os anos e UFs em que ela diverge.
with prata as (
    select ano_base, uf, count(*) as total
    from {{ ref('stg_capes__discentes') }}
    group by 1, 2
),

por_programa as (
    select ano_base, uf, sum(total_discentes) as total
    from {{ ref('fct_discentes_por_programa_ano') }}
    group by 1, 2
)

select
    ano_base,
    uf,
    p.total     as total_prata,
    g.total     as total_por_programa
from prata p
full join por_programa g using (ano_base, uf)
where g.total is distinct from p.total
