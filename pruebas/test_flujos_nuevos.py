"""Flujos de la interfaz nueva: inicio, ejemplo, formulario guiado, volver al inicio, subida."""

from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
import pytest
from streamlit.testing.v1 import AppTest

from modelo import pipeline, plantilla
from pruebas.test_app import _bytes

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")
HOJAS = {
    "LEEME", "proyecto", "parametros_ia", "estudios", "presupuesto_inicial",
    "costo_real_sprint", "constantes", "verificacion", "rangos",
}


def _app():
    return AppTest.from_file(APP_PATH, default_timeout=90)


def _btn(at, key):
    return next(b for b in at.button if b.key == key)


def _keys(at):
    return {b.key for b in at.button}


def _html(at) -> str:
    return "\n".join(str(m.value) for m in at.markdown)


def _al_paso4(at):
    for _ in range(3):
        _btn(at, "fq_sig").click()
        at.run()
    assert at.session_state["form_paso"] == 3
    return at


def _formulario(size_lineas=None):
    at = _app().run()
    _btn(at, "btn_form").click()
    at.run()
    if size_lineas is not None:
        at.number_input(key="fq_lineas").set_value(size_lineas)
        at.run()
    return at


def _demo():
    at = _app().run()
    _btn(at, "btn_demo").click()
    return at.run()


def test_landing_botones_y_plantilla_valida():
    at = _app().run()
    assert not at.exception
    assert {"btn_form", "btn_demo"} <= _keys(at)
    assert {d.key for d in at.download_button} == {"dl_plantilla", "dl_ejemplo"}
    for d in at.download_button:
        assert d.proto.url.endswith(".xlsx")
    # AppTest no expone los bytes servidos; se valida lo que la app sirve (misma funcion cacheada).
    wb = load_workbook(BytesIO(plantilla.generar_plantilla()))
    assert HOJAS <= set(wb.sheetnames)
    assert len(wb.sheetnames) == 9
    wb2 = load_workbook(BytesIO(plantilla.ejemplo()))
    assert HOJAS <= set(wb2.sheetnames)


def test_demo_calcula_ejemplo():
    at = _demo()
    assert not at.exception
    assert at.session_state["resultado"] is not None
    assert at.session_state["fuente"].origen == "ejemplo"
    assert len(at.tabs) == 6
    text = _html(at)
    assert "Conviene usar agentes" in text or "No conviene usar agentes" in text


def test_formulario_completo_calcula_y_exporta_libro():
    at = _formulario()
    assert at.session_state["modo"] == "formulario"
    assert at.session_state["form_paso"] == 0
    at.number_input(key="fq_lineas").set_value(12000)
    at.run()
    _al_paso4(at)
    assert not _btn(at, "btn_form_calcular").disabled
    _btn(at, "btn_form_calcular").click()
    at.run()
    assert not at.exception
    s = at.session_state
    assert s["resultado"] is not None
    assert s["resultado"].entradas.proyecto.size_ksloc == pytest.approx(12)
    nombre, datos = s["libro_completado"]
    assert nombre.endswith(".xlsx") and datos
    assert len(at.tabs) == 6
    assert len(at.download_button) == 5
    assert len(load_workbook(BytesIO(datos)).sheetnames) == 9


def test_formulario_ksloc_alternativo():
    at = _formulario()
    at.segmented_control(key="fq_size_modo").set_value("KSLOC")
    at.run()
    at.number_input(key="fq_ksloc").set_value(8.5)
    at.run()
    _al_paso4(at)
    _btn(at, "btn_form_calcular").click()
    at.run()
    assert not at.exception
    assert at.session_state["resultado"].entradas.proyecto.size_ksloc == pytest.approx(8.5)


def test_formulario_sin_size_bloquea_calcular_y_permite_volver():
    at = _al_paso4(_formulario())
    assert _btn(at, "btn_form_calcular").disabled
    ir = [b for b in at.button if b.key.startswith("fq_ir_") and "Tamaño" in b.key]
    assert ir
    ir[0].click()
    at.run()
    assert at.session_state["form_paso"] == 0
    assert not at.exception


def test_atras_y_salir():
    at = _formulario()
    _btn(at, "fq_sig").click()
    at.run()
    assert at.session_state["form_paso"] == 1
    _btn(at, "fq_atras").click()
    at.run()
    assert at.session_state["form_paso"] == 0
    assert "fq_salir" in _keys(at)
    _btn(at, "fq_salir").click()
    at.run()
    assert at.session_state["modo"] is None
    assert {"btn_form", "btn_demo"} <= _keys(at)


def test_inicio_desde_resultado_limpia_todo():
    at = _demo()
    assert at.session_state["resultado"] is not None
    _btn(at, "btn_inicio").click()
    at.run()
    assert not at.exception
    assert at.session_state["resultado"] is None
    assert at.session_state["fuente"] is None
    assert at.session_state["modo"] is None
    assert {"btn_form", "btn_demo"} <= _keys(at)
    assert len(at.tabs) == 0


def test_inicio_desde_formulario_vuelve_a_landing():
    at = _formulario(12000)
    _btn(at, "btn_inicio").click()
    at.run()
    assert at.session_state["modo"] is None
    assert "form_vals" not in at.session_state
    assert "btn_demo" in _keys(at)


def test_subir_archivo_reemplaza_fuente():
    at = _demo()
    assert at.session_state["fuente"].origen == "ejemplo"
    at.file_uploader[0].upload(filename="mio.xlsx", content=_bytes(caso=True))
    at.run()
    assert not at.exception
    assert at.session_state["fuente"] is None
    assert at.session_state["archivo_nombre"] == "mio.xlsx"
    assert at.session_state["resultado"] is not None


def test_recolectar_valores_por_defecto_son_aceptados(tmp_path):
    at = _formulario(12000)
    _al_paso4(at)
    # el paso de revision ya ejecuto _recolectar con los valores por defecto: calcular debe estar habilitado
    assert not _btn(at, "btn_form_calcular").disabled
    # y los mismos valores construyen un libro valido que el pipeline acepta
    from interfaz import formulario

    def script():
        import streamlit as st
        from interfaz import formulario as f
        f._estado()
        st.session_state.form_vals["proyecto:Size"] = 12.0
        st.session_state["valores_out"] = f._recolectar(st.session_state.form_vals)

    at2 = AppTest.from_function(script, default_timeout=90).run()
    assert not at2.exception
    valores = at2.session_state["valores_out"]
    assert valores["proyecto:nombre"] == "Proyecto sin nombre"
    assert formulario._faltantes(valores) == []
    ruta = plantilla.construir_desde_formulario(valores, tmp_path / "f.xlsx")
    res = pipeline.ejecutar(ruta, x_pct=20.0)
    assert res.entradas.proyecto.size_ksloc == pytest.approx(12)
