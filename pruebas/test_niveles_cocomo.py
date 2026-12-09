"""COCOMO rating levels used by the web form (step 3)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from modelo import niveles_cocomo as nc
from modelo.constantes import NOMBRES_EM, constantes_predeterminadas


def test_nominal_levels_match_model_constants():
    c = constantes_predeterminadas()
    for sim, valor in c.sf_nominal.items():
        assert nc.FACTORES[sim][3]["Nominal"] == pytest.approx(valor)
    for sim in NOMBRES_EM:
        assert nc.FACTORES[sim][3]["Nominal"] == pytest.approx(c.em_nominal)
    assert nc.FACTORES["SCED"][3]["Nominal"] == 1.0 and nc.SCED_PCT["Nominal"] == 100.0


def test_every_factor_has_group_text_and_levels_in_order():
    assert set(nc.FACTORES) == {*constantes_predeterminadas().sf_nominal, *NOMBRES_EM, "SCED"}
    for grupo, nombre, que_mide, tabla in nc.FACTORES.values():
        assert grupo in nc.GRUPOS and nombre and que_mide
        assert "Nominal" in tabla
        assert list(tabla) == [n for n in nc.NIVELES if n in tabla]


def test_nivel_de_roundtrip_and_effect():
    for sim, (_, _, _, tabla) in nc.FACTORES.items():
        for nivel, valor in tabla.items():
            assert tabla[nc.nivel_de(sim, valor)] == pytest.approx(valor)
    nominal = {s: t[3]["Nominal"] for s, t in nc.FACTORES.items()}
    assert nc.efecto_relativo(nominal, 12) == pytest.approx(1.0)
    mejor = dict(nominal, PCAP=nc.FACTORES["PCAP"][3]["Muy alto"])
    assert nc.efecto_relativo(mejor, 12) == pytest.approx(0.76)
    peor = dict(nominal, PREC=nc.FACTORES["PREC"][3]["Muy bajo"])
    assert nc.efecto_relativo(peor, 12) > 1.0


def _form_hasta_paso(paso: int) -> AppTest:
    at = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=90).run()
    at.button(key="btn_form").click().run()
    at.number_input(key="fq_lineas").set_value(12000.0).run()
    for _ in range(paso):
        at.button(key="fq_sig").click().run()
    return at


def test_form_levels_reach_the_calculation():
    at = _form_hasta_paso(2)
    assert not at.exception
    at.select_slider(key="fq_nivel_PCAP").set_value("Muy alto").run()
    assert not at.exception
    assert at.session_state["form_niveles"]["PCAP"] == "Muy alto"
    assert "menos esfuerzo" in " ".join(str(m.value) for m in at.markdown)
    at.segmented_control(key="fq_grupo").set_value("Proyecto · 6").run()
    at.select_slider(key="fq_nivel_SCED").set_value("Bajo").run()
    assert at.session_state["form_niveles"]["SCED"] == "Bajo"
    at.button(key="fq_sig").click().run()
    at.button(key="btn_form_calcular").click().run()
    assert not at.exception
    p = at.session_state["resultado"].entradas.proyecto
    assert p.em["PCAP"] == pytest.approx(0.76)
    assert p.sced_em == pytest.approx(1.14) and p.sced_pct == pytest.approx(85.0)


def test_reset_button_returns_all_to_nominal():
    at = _form_hasta_paso(2)
    assert at.button(key="fq_reset_niveles").disabled
    at.select_slider(key="fq_nivel_ACAP").set_value("Alto").run()
    assert not at.button(key="fq_reset_niveles").disabled
    at.button(key="fq_reset_niveles").click().run()
    assert not at.exception
    assert set(at.session_state["form_niveles"].values()) == {"Nominal"}
