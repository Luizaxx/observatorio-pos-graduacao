-- Executado só na primeira subida do container (volume vazio).
-- "observatorio" já é criado pelo POSTGRES_DB; aqui criamos o banco de metadados do Airflow
-- e os schemas da arquitetura medalhão. O schema busca guarda os embeddings da busca
-- semântica, fora dos schemas do dbt. A DAG embeddings_teses também cria a extensão
-- e o schema, para bancos criados antes deles.

CREATE DATABASE airflow;

\connect observatorio
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS prata;
CREATE SCHEMA IF NOT EXISTS ouro;
CREATE SCHEMA IF NOT EXISTS busca;
CREATE EXTENSION IF NOT EXISTS vector;
