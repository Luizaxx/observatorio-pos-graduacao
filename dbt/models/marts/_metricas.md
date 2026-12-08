{% docs total_programas %}Programas no recorte, em qualquer situação.{% enddocs %}

{% docs programas_em_funcionamento %}Programas com situação EM FUNCIONAMENTO.{% enddocs %}

{% docs programas_academicos %}Programas da modalidade acadêmica.{% enddocs %}

{% docs programas_profissionais %}Programas da modalidade profissional.{% enddocs %}

{% docs programas_com_doutorado %}Programas que oferecem doutorado (acadêmico ou profissional).{% enddocs %}

{% docs programas_avaliados %}Programas com nota de 1 a 7 (exclui conceito "A").{% enddocs %}

{% docs conceito_medio %}
Média do conceito entre os programas avaliados. Para agregar vários recortes,
pondere por `programas_avaliados`.
{% enddocs %}

{% docs programas_nota_6_7 %}Programas com conceito 6 ou 7 (nível de excelência internacional).{% enddocs %}

{% docs pct_nota_6_7 %}Percentual de programas nota 6 ou 7 entre os avaliados.{% enddocs %}

{% docs total_discentes %}
Vínculos de discentes com cursos no ano-base, em qualquer situação. Quem passa
do mestrado para o doutorado no mesmo ano conta uma vez em cada curso.
{% enddocs %}

{% docs matriculados %}Discentes com situação MATRICULADO no fim do ano-base.{% enddocs %}

{% docs ingressantes %}Discentes que entraram no curso durante o ano-base.{% enddocs %}

{% docs titulados %}Discentes que defenderam e se titularam no ano-base.{% enddocs %}

{% docs desligados_ou_abandonos %}Discentes desligados ou que abandonaram o curso no ano-base.{% enddocs %}

{% docs discentes_mestrado %}Vínculos com cursos de mestrado (acadêmico ou profissional).{% enddocs %}

{% docs discentes_doutorado %}Vínculos com cursos de doutorado (acadêmico ou profissional).{% enddocs %}

{% docs titulados_mestrado %}Titulados no mestrado (acadêmico ou profissional).{% enddocs %}

{% docs titulados_doutorado %}Titulados no doutorado (acadêmico ou profissional).{% enddocs %}

{% docs estrangeiros %}Discentes de nacionalidade estrangeira.{% enddocs %}

{% docs titulados_mestrado_com_tempo %}
Titulados no mestrado com tempo de titulação informado. É o peso de
`meses_medios_titulacao_mestrado` ao agregar recortes.
{% enddocs %}

{% docs meses_medios_titulacao_mestrado %}
Tempo médio, em meses, entre a matrícula e a titulação no mestrado. Para agregar
vários recortes, pondere por `titulados_mestrado_com_tempo`.
{% enddocs %}

{% docs titulados_doutorado_com_tempo %}
Titulados no doutorado com tempo de titulação informado. É o peso de
`meses_medios_titulacao_doutorado` ao agregar recortes.
{% enddocs %}

{% docs meses_medios_titulacao_doutorado %}
Tempo médio, em meses, entre a matrícula e a titulação no doutorado. Para agregar
vários recortes, pondere por `titulados_doutorado_com_tempo`.
{% enddocs %}
