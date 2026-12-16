-- Todo trabalho da prata tem que chegar à dim_teses e à tabela por programa, na
-- mesma UF. Comparar por UF pega programas em rede somados na UF errada, o que o
-- total nacional não mostra. Retorna os anos e UFs em que alguma tabela diverge.
with prata as (
    select ano_base, uf, count(*) as total
    from {{ ref('stg_capes__teses') }}
    group by 1, 2
),

dim as (
    select ano_base, uf, count(*) as total
    from {{ ref('dim_teses') }}
    group by 1, 2
),

por_programa as (
    select ano_base, uf, sum(total_trabalhos) as total
    from {{ ref('fct_teses_por_programa_ano') }}
    group by 1, 2
)

select
    ano_base,
    uf,
    p.total     as total_prata,
    d.total     as total_dim,
    a.total     as total_por_programa
from prata p
full join dim d using (ano_base, uf)
full join por_programa a using (ano_base, uf)
where d.total is distinct from p.total
   or a.total is distinct from p.total
