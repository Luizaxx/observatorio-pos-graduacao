"""Gera as amostras dos CSVs da CAPES usadas na CI (tests/amostras/).

As amostras imitam a ingestão real: mesmos nomes de arquivo, mesmo encoding e
mesmas colunas dos CSVs publicados, mas com poucos programas. Os discentes e os
trabalhos são só desses programas, então as ligações com dim_programas valem.

Só precisa rodar de novo quando a CAPES mudar o formato dos arquivos:

    python scripts/gerar_amostras.py

Os arquivos de discentes e teses passam de 180 MB e 400 MB; eles são lidos em
streaming e nada além das amostras é gravado no disco.
"""

from __future__ import annotations

import csv
import http.client
import io
import json
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "dags"))

from capes_utils import (  # noqa: E402
    abrir_csv,
    encoding_da_amostra,
    filtrar_csvs,
    normalizar_coluna,
)

CKAN_API = "https://dadosabertos.capes.gov.br/api/3/action"
CONJUNTOS = {
    "programas": "2021-a-2024-programas-da-pos-graduacao-stricto-sensu-no-brasil",
    "discentes": "2021-a-2024-discentes-da-pos-graduacao-stricto-sensu-do-brasil",
    "teses": "2021-a-2024-catalogo-de-teses-e-dissertacoes-brasil",
}
DESTINO = RAIZ / "tests" / "amostras"
N_PROGRAMAS = 30
DISCENTES_POR_SITUACAO = 4  # por programa e situação
TRABALHOS_POR_GRAU = 2  # por programa e grau

# Nas amostras de discentes, dados pessoais são trocados por valores fictícios.
# A prata não usa essas colunas, mas elas existem nos CSVs da CAPES.
PESSOAIS = ("nm_discente", "nr_documento", "tp_documento", "an_nascimento", "nm_orientador")


def recursos(conjunto: str) -> list[dict]:
    url = f"{CKAN_API}/package_show?" + urllib.parse.urlencode({"id": CONJUNTOS[conjunto]})
    with urllib.request.urlopen(url, timeout=120) as resp:
        csvs = filtrar_csvs(json.load(resp)["result"]["resources"])
    # o ano-base está no nome do arquivo; ordena do mais antigo para o mais recente
    return sorted(csvs, key=lambda r: normalizar_coluna(r["nome"]))


def processar_csv(url: str, funcao, tentativas: int = 6):
    """Lê um CSV remoto em streaming e chama funcao(cabecalho, encoding, linhas).
    O servidor da CAPES derruba conexões longas: aí o arquivo é relido do começo."""
    for tentativa in range(1, tentativas + 1):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp:
                bruto = io.BufferedReader(resp, buffer_size=1 << 22)
                encoding = encoding_da_amostra(bruto.peek(1 << 22))
                with abrir_csv(bruto, encoding) as texto:
                    leitor = csv.reader(texto, delimiter=";")
                    return funcao(next(leitor), encoding, leitor)
        except (OSError, http.client.HTTPException) as erro:
            if tentativa == tentativas:
                raise
            print(f"  conexão caiu ({erro!r}); lendo de novo", file=sys.stderr)
            time.sleep(10 * tentativa)


def gravar(conjunto: str, nome: str, cabecalho, encoding: str, linhas) -> Path:
    pasta = DESTINO / conjunto
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f"{normalizar_coluna(nome)}.csv"
    # errors="replace": os poucos bytes que o cp1252 não define viram "?"
    with open(caminho, "w", encoding=encoding, errors="replace", newline="") as f:
        escritor = csv.writer(f, delimiter=";", lineterminator="\r\n")
        escritor.writerow(cabecalho)
        escritor.writerows(linhas)
    print(f"  {caminho.relative_to(RAIZ)}: {len(linhas)} linhas ({encoding})")
    return caminho


def amostra_programas() -> set[str]:
    """Os programas dos dois anos-base mais recentes, restritos a N_PROGRAMAS que
    existem nos dois anos, espalhados pela lista ordenada por código."""
    arquivos = recursos("programas")[-2:]
    lidos = []
    for recurso in arquivos:
        cabecalho, encoding, linhas = processar_csv(
            recurso["url"], lambda cab, enc, leitor: (cab, enc, list(leitor))
        )
        col = [normalizar_coluna(c) for c in cabecalho].index("cd_programa_ies")
        lidos.append((recurso, cabecalho, encoding, linhas, col))

    em_todos = set.intersection(*({ln[col] for ln in linhas} for _, _, _, linhas, col in lidos))
    ordenados = sorted(em_todos)
    passo = len(ordenados) / N_PROGRAMAS
    escolhidos = {ordenados[int(i * passo)] for i in range(N_PROGRAMAS)}

    for recurso, cabecalho, encoding, linhas, col in lidos:
        gravar("programas", recurso["nome"], cabecalho, encoding,
               [ln for ln in linhas if ln[col] in escolhidos])
    return escolhidos


def amostra_por_programa(conjunto: str, programas: set[str], col_programa: str,
                         col_grupo: str, por_grupo: int) -> None:
    recurso = recursos(conjunto)[-1]

    def selecionar(cabecalho, encoding, leitor):
        colunas = [normalizar_coluna(c) for c in cabecalho]
        i_prog, i_grupo = colunas.index(col_programa), colunas.index(col_grupo)
        pessoais = [i for i, c in enumerate(colunas) if c.startswith(PESSOAIS)]
        contagem: Counter = Counter()
        escolhidas = []
        for linha in leitor:
            if len(linha) <= max(i_prog, i_grupo) or linha[i_prog] not in programas:
                continue
            grupo = (linha[i_prog], linha[i_grupo])
            if contagem[grupo] >= por_grupo:
                continue
            contagem[grupo] += 1
            for i in pessoais:
                if i < len(linha) and linha[i]:
                    linha[i] = f"{colunas[i].upper()} {len(escolhidas) + 1}"
            escolhidas.append(linha)
        return cabecalho, encoding, escolhidas

    gravar(conjunto, recurso["nome"], *processar_csv(recurso["url"], selecionar))


def main() -> None:
    print("programas")
    programas = amostra_programas()
    print("discentes")
    amostra_por_programa("discentes", programas, "cd_programa_ies",
                         "nm_situacao_discente", DISCENTES_POR_SITUACAO)
    print("teses")
    amostra_por_programa("teses", programas, "cd_programa",
                         "nm_grau_academico", TRABALHOS_POR_GRAU)


if __name__ == "__main__":
    main()
