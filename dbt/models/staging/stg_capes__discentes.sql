with origem as (

    select * from {{ source('bronze', 'capes_discentes') }}

),

-- Se o mesmo arquivo for carregado mais de uma vez, fica a carga mais recente.
deduplicado as (

    select
        *,
        row_number() over (
            partition by an_base, id_pessoa, cd_programa_ies, ds_grau_academico_discente
            order by _carregado_em desc
        ) as _ordem
    from origem

),

-- Nome, documento, ano de nascimento e orientador ficam só na bronze: os
-- indicadores não precisam deles, e a prata não guarda dado pessoal à toa.
final as (

    select
        -- chaves
        an_base::int                                           as ano_base,
        id_pessoa::bigint                                      as id_discente,
        cd_programa_ies                                        as codigo_programa,
        ds_grau_academico_discente                             as grau_academico,

        -- vínculo
        case
            when ds_grau_academico_discente like 'DOUTORADO%' then 'DOUTORADO'
            else 'MESTRADO'
        end                                                    as nivel,
        st_ingressante = 'SIM'                                 as ingressante,
        nm_situacao_discente                                   as situacao,
        to_date(left(dt_matricula_discente, 9), 'DDMONYYYY')   as data_matricula,
        to_date(left(dt_situacao_discente, 9), 'DDMONYYYY')    as data_situacao,
        -- vem 0 para quem não se titulou e, em poucos titulados, por falha de registro
        case
            when nm_situacao_discente = 'TITULADO' and qt_mes_titulacao::int > 0
                then qt_mes_titulacao::int
        end                                                    as meses_ate_titulacao,

        -- perfil
        ds_faixa_etaria                                        as faixa_etaria,
        ds_tipo_nacionalidade_discente = 'ESTRANGEIRO'         as estrangeiro,
        nm_pais_nacionalidade_discente                         as pais_nacionalidade,

        -- programa
        nm_programa_ies                                        as nome_programa,
        nm_modalidade_programa                                 as modalidade,
        case
            when cd_conceito_programa ~ '^[1-7]$' then cd_conceito_programa::int
        end                                                    as conceito_programa,
        nm_grande_area_conhecimento                            as grande_area,
        cd_area_avaliacao::int                                 as codigo_area_avaliacao,
        nm_area_avaliacao                                      as area_avaliacao,

        -- instituição
        cd_entidade_capes                                      as codigo_ies_capes,
        sg_entidade_ensino                                     as sigla_ies,
        nm_entidade_ensino                                     as nome_ies,
        ds_dependencia_administrativa                          as dependencia_administrativa,

        -- localização
        upper(trim(nm_regiao))                                 as regiao,
        upper(trim(sg_uf_programa))                            as uf,
        nm_municipio_programa_ies                              as municipio,

        -- linhagem
        _arquivo_origem                                        as arquivo_origem,
        _carregado_em                                          as carregado_em

    from deduplicado
    where _ordem = 1

)

select * from final
