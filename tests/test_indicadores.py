import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "streamlit"))

from indicadores import CONTAGENS_DISCENTES, agregar, agregar_discentes  # noqa: E402


def test_agregar_pondera_conceito_pelos_avaliados():
    df = pd.DataFrame({
        "uf": ["SP", "RR"],
        "total_programas": [100, 2],
        "programas_profissionais": [20, 0],
        "programas_com_doutorado": [60, 0],
        "programas_avaliados": [90, 1],
        "programas_nota_6_7": [30, 0],
        "conceito_medio": [5.0, 3.0],
    })
    brasil = agregar(df.assign(pais="BR"), "pais").loc["BR"]
    assert brasil["conceito_medio"] == pytest.approx((5.0 * 90 + 3.0 * 1) / 91)
    assert brasil["pct_nota_6_7"] == pytest.approx(100 * 30 / 91)
    assert brasil["pct_doutorado"] == pytest.approx(100 * 60 / 102)


def test_agregar_discentes_pondera_tempo_pelos_titulados():
    base = dict.fromkeys(CONTAGENS_DISCENTES, 0)
    df = pd.DataFrame([
        {**base, "uf": "SP", "total_discentes": 100, "discentes_doutorado": 40,
         "estrangeiros": 2, "desligados_ou_abandonos": 5,
         "titulados_mestrado_com_tempo": 30, "meses_medios_titulacao_mestrado": 24.0,
         "titulados_doutorado_com_tempo": 0, "meses_medios_titulacao_doutorado": None},
        {**base, "uf": "AC", "total_discentes": 10, "discentes_doutorado": 0,
         "estrangeiros": 0, "desligados_ou_abandonos": 1,
         "titulados_mestrado_com_tempo": 10, "meses_medios_titulacao_mestrado": 32.0,
         "titulados_doutorado_com_tempo": 0, "meses_medios_titulacao_doutorado": None},
    ])
    brasil = agregar_discentes(df.assign(pais="BR"), "pais").loc["BR"]
    assert brasil["meses_medios_titulacao_mestrado"] == pytest.approx((24 * 30 + 32 * 10) / 40)
    # sem titulados no doutorado, a média fica vazia em vez de dividir por zero
    assert pd.isna(brasil["meses_medios_titulacao_doutorado"])
    assert brasil["pct_doutorado"] == pytest.approx(100 * 40 / 110)
    assert brasil["pct_desligados"] == pytest.approx(100 * 6 / 110)
