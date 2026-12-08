FROM apache/airflow:2.10.5-python3.11

# dbt fica num venv separado para não brigar com as dependências do Airflow
COPY dbt/requirements.txt /tmp/dbt-requirements.txt
RUN python -m venv /home/airflow/dbt-venv \
    && /home/airflow/dbt-venv/bin/pip install --no-cache-dir -r /tmp/dbt-requirements.txt

# fastembed (embeddings da busca semântica) também tem venv próprio, usado pela
# DAG embeddings_teses com @task.external_python
COPY embeddings/requirements.txt /tmp/embeddings-requirements.txt
RUN python -m venv /home/airflow/embeddings-venv \
    && /home/airflow/embeddings-venv/bin/pip install --no-cache-dir -r /tmp/embeddings-requirements.txt
