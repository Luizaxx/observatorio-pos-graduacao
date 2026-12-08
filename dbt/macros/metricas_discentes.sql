-- Métricas comuns às tabelas agregadas de discentes da camada ouro.
-- Cada linha da prata é um vínculo de um discente com um curso no ano-base:
-- quem se titulou no mestrado e entrou no doutorado no mesmo ano conta nos dois.
-- O tempo médio de titulação vem separado por nível, com a quantidade de
-- titulados que entrou na conta, para o painel poder refazer a média ponderada.
{% macro metricas_discentes() %}
        count(*)                                                        as total_discentes,
        count(*) filter (where situacao = 'MATRICULADO')                as matriculados,
        count(*) filter (where ingressante)                             as ingressantes,
        count(*) filter (where situacao = 'TITULADO')                   as titulados,
        count(*) filter (where situacao in ('DESLIGADO', 'ABANDONOU'))  as desligados_ou_abandonos,
        count(*) filter (where nivel = 'MESTRADO')                      as discentes_mestrado,
        count(*) filter (where nivel = 'DOUTORADO')                     as discentes_doutorado,
        count(*) filter (where situacao = 'TITULADO' and nivel = 'MESTRADO')  as titulados_mestrado,
        count(*) filter (where situacao = 'TITULADO' and nivel = 'DOUTORADO') as titulados_doutorado,
        count(*) filter (where estrangeiro)                             as estrangeiros,
        count(meses_ate_titulacao) filter (where nivel = 'MESTRADO')    as titulados_mestrado_com_tempo,
        round(avg(meses_ate_titulacao) filter (where nivel = 'MESTRADO'), 1)
                                                                        as meses_medios_titulacao_mestrado,
        count(meses_ate_titulacao) filter (where nivel = 'DOUTORADO')   as titulados_doutorado_com_tempo,
        round(avg(meses_ate_titulacao) filter (where nivel = 'DOUTORADO'), 1)
                                                                        as meses_medios_titulacao_doutorado
{% endmacro %}
