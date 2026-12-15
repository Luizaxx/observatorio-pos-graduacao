"""As páginas do painel abrem sem erro sobre a camada ouro.

Precisa do banco com a ouro construída (na CI, depois do dbt build com as
amostras) e de DATABASE_URL apontando para ele; senão o teste é pulado.
"""

import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"), reason="banco com a camada ouro não configurado"
)

PAINEL = Path(__file__).resolve().parents[1] / "streamlit"
PAGINAS = sorted((PAINEL / "paginas").glob("*.py"))


@pytest.mark.parametrize("pagina", PAGINAS, ids=lambda p: p.stem)
def test_pagina_abre_sem_erro(pagina, monkeypatch):
    from streamlit.testing.v1 import AppTest

    # as páginas importam db.py, graficos.py etc. da pasta do painel
    monkeypatch.chdir(PAINEL)
    monkeypatch.syspath_prepend(str(PAINEL))
    app = AppTest.from_file(str(pagina), default_timeout=60).run()
    assert not app.exception, [e.value for e in app.exception]
    assert not app.error, [e.value for e in app.error]
