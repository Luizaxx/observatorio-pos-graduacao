with origem as (

    select * from {{ source('bronze', 'capes_teses') }}

),

-- Se o mesmo trabalho aparecer mais de uma vez, fica a carga e o ano mais recentes.
deduplicado as (

    select
        *,
        row_number() over (
            partition by id_producao_intelectual
            order by _carregado_em desc, an_base desc
        ) as _ordem
    from origem

),

-- O catálogo é público e identifica autor e orientador de cada trabalho, por
-- isso os nomes ficam. Os identificadores das pessoas ficam só na bronze.
final as (

    select
        -- chaves
        id_producao_intelectual::bigint                        as id_producao,
        an_base::int                                           as ano_base,

        -- trabalho
        trim(nm_producao)                                      as titulo,
        nm_subtipo_producao                                    as tipo_trabalho,
        nm_grau_academico                                      as grau_academico,
        case
            when nm_grau_academico like 'DOUTORADO%' then 'DOUTORADO'
            else 'MESTRADO'
        end                                                    as nivel,
        to_date(left(dt_titulacao, 9), 'DDMONYYYY')            as data_titulacao,
        to_date(left(dt_matricula, 9), 'DDMONYYYY')            as data_matricula,
        nullif(trim(ds_palavra_chave), '')                     as palavras_chave,
        nullif(trim(ds_resumo), '')                            as resumo,
        nullif(trim(ds_keyword), '')                           as palavras_chave_ingles,
        nullif(trim(ds_abstract), '')                          as resumo_ingles,
        nm_idioma                                              as idioma,
        -- "0" aparece quando o programa não informou
        nullif(case when nr_paginas ~ '^\d+$' then nr_paginas::int end, 0) as paginas,
        nullif(nm_area_concentracao, 'NÃO INFORMADO')          as area_concentracao,
        nullif(nm_linha_pesquisa, 'NÃO INFORMADO')             as linha_pesquisa,
        ds_url_texto_completo                                  as url_texto_completo,
        nullif(ds_biblioteca_depositaria, 'NÃO INFORMADO')     as biblioteca_depositaria,

        -- pessoas
        nm_discente                                            as nome_autor,
        nm_orientador                                          as nome_orientador,

        -- programa
        cd_programa                                            as codigo_programa,
        nm_programa                                            as nome_programa,
        nm_grande_area_conhecimento                            as grande_area,
        nm_area_conhecimento                                   as area_conhecimento,
        nm_area_avaliacao                                      as area_avaliacao,

        -- instituição
        cd_entidade_capes                                      as codigo_ies_capes,
        sg_entidade_ensino                                     as sigla_ies,
        nm_entidade_ensino                                     as nome_ies,

        -- localização
        upper(trim(nm_regiao))                                 as regiao,
        upper(trim(sg_uf_ies))                                 as uf,

        -- linhagem
        _arquivo_origem                                        as arquivo_origem,
        _carregado_em                                          as carregado_em

    from deduplicado
    where _ordem = 1

)

select * from final
