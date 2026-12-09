"""Pruebas de los textos explicativos (modelo/explicaciones.py)."""

import pytest

from modelo.asistente import AGENTES, PROYECTO
from modelo.explicaciones import EXPLICACIONES, explicar

LIMITES = {"que_es": 170, "porque": 260, "consejo": 170, "impacto": 90}


def _validar(res):
    assert set(res) == set(LIMITES)
    for campo, maximo in LIMITES.items():
        assert isinstance(res[campo], str) and res[campo].strip(), campo
        assert len(res[campo]) <= maximo, (campo, len(res[campo]), res[campo])
    assert res["porque"].startswith("Te recomendamos ")


@pytest.mark.parametrize("simbolo", list(PROYECTO))
def test_cada_simbolo_de_proyecto(simbolo):
    recomendado = PROYECTO[simbolo][1]
    _validar(explicar(f"proyecto:{simbolo}", recomendado))
    _validar(explicar(f"proyecto:{simbolo}", None))
    assert f"proyecto:{simbolo}" in EXPLICACIONES


@pytest.mark.parametrize("simbolo", list(AGENTES))
def test_cada_simbolo_de_agentes(simbolo):
    recomendado = AGENTES[simbolo][1]
    _validar(explicar(f"parametros_ia:{simbolo}", recomendado))
    _validar(explicar(f"parametros_ia:{simbolo}", None))
    assert f"parametros_ia:{simbolo}" in EXPLICACIONES


def test_tupla_muestra_los_tres_numeros():
    texto = explicar("parametros_ia:r", (0, 0.21, 0.56))["porque"]
    assert "0 " in texto and "0,21" in texto and "0,56" in texto
    assert "entre" in texto and "esperado" in texto
    texto = explicar("parametros_ia:h_def", (1.0, 2.0, 4.0))["porque"]
    assert "entre 1 y 4, con 2 esperado" in texto


def test_formato_de_numeros():
    assert "US$ 1 027,03" in explicar("proyecto:c_pm", 1027.03)["porque"]
    assert "0,59 (59 %)" in explicar("proyecto:f", 0.59)["porque"]
    assert "1027.03" not in explicar("proyecto:c_pm", 1027.03)["porque"]


def test_sin_recomendado_explica_que_es_opcional_o_propio():
    assert "vacío" in explicar("proyecto:T", None)["porque"]
    assert "tú" in explicar("proyecto:Size", None)["porque"]


@pytest.mark.parametrize(
    "clave,rec",
    [
        ("estudios:M9", "Por revisar"),
        ("estudios:A8", "E09"),
        ("estudios:L10", None),
        ("estudios:L10", 0.25),
        ("caso:omitir", True),
        ("estructura:hojas", ("estudios", "rangos")),
        ("proyecto:moneda", "USD"),
    ],
)
def test_claves_de_estudios_caso_y_estructura(clave, rec):
    _validar(explicar(clave, rec))


@pytest.mark.parametrize("clave", ["", "xyz", "proyecto:no_existe", "a:b:c", None, 5])
@pytest.mark.parametrize("rec", [None, 1.5, (1, 2, 3), "texto", object(), ()])
def test_claves_desconocidas_no_lanzan(clave, rec):
    _validar(explicar(clave, rec))
