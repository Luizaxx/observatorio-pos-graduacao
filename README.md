# Observatório da Pós-Graduação Brasileira

[![CI](https://github.com/Luizaxx/observatorio-pos-graduacao/actions/workflows/ci.yml/badge.svg)](https://github.com/Luizaxx/observatorio-pos-graduacao/actions/workflows/ci.yml)

Pipeline de dados de ponta a ponta sobre os dados abertos da CAPES (Plataforma Sucupira): programas, discentes e o catálogo de teses e dissertações. Ingestão orquestrada com **Apache Airflow**, arquivos brutos num data lake **MinIO** (compatível com S3), armazenamento em **PostgreSQL** com arquitetura medalhão (bronze → prata → ouro), transformação e testes de qualidade com **dbt**, busca semântica com **pgvector** e embeddings calculados em CPU, e painel interativo em **Streamlit**. A CI no **GitHub Actions** roda lint, testes e o `dbt build` sobre amostras dos dados a cada pull request. Tudo sobe com Docker e usa apenas ferramentas open source.

## Arquitetura

```
 Portal de Dados Abertos CAPES (API CKAN)
              │
              ▼
 ┌─────────────────────────────── Airflow ───────────────────────────────┐
 │                                                                       │
 │  ingest_capes_programas ─┐                                            │
 │  ingest_capes_discentes ─┼─► transform_dbt ──► embeddings_teses       │
 │  ingest_capes_teses ─────┘   ─────────────     ────────────────       │
 │  ───────────────────────     fontes_ausentes   gerar_embeddings       │
 │  descobrir_recursos          dbt_deps            └─► criar_indice     │
 │    └─► baixar_para_lake        └─► dbt_build                          │
 │          └─► carregar_bronze                                          │
 │                └─► validar_bronze                                     │
 │                                                                       │
 └────────┬───────────────────────────┬───────────────────┬──────────────┘
          ▼                           ▼                   ▼
   MinIO (data lake)       PostgreSQL + pgvector (observatorio)
   s3://datalake/raw/    bronze ─► prata ─► ouro      busca.teses_embeddings
          │                 ▲                │                   │
          └─────────────────┘                └─────────┬─────────┘
                                                       ▼
                                           Streamlit (painel, :8501)
```

Cada fonte tem sua DAG de ingestão, que roda semanalmente. Ela leva os CSVs da CAPES para a zona raw do data lake e, de lá, carrega a bronze. Quando uma delas termina com sucesso, publica o Dataset da sua tabela bronze, e isso dispara a `transform_dbt`, que reconstrói a prata e a ouro e roda os testes. Ao terminar, a `transform_dbt` publica o Dataset da `dim_teses`, que dispara a `embeddings_teses`: ela calcula os vetores dos trabalhos do último ano-base que ainda não têm vetor, para a busca semântica. O painel lê a camada ouro e os embeddings.

## Camadas

| Camada | Schema | Conteúdo | Quem escreve |
|---|---|---|---|
| Raw | MinIO, `s3://datalake/raw/capes/` | Os CSVs da CAPES como foram publicados, um objeto por arquivo | Airflow |
| Bronze | `bronze` | Os CSVs do lake em tabelas, tudo em texto, com colunas de linhagem | Airflow |
| Prata | `prata` | `stg_capes__programas`, `stg_capes__discentes` e `stg_capes__teses`: dado tipado, com nomes legíveis e sem dados pessoais desnecessários | dbt |
| Ouro | `ouro` | Dimensões e fatos prontos para o painel (tabela abaixo) | dbt |
| Busca | `busca` | `teses_embeddings`: um vetor por trabalho, com índice HNSW | Airflow |

| Fonte | Tabelas na ouro | Métricas |
|---|---|---|
| Programas | `dim_programas`, `fct_programas_por_uf_ano`, `fct_programas_por_area_ano` | Total de programas, em funcionamento, acadêmicos, profissionais, com doutorado, conceito médio e programas nota 6 ou 7 |
| Discentes | `fct_discentes_por_programa_ano` | Discentes, matriculados, ingressantes, titulados, desligados ou abandonos, estrangeiros, por nível, e tempo médio até a titulação no mestrado e no doutorado |
| Teses e dissertações | `dim_teses` (catálogo pronto para a busca), `fct_teses_por_programa_ano` | Trabalhos defendidos por formato (tese, dissertação, outros), em inglês e média de páginas |

As tabelas de programas por UF e por área têm as mesmas métricas. As de discentes e teses são por programa e instituição e trazem UF, região e área, para o painel filtrar e reagregar como quiser. Médias vêm acompanhadas da quantidade que as pesa.

## Estrutura

```
observatorio-pos-graduacao/
├── dags/
│   ├── ingestao_capes.py           # fluxo de ingestão comum às fontes
│   ├── ingest_capes_*.py           # uma DAG de ingestão por fonte
│   ├── transform_dbt.py            # DAG que roda o dbt
│   ├── embeddings_teses.py         # DAG da busca semântica
│   ├── datasets.py                 # Datasets que ligam as DAGs
│   ├── datalake.py                 # zona raw no MinIO (API S3)
│   ├── carga_bronze.py             # carga lake → bronze, usada também na CI
│   ├── capes_utils.py              # funções puras da ingestão (testadas)
│   └── embeddings_utils.py         # funções puras da busca semântica (testadas)
├── dbt/
│   ├── models/staging/             # bronze → prata
│   ├── models/marts/               # prata → ouro
│   ├── macros/                     # métricas compartilhadas e nome dos schemas
│   ├── tests/                      # testes singulares
│   └── profiles.yml                # conexão via variáveis de ambiente
├── embeddings/requirements.txt     # venv do fastembed na imagem do Airflow
├── streamlit/
│   ├── app.py                      # navegação entre as páginas
│   ├── paginas/                    # visão geral, por UF, por área, discentes e as buscas
│   ├── db.py                       # conexão, consultas em cache e busca vetorial
│   ├── busca_semantica.py          # embedding das consultas
│   ├── indicadores.py              # agregação dos indicadores
│   ├── graficos.py                 # estilo dos gráficos e formatação
│   ├── dados/ufs.geojson           # malha das UFs (IBGE)
│   └── Dockerfile
├── sql/init/                       # cria banco do Airflow, schemas e extensão pgvector
├── tests/                          # testes com pytest
│   └── amostras/                   # amostras dos CSVs da CAPES usadas na CI
├── scripts/                        # gera as amostras e as carrega fora do Airflow
├── .github/workflows/ci.yml        # CI no GitHub Actions
├── docs/img/                       # capturas de tela do painel
├── Dockerfile                      # Airflow + dbt
├── docker-compose.yml
├── .env.example
├── ruff.toml                       # lint do Python
└── requirements-dev.txt            # dependências dos testes fora do Docker
```

## Como rodar

Pré-requisitos: Docker e Docker Compose, e uns 15 GB livres em disco. Os CSVs de 2021 a 2024 somam cerca de 2,7 GB no data lake (quase 2 GB só de teses), e o banco fica com algumas vezes isso.

```bash
cp .env.example .env
# Linux: coloque o resultado de `id -u` em AIRFLOW_UID no .env
# data/modelos precisa existir antes: senão o Docker a cria como root e o Airflow
# não consegue baixar o modelo de embeddings
mkdir -p data/modelos logs
docker compose up -d --build
```

1. Acesse http://localhost:8080 (usuário e senha: `admin` / `admin`).
2. Ative as DAGs **`ingest_capes_programas`**, **`ingest_capes_discentes`**, **`ingest_capes_teses`**, **`transform_dbt`** e **`embeddings_teses`**.
3. Dispare as três ingestões com ▶ *Trigger DAG*, começando pela de programas. A `transform_dbt` começa sozinha depois de cada uma, e a `embeddings_teses` depois da `transform_dbt`.

A primeira execução da `embeddings_teses` é a mais demorada: são cerca de 92 mil trabalhos no último ano-base, a uns 10 por segundo em CPU (umas 2,5 horas num notebook, menos numa máquina com mais núcleos). Ela grava em lotes, então pode ser interrompida e continua de onde parou. O painel já busca nos trabalhos processados e avisa enquanto a busca está parcial. Nas execuções seguintes só entram os trabalhos novos ou alterados. Para buscar em mais anos, aumente `EMBEDDINGS_ANOS` no `.env` (o tempo cresce na mesma proporção).
4. Confira o resultado:

```bash
docker compose exec postgres psql -U obs -d observatorio \
  -c "SELECT ano_base, uf, total_programas, conceito_medio FROM ouro.fct_programas_por_uf_ano ORDER BY 1 DESC, 3 DESC LIMIT 5;"
```

5. Depois que a `transform_dbt` terminar, abra o painel em http://localhost:8501.

O Postgres fica exposto no host na porta **5434**, para não conflitar com outros bancos locais.

| Serviço | Endereço |
|---|---|
| Painel (Streamlit) | http://localhost:8501 |
| Airflow | http://localhost:8080 |
| PostgreSQL | `localhost:5434` |
| MinIO (console) | http://localhost:9001 |
| MinIO (API S3) | http://localhost:9000 |

## Data lake (MinIO)

Os CSVs baixados da CAPES ficam no bucket `datalake` do MinIO, um objeto por arquivo publicado:

```
datalake/raw/capes/
├── programas/br_capes_colsucup_prog_2024_2025_12_01.csv
├── discentes/br_capes_colsucup_discentes_2024_2025_12_01.csv
└── teses/br_capes_btd_2024_2025_12_01.csv
```

Cada objeto guarda nos metadados a URL de origem e a data da coleta. Na bronze, a coluna `_arquivo_origem` aponta para o objeto de onde cada linha veio (`s3://datalake/raw/capes/...`).

Para navegar no lake, abra o console em http://localhost:9001 com o usuário e a senha do `.env` (`MINIO_ROOT_USER` e `MINIO_ROOT_PASSWORD`). Pela linha de comando:

```bash
docker compose exec minio sh -c 'mc alias set lake http://localhost:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && mc ls --recursive lake/datalake'
```

As DAGs falam com o MinIO pela conexão `datalake` do Airflow, definida em `AIRFLOW_CONN_DATALAKE` no `docker-compose.yml`. Como só a API S3 é usada, trocar o MinIO por outro armazenamento compatível (ou pelo próprio S3) é mudar essa conexão.

## Painel

O painel tem seis páginas. Todas usam a coleta mais recente por padrão e os números seguem o padrão brasileiro (4.635 / 4,38). Indicadores, filtros e colunas das tabelas têm um ícone **?** com a definição de cada um; os textos ficam todos em `streamlit/ajuda.py`, para a mesma coisa ser explicada do mesmo jeito em todas as páginas.

**Visão geral:** números do último ano-base com a variação em relação ao anterior (programas, conceito médio, % com doutorado e % com nota 6 ou 7), evolução do total de programas e distribuição por região.

![Visão geral](docs/img/visao-geral.png)

**Por UF:** mapa do Brasil colorido pelo indicador escolhido, ranking dos estados com o Brasil como referência, tabela com todos os indicadores e evolução de uma UF ao longo dos anos.

![Indicadores por UF](docs/img/por-uf.png)

**Por área:** comparação entre as grandes áreas do conhecimento, ranking das áreas de avaliação dentro da grande área escolhida e evolução de cada área.

![Indicadores por área](docs/img/por-area.png)

**Busca de programas:** busca por nome do programa ou da instituição (sem diferenciar acentos e maiúsculas), filtros por UF, grande área, modalidade e conceito, e exportação do resultado em CSV.

![Busca de programas](docs/img/busca.png)

**Discentes:** filtros por ano-base, UF e grande área. Números do ano com a variação em relação ao anterior, evolução de matriculados, ingressantes e titulados, meses até a titulação no mestrado e no doutorado ao longo dos anos e por área, e comparação entre as UFs.

![Discentes](docs/img/discentes.png)

**Busca de teses:** busca semântica no catálogo de teses e dissertações do último ano-base. A pessoa descreve um tema com suas palavras ("inteligência artificial na agricultura") e o painel mostra os trabalhos de sentido mais próximo, mesmo sem as mesmas palavras, com título, grau, programa, instituição, trecho do resumo e link para a Plataforma Sucupira. Tem filtros por grande área, UF e grau e exportação em CSV.

![Busca de teses](docs/img/busca-teses.png)

O código do painel fica montado no container, então ele recarrega ao salvar um arquivo. Se uma mudança não aparecer, reinicie o serviço com `docker compose restart streamlit`.

## Transformação com dbt

No dia a dia o dbt roda pelo Airflow. Para desenvolver os modelos, dá para rodar no host com o compose no ar:

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r dbt/requirements.txt
cd dbt
../.venv/bin/dbt deps --profiles-dir .
../.venv/bin/dbt build --profiles-dir .
```

A conexão usa `localhost:5434` e o usuário do `.env` por padrão. Dá para trocar com `DBT_HOST`, `DBT_PORT`, `POSTGRES_USER` e `POSTGRES_PASSWORD`.

### Documentação dos modelos

Todos os modelos e colunas estão descritos nos arquivos `.yml`. Para ver a documentação com o grafo de linhagem:

```bash
cd dbt
../.venv/bin/dbt docs generate --profiles-dir .
../.venv/bin/dbt docs serve --profiles-dir . --port 8081
```

E abra http://localhost:8081.

### Testes de qualidade

O `dbt build` roda 75 testes junto com os modelos. Se algum falhar, a `transform_dbt` falha e os modelos seguintes não são atualizados.

- **Prata:** chave única (programa e ano-base; discente, curso e ano-base; trabalho), campos obrigatórios, valores aceitos para UF, região, modalidade, grau e situação, conceito entre 1 e 7 e tempo de titulação só para titulados.
- **Ouro:** chave única em cada tabela, métricas dentro da faixa esperada e ligação das tabelas de discentes e teses com a `dim_programas` (todo programa precisa existir nela).
- **`assert_ouro_total_igual_prata`**, **`assert_ouro_discentes_igual_prata`** e **`assert_ouro_teses_igual_prata`:** os totais por ano nas tabelas da ouro têm que bater com a prata.

## Testes e CI

A cada pull request e a cada push na `main`, o GitHub Actions roda quatro jobs (`.github/workflows/ci.yml`):

| Job | O que verifica |
|---|---|
| Lint (ruff) | Estilo e erros comuns no Python, com a configuração do `ruff.toml` |
| Testes e DAGs | Testes com pytest e as DAGs carregadas no Airflow 2.10.5: sem erro de importação, as cinco DAGs presentes, as ingestões passando pelo lake e os Datasets ligando as DAGs |
| docker compose | O `docker-compose.yml` é válido com o `.env.example` |
| dbt e painel com amostras | Sobe Postgres com pgvector e MinIO, carrega as amostras de `tests/amostras` no lake e na bronze com o mesmo código da ingestão, roda o `dbt build` com os 75 testes e abre as seis páginas do painel |

As amostras têm 30 programas em dois anos-base, mais um programa em rede nacional (PROFMAT) com discentes e trabalhos em três UFs, e os discentes e trabalhos desses programas no último ano, com o mesmo encoding e as mesmas colunas dos arquivos da CAPES. Dados pessoais foram trocados por valores fictícios. Para refazê-las, se a CAPES mudar o formato dos arquivos: `python scripts/gerar_amostras.py`.

Para rodar os testes no host:

```bash
# venv separado do .venv do dbt: as dependências do Airflow e do dbt conflitam
python3.11 -m venv .venv-testes
.venv-testes/bin/pip install -r requirements-dev.txt \
  --constraint https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt
.venv-testes/bin/pytest tests/
```

Os testes que precisam de serviços são pulados quando eles não estão configurados. Com o compose no ar e a ouro construída, dá para rodar também a carga do lake e as páginas do painel, num ambiente com as dependências do painel (como no job da CI):

```bash
python3.11 -m venv .venv-painel
.venv-painel/bin/pip install -r streamlit/requirements.txt boto3 pytest
export DATALAKE_ENDPOINT=http://localhost:9000 DATALAKE_USUARIO=minio DATALAKE_SENHA=minio12345
export POSTGRES_DSN="host=localhost port=5434 dbname=observatorio user=obs password=obs"
export DATABASE_URL=postgresql+psycopg2://obs:obs@localhost:5434/observatorio
.venv-painel/bin/pytest tests/test_carga_bronze.py tests/test_paginas.py
```

## Decisões técnicas

- **Descoberta via API CKAN:** a DAG lista os CSVs do dataset em vez de ter URLs fixas, então anos novos publicados pela CAPES entram sem mudar código.
- **Dynamic Task Mapping:** um download por arquivo, com retentativas independentes. No máximo dois ao mesmo tempo, porque o servidor da CAPES derruba conexões longas e não aceita retomar um download do meio. Arquivos que já estão no lake com o mesmo tamanho não são baixados de novo.
- **Carga em streaming com `COPY`:** os CSVs de teses passam de 450 MB por ano e não caberiam na memória do container com pandas. Cada arquivo vai para o Postgres com `COPY`, passando por um leitor que converte para utf-8 e completa linhas truncadas com nulos (com aviso no log). Uma linha com campos a mais interrompe a carga, porque indica erro de leitura.
- **Substituição em uma transação:** a tabela da bronze é recriada numa única transação; se um arquivo falhar, a versão anterior fica intacta.
- **Uma DAG por fonte:** o fluxo de ingestão é comum (`ingestao_capes.py`), e cada fonte é uma DAG de poucas linhas com seu próprio Dataset.
- **Bronze como texto:** todas as colunas entram como `text`, preservando o dado bruto; tipagem e limpeza ficam para a camada prata (dbt).
- **Colunas de linhagem:** `_arquivo_origem` (o objeto no lake) e `_carregado_em` permitem rastrear cada linha até a fonte.
- **Validação após a carga:** a DAG falha se a contagem no banco divergir do que foi lido.
- **Conceito "A":** cursos novos aprovados ainda sem nota vêm com conceito `A`. Na prata eles ficam com `conceito` nulo e `sem_avaliacao = true`, e não entram no conceito médio.
- **Início dos cursos em texto:** `an_inicio_curso` vem como `2014/2019` (mestrado/doutorado), mas a ordem está invertida em parte dos registros. Por isso fica em texto, em vez de ser separado com uma regra que estaria errada nesses casos.
- **Áreas renomeadas:** algumas áreas de avaliação mudaram de nome entre os anos (ex.: Ciência da Computação para Computação). Os agregados usam o código da área e o nome mais recente, para a série histórica não quebrar.
- **Prata como tabela, não view:** a ingestão recria a bronze a cada carga, e o Postgres não deixa dropar uma tabela com views dependentes.
- **Dataset em vez de horário fixo:** a `transform_dbt` roda logo depois de cada ingestão bem-sucedida, sem depender de acertar horários entre as DAGs.
- **dbt num venv separado na imagem:** evita conflito de dependências com o Airflow.
- **CSVs em cp1252:** os arquivos da CAPES que não estão em utf-8 vêm do Windows. Lidos como latin-1, as aspas curvas e os travessões dos títulos viravam caracteres de controle.
- **`transform_dbt` com qualquer fonte:** ela roda depois de qualquer ingestão. Fontes que ainda não foram carregadas ficam fora do build, com tudo o que depende delas, para a primeira ingestão não falhar por falta de tabela.

### Data lake e CI

- **Zona raw no MinIO:** os CSVs saem do disco do Airflow e passam a ter um lugar próprio, versionável e acessível por qualquer ferramenta que fale S3. A bronze pode ser recarregada a partir do lake a qualquer momento, sem depender do portal da CAPES, que é instável.
- **Download direto para o lake:** cada CSV vai da CAPES para o MinIO em partes, sem passar pelo disco. Se a conexão cair antes do fim, o envio é abortado e nada pela metade fica no lake.
- **Leitura em streaming:** a carga da bronze lê só o começo de cada objeto para descobrir o encoding e as colunas, e depois passa o conteúdo ao `COPY` aos poucos, como antes fazia com o arquivo local.
- **Fork do MinIO:** o MinIO parou de publicar imagens oficiais. O compose usa a do fork mantido pela comunidade (`pgsty/minio`), com a versão fixada. O código não depende de nada específico do MinIO.
- **Carga fora do Airflow:** `carga_bronze.py` e `datalake.py` não importam o Airflow. A CI carrega as amostras com essas mesmas funções, então o caminho lake → bronze → dbt é testado a cada pull request.
- **Amostras versionadas:** a CI não baixa nada da CAPES, então não falha quando o portal cai e roda em poucos minutos. As amostras guardam os bytes originais (cp1252), e o `.gitattributes` impede o git de converter as quebras de linha.
- **dbt e Streamlit em ambientes separados:** as versões de protobuf pedidas por eles conflitam. Na imagem do Airflow o dbt já tinha venv próprio, e na CI é igual.
- **Busca de teses fora da CI:** gerar os embeddings exigiria baixar o modelo a cada execução. Na CI, a página de busca abre e mostra o aviso de busca ainda não pronta.

### Discentes e teses

- **Dados pessoais:** a base de discentes traz nome, documento mascarado e ano de nascimento. Eles ficam só na bronze: a prata guarda o identificador da CAPES (necessário para a chave) e a faixa etária. O catálogo de teses é público e identifica autor e orientador de cada trabalho, então esses nomes chegam até o painel.
- **Vínculo, não pessoa:** cada linha de discentes é um vínculo com um curso no ano. Quem se titula no mestrado e entra no doutorado no mesmo ano conta nos dois, como na CAPES.
- **Tempo de titulação:** vem zero para quem não se titulou e, em poucos titulados por ano, por falha de registro. Nos dois casos fica nulo, para não puxar a média para baixo.
- **Área das teses:** o catálogo traz o nome da área de avaliação, mas não o código. O código vem do programa no mesmo ano-base, para as teses usarem a mesma série de áreas que programas e discentes.
- **Fatos por programa e instituição:** discentes e teses são agregados por programa, instituição e ano-base, com UF, região e área nas colunas. Assim o painel cruza UF e grande área ao mesmo tempo, o que tabelas separadas por UF e por área não permitiriam. A instituição entra no grão por causa dos programas em rede nacional (PROFMAT, PROFLETRAS e outros), que têm discentes em dezenas de instituições de UFs diferentes; agrupados só por programa, eles iam todos para uma UF só. Os testes comparam os totais por ano e UF com a prata para pegar esse tipo de erro.
- **Outros formatos:** nos mestrados profissionais o trabalho de conclusão pode ser um produto, um material didático, um software etc. Eles ficam na base, separados de teses e dissertações.

### Busca semântica

- **Modelo:** `intfloat/multilingual-e5-small`, open source, multilíngue e pequeno (384 dimensões, 470 MB), rodando em CPU com o fastembed (ONNX), sem GPU nem API externa. O fastembed não traz esse modelo na lista dele, então ele é registrado a partir do ONNX que o próprio repositório publica. O e5 pede os prefixos `passage:` nos documentos e `query:` nas consultas. Dá para trocar em `EMBEDDINGS_MODELO`, e a DAG recalcula tudo.
- **Texto em minúsculas e curto:** a CAPES publica tudo em caixa alta, e o modelo entende pior assim; nos testes, as buscas acharam trabalhos mais pertinentes com os dois lados em minúsculas. Entram o título, as palavras-chave e os primeiros 800 caracteres (o tempo cresce com o tamanho do texto, e o começo do resumo já diz do que o trabalho trata).
- **Último ano-base:** a busca cobre os trabalhos do ano-base mais recente (cerca de 92 mil), o que mantém a primeira carga em poucas horas numa CPU comum. Trabalhos que saem do recorte têm o vetor apagado.
- **Incremental pelo hash:** a `dim_teses` traz um md5 do texto. A DAG calcula só os trabalhos que ainda não têm vetor, com texto alterado ou gerados por outro modelo, e grava em lotes para retomar de onde parou.
- **Sem percentual de semelhança:** no e5 a similaridade fica quase toda entre 0,8 e 0,9, então o painel mostra só a ordem dos resultados; o CSV traz o valor.
- **pgvector no mesmo Postgres:** os vetores ficam em `halfvec` (metade do espaço de `vector`, sem perda perceptível na busca) com um índice HNSW por cosseno, no schema `busca`, fora dos schemas que o dbt recria. A consulta usa o `iterative_scan` do pgvector 0.8 para os filtros não reduzirem a quantidade de resultados.
- **Mesmo modelo nos dois lados:** o Airflow baixa o modelo para `data/modelos`, e o painel monta essa pasta só para leitura e calcula o vetor da consulta com o mesmo modelo.

### Painel

- **Só a camada ouro:** a regra de negócio fica no dbt e o painel só apresenta. A única conta feita no painel é reagregar os indicadores (em `indicadores.py`).
- **Médias ponderadas:** ao juntar UFs ou áreas, o conceito médio é ponderado pelos programas avaliados. Isso dá o mesmo resultado que a média sobre todos os programas da prata.
- **Referência só quando comparável:** o ranking e a evolução mostram o Brasil (ou a grande área) como referência para médias e percentuais, mas não para o total de programas, porque a soma do país não se compara com a de um estado.
- **Malha das UFs versionada:** o GeoJSON do IBGE fica no repositório, então o painel não depende da API do IBGE para abrir. Os polígonos foram reorientados para a convenção que o Plotly espera.
- **Busca em memória:** a `dim_programas` tem cerca de 4,8 mil linhas. Ela é lida uma vez, fica em cache por 10 minutos e é filtrada com pandas.
- **Nomes da CAPES:** grandes áreas e áreas de avaliação vêm em caixa alta e são formatadas para leitura. Nomes de programas e instituições ficam como a CAPES publica, porque têm muitas siglas.
- **CSV para o Excel em português:** a exportação usa `;` como separador e BOM UTF-8, para os acentos aparecerem certos.

## Roadmap

- [x] Etapa 1 — Ingestão dos programas de pós-graduação na camada bronze
- [x] Etapa 2 — Modelos dbt (prata e ouro) com testes de qualidade
- [x] Etapa 3 — Painel em Streamlit com indicadores por UF, área e ano
- [x] Etapa 4 — Novas fontes (discentes, teses e dissertações) e busca semântica com embeddings
- [x] Etapa 5 — CI com GitHub Actions e MinIO como data lake

## Atualizando uma instalação anterior à etapa 5

O compose ganhou o MinIO. Acrescente ao seu `.env` as variáveis novas do `.env.example` (`MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD` e `DATALAKE_BUCKET`) e suba de novo:

```bash
docker compose up -d
```

A primeira ingestão de cada fonte baixa os CSVs de novo, agora para o lake. Depois disso, a pasta `data/raw` não é mais usada e pode ser apagada.

## Atualizando uma instalação anterior à etapa 4

O Postgres passou a usar a imagem `pgvector/pgvector:pg16`. É a mesma versão do Postgres, então o volume atual continua servindo. Depois de baixar o código:

```bash
mkdir -p data/modelos
docker compose up -d --build
```

A `embeddings_teses` cria a extensão `vector` e o schema `busca` se eles ainda não existirem. Rode de novo as ingestões para recarregar a bronze com o encoding corrigido: os CSVs já baixados não são baixados de novo.

## Fonte dos dados

[Portal de Dados Abertos da CAPES](https://dadosabertos.capes.gov.br/) — Coleta de Dados da Plataforma Sucupira, licença aberta.

## Licença

O código é distribuído sob a [licença MIT](LICENSE). Os dados são da CAPES e seguem a licença do portal de origem.
