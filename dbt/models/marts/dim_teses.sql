with teses as (

    select * from {{ ref('stg_capes__teses') }}

),

programas as (

    select * from {{ ref('stg_capes__programas') }}

),

-- O catálogo de teses traz o nome da área de avaliação, mas não o código.
-- O código vem do programa no mesmo ano-base; se o programa não estiver na
-- base de programas, vem do nome da área. O nome usado é o mais recente, como
-- nas outras tabelas de área.
area_do_programa as (

    select codigo_programa, ano_base, codigo_area_avaliacao
    from programas

),

codigo_por_nome as (

    select distinct on (area_avaliacao)
        area_avaliacao,
        codigo_area_avaliacao
    from programas
    order by area_avaliacao, ano_base desc

),

nome_atual_area as (

    select distinct on (codigo_area_avaliacao)
        codigo_area_avaliacao,
        area_avaliacao
    from programas
    order by codigo_area_avaliacao, ano_base desc

),

com_area as (

    select
        t.*,
        coalesce(p.codigo_area_avaliacao, c.codigo_area_avaliacao) as codigo_area_avaliacao_programa
    from teses t
    left join area_do_programa p using (codigo_programa, ano_base)
    left join codigo_por_nome c using (area_avaliacao)

)

select
    t.id_producao,
    t.ano_base,
    t.titulo,
    t.tipo_trabalho,
    t.grau_academico,
    t.nivel,
    t.data_titulacao,
    t.nome_autor,
    t.nome_orientador,
    t.palavras_chave,
    t.resumo,
    t.idioma,
    t.paginas,
    t.url_texto_completo,
    t.codigo_programa,
    t.nome_programa,
    t.codigo_ies_capes,
    t.sigla_ies,
    t.nome_ies,
    t.grande_area,
    t.area_conhecimento,
    t.codigo_area_avaliacao_programa                           as codigo_area_avaliacao,
    coalesce(n.area_avaliacao, t.area_avaliacao)               as area_avaliacao,
    t.regiao,
    t.uf,
    -- muda quando o texto usado na busca semântica muda; a DAG de embeddings
    -- usa isso para recalcular só o que for novo ou alterado
    md5(concat_ws('|', t.titulo, t.palavras_chave, t.resumo))  as hash_texto
from com_area t
left join nome_atual_area n on n.codigo_area_avaliacao = t.codigo_area_avaliacao_programa
