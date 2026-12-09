"""Interface tests for the one-screen dashboard and the missing-data assistant."""

from dataclasses import replace
from io import BytesIO
import logging
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest

from interfaz.formato import num
from pruebas.fixtures_excel import guardar_sintetico, libro_sintetico, resultados_sinteticos

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")
APP_TIMEOUT = 30
ESTADO = (
    "resultado",
    "reportes",
    "problemas",
    "error_inesperado",
    "file_hash",
    "last_x_pct",
    "diagnostico",
    "confirmados",
    "asistidos",
    "libro_completado",
)


def app_test():
    return AppTest.from_file(APP_PATH, default_timeout=APP_TIMEOUT)


def _bytes(*, caso=True, mutate=lambda w: None) -> bytes:
    bio = BytesIO()
    wb = libro_sintetico(caso=caso)
    mutate(wb)
    wb.save(bio)
    wb.close()
    return bio.getvalue()


def _celda_proyecto(wb, simbolo):
    ws = wb["proyecto"]
    for fila in range(5, ws.max_row + 1):
        if ws.cell(fila, 2).value == simbolo:
            return ws.cell(fila, 3)
    raise KeyError(simbolo)


def _sin_c_pm(wb):
    _celda_proyecto(wb, "c_pm").value = None


def _sin_size(wb):
    _celda_proyecto(wb, "Size").value = None
    wb["presupuesto_inicial"]["B6"] = None


def _subir(data, nombre="input.xlsx"):
    at = app_test().run()
    at.file_uploader[0].upload(filename=nombre, content=data)
    return at.run()


def _html(at) -> str:
    return "\n".join(str(m.value) for m in at.markdown)


def _boton(at, key):
    return next(b for b in at.button if b.key == key)


# ---------------------------------------------------------------------------------
# Landing and automatic processing
# ---------------------------------------------------------------------------------


def _landing_ok(at):
    """Home shows the three ways to start and the template downloads only."""
    keys = {b.key for b in at.button}
    assert {"btn_form", "btn_demo"} <= keys
    assert "btn_confirmar" not in keys
    assert {d.key for d in at.download_button} <= {"dl_plantilla", "dl_ejemplo"}
    return True


def test_landing_has_uploader_and_instructions_but_no_calculate_button():
    at = app_test().run()
    assert not at.exception
    assert len(at.file_uploader) == 1
    assert _landing_ok(at)
    assert "Tengo mi Excel" in _html(at)  # the landing no longer repeats it in a banner
    assert len(at.tabs) == 0


def test_upload_processes_automatically_and_renders_six_tabs_and_downloads():
    at = _subir(_bytes(caso=True), "proyecto_con_caso.xlsx")
    assert not at.exception
    assert at.session_state["resultado"] is not None
    assert at.session_state["diagnostico"] is None
    assert [t.label for t in at.tabs] == [
        ":material/dashboard: Resumen",
        ":material/lightbulb: ¿Por qué?",
        ":material/table_chart: Escenarios",
        ":material/tune: Sensibilidad",
        ":material/fact_check: Datos reales",
        ":material/menu_book: Evidencia",
        ":material/download: Exportar",
    ]
    assert len(at.metric) == 0  # KPI tiles are HTML, not st.metric
    text = _html(at)
    assert "ec-kpi" in text
    assert len(at.download_button) == 4
    assert at.session_state["asistidos"] is None
    assert at.session_state["libro_completado"] is None
    assert not at.error


def test_complete_workbook_without_case_still_calculates():
    at = _subir(_bytes(caso=False), "sin_caso.xlsx")
    assert not at.exception
    assert at.session_state["resultado"] is not None
    assert at.session_state["resultado"].contraste is None
    assert len(at.tabs) == 7
    assert len(at.download_button) == 4


# ---------------------------------------------------------------------------------
# Verdict and robustness labels
# ---------------------------------------------------------------------------------


@pytest.mark.parametrize("verdict", ["conviene", "no conviene"])
@pytest.mark.parametrize("robust", [False, True])
def test_verdict_and_robustness_labels(tmp_path, verdict, robust):
    result = resultados_sinteticos(guardar_sintetico(tmp_path / "input.xlsx"))
    result = replace(
        result,
        decision=replace(result.decision, veredicto=verdict, robusta=robust),
        contraste=replace(result.contraste, decision_estable=robust),
    )
    at = _subir(_bytes())
    at.session_state["resultado"] = result
    at.run()
    assert not at.exception
    assert len(at.tabs) == 7
    text = _html(at)
    if verdict == "conviene":
        assert "Conviene usar agentes" in text
        assert "No conviene usar agentes" not in text
        assert 'class="ec-verdict pos"' in text
    else:
        assert "No conviene usar agentes" in text
        assert 'class="ec-verdict neg"' in text
    if robust:
        assert "Seguro:" in text
        assert "Incierto:" not in text
    else:
        assert "Incierto:" in text
        assert "Seguro:" not in text


def test_rbc_four_decimals_in_kpi_and_scenario_table():
    at = _subir(_bytes())
    assert not at.exception
    result = at.session_state["resultado"]
    text = _html(at)
    # KPI shows 2 decimals; the exact value (4 decimals) lives in its tooltip and the table
    expected = num(result.decision.escenarios[1].resultado.rbc, 2)
    assert f'<div class="v">{expected}</div>' in text
    for scenario in result.decision.escenarios:
        assert num(scenario.resultado.rbc, 4) in text
    assert "<td>Beneficio / costo</td>" in text


# ---------------------------------------------------------------------------------
# Lifecycle: cache, slider, removal
# ---------------------------------------------------------------------------------


def _trace_pipeline(monkeypatch):
    from modelo import pipeline

    original = pipeline.ejecutar
    calls = []

    def traced(path, x_pct):
        calls.append((Path(path).read_bytes(), x_pct))
        return original(path, x_pct=x_pct)

    monkeypatch.setattr(pipeline, "ejecutar", traced)
    return calls


def test_upload_cache_slider_replace_remove_and_reupload(monkeypatch):
    calls = _trace_pipeline(monkeypatch)
    data = _bytes()
    at = _subir(data)
    assert not at.exception
    assert len(calls) == 1 and calls[0][1] == 20.0

    at.run()  # rerun with the same file: cached
    assert len(calls) == 1

    assert [s.key for s in at.slider] == ["x_pct"]
    at.slider(key="x_pct").set_value(25.0).run()
    assert not at.exception
    assert len(calls) == 2 and calls[-1][1] == 25.0
    assert at.session_state["resultado"].decision.x_pct == 25

    changed = _bytes(caso=False)
    at.file_uploader[0].upload(filename="changed.xlsx", content=changed).run()
    assert not at.exception
    assert len(calls) == 3 and calls[-1][0] == changed

    at.file_uploader[0].clear().run()
    assert not at.exception
    for key in ESTADO:
        assert at.session_state[key] is None
    assert _landing_ok(at)
    assert len(at.tabs) == 0
    assert "Tengo mi Excel" in _html(at)  # the landing no longer repeats it in a banner

    at.file_uploader[0].upload(filename="changed.xlsx", content=changed).run()
    assert not at.exception
    assert len(calls) == 4
    assert len(at.download_button) == 4


def test_internal_force_reprocesses_and_cache_skips(monkeypatch):
    calls = _trace_pipeline(monkeypatch)
    at = AppTest.from_function(_force_probe, default_timeout=APP_TIMEOUT)
    at.session_state["data"] = _bytes()
    at.run()
    assert not at.exception
    assert [c[1] for c in calls] == [20, 20]


def _force_probe():
    from types import SimpleNamespace

    import streamlit as st
    from interfaz import estado

    estado.inicializar()
    uploaded = SimpleNamespace(name="input.xlsx", getvalue=lambda: st.session_state.data)
    estado.procesar(uploaded, 20)
    estado.procesar(uploaded, 20)  # cached
    estado.procesar(uploaded, 20, forzar=True)


# ---------------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------------


def test_non_fixable_error_shows_problems_view_without_tabs():
    def mutate(w):
        ws = w["estudios"]
        ws["A7"] = ws["A6"].value
        ws["B6"], ws["B7"] = "Autor A", "Autor B"
        ws["M6"], ws["M7"] = "Si", "Si"

    at = _subir(_bytes(mutate=mutate), "invalido.xlsx")
    assert not at.exception
    assert len(at.error) == 1
    assert "problema(s)" in at.error[0].value
    assert len(at.tabs) == 0
    assert len(at.download_button) == 0
    assert at.session_state["resultado"] is None
    assert at.session_state["problemas"]
    assert "E05" in {p.codigo for p in at.session_state["problemas"]}
    assert "btn_confirmar" not in [b.key for b in at.button]


def test_unexpected_error_is_sanitized_logged_and_clears_state(monkeypatch, caplog):
    def crash(*args, **kwargs):
        raise RuntimeError("Simulated crash")

    monkeypatch.setattr("modelo.pipeline.ejecutar", crash)
    with caplog.at_level(logging.ERROR):
        at = _subir(_bytes(), "valid.xlsx")
    assert not at.exception
    assert len(at.error) == 1
    assert "error inesperado" in at.error[0].value.lower()
    assert "Simulated crash" not in at.error[0].value
    assert "Traceback" not in at.error[0].value
    assert any(
        r.exc_info and "Simulated crash" in str(r.exc_info[1]) for r in caplog.records
    )
    for key in ESTADO:
        if key != "error_inesperado":
            assert at.session_state[key] is None
    assert len(at.tabs) == 0
    at.file_uploader[0].clear().run()
    assert not at.exception and not at.error
    assert at.session_state["error_inesperado"] is None


def test_temporary_input_write_error_is_logged_sanitized_and_clears_identity(
    monkeypatch, caplog
):
    original = Path.write_bytes

    def fail(path, data):
        if path.name == "input.xlsx":
            raise OSError("Synthetic temporary write failure")
        return original(path, data)

    monkeypatch.setattr(Path, "write_bytes", fail)
    with caplog.at_level(logging.ERROR):
        at = _subir(_bytes())
    assert not at.exception
    assert "error inesperado" in at.error[0].value
    assert "Synthetic temporary write failure" not in at.error[0].value
    assert any(
        r.exc_info and "Synthetic temporary write failure" in str(r.exc_info[1])
        for r in caplog.records
    )
    for key in ("resultado", "reportes", "file_hash", "last_x_pct"):
        assert at.session_state[key] is None


@pytest.mark.parametrize(
    "decision",
    [
        SimpleNamespace(veredicto="conviene"),
        SimpleNamespace(veredicto="retirado", robusta=False),
    ],
)
def test_legacy_cache_invalidates_outputs_errors_and_input_identity(decision):
    at = app_test()
    for key, value in {
        "resultado": SimpleNamespace(decision=decision),
        "reportes": {"resultados.json": b"stale"},
        "problemas": ("stale",),
        "error_inesperado": "stale",
        "file_hash": "stale",
        "last_x_pct": 20,
    }.items():
        at.session_state[key] = value
    at.run()
    assert not at.exception
    for key in ESTADO:
        assert at.session_state[key] is None
    assert _landing_ok(at)
    assert not at.error
    assert "Tengo mi Excel" in _html(at)  # the landing no longer repeats it in a banner


# ---------------------------------------------------------------------------------
# Missing-data assistant
# ---------------------------------------------------------------------------------


def test_assistant_shown_for_missing_value_and_button_enabled_with_recommendation():
    at = _subir(_bytes(mutate=_sin_c_pm), "falta_cpm.xlsx")
    assert not at.exception
    assert at.session_state["resultado"] is None
    diagnostico = at.session_state["diagnostico"]
    assert diagnostico is not None
    sug = {s.clave: s for s in diagnostico.sugerencias}
    assert list(sug) == ["proyecto:c_pm"]
    assert sug["proyecto:c_pm"].recomendado == pytest.approx(1027.03)
    assert not sug["proyecto:c_pm"].requiere_usuario
    assert len(at.tabs) == 0
    assert len(at.download_button) == 0
    assert "Completamos" in _html(at)
    boton = _boton(at, "btn_confirmar")
    assert boton.label == "Calcular"
    assert not boton.disabled


def test_assistant_confirmation_calculates_with_recommended_value(monkeypatch):
    calls = _trace_pipeline(monkeypatch)
    at = _subir(_bytes(mutate=_sin_c_pm), "falta_cpm.xlsx")
    # The app first tries the workbook as is (rejected by validation); nothing
    # is calculated successfully until the user confirms.
    antes = len(calls)
    assert at.session_state["resultado"] is None
    _boton(at, "btn_confirmar").click().run()
    assert not at.exception
    assert len(calls) == antes + 1
    assert calls[-1][0] != _bytes(mutate=_sin_c_pm)  # the completed copy
    assert at.session_state["resultado"] is not None
    assert at.session_state["resultado"].entradas.proyecto.c_pm == pytest.approx(1027.03)
    asistidos = at.session_state["asistidos"]
    assert asistidos and ("Costo por persona-mes (USD)", 1027.03) in asistidos
    nombre, contenido = at.session_state["libro_completado"]
    assert nombre == "falta_cpm_completado.xlsx" and contenido[:2] == b"PK"
    assert len(at.tabs) == 7
    assert len(at.download_button) == 5
    assert "btn_confirmar" not in [b.key for b in at.button]
    assert at.session_state["diagnostico"] is None

    # Changing the sensitivity keeps the confirmed values and the completed workbook.
    at.slider(key="x_pct").set_value(30.0).run()
    assert not at.exception
    assert len(calls) == antes + 2 and calls[-1][1] == 30.0
    assert at.session_state["asistidos"] == asistidos
    assert len(at.download_button) == 5
    assert at.session_state["resultado"].entradas.proyecto.c_pm == pytest.approx(1027.03)


def test_assistant_asks_for_size_explains_what_is_missing_then_calculates():
    at = _subir(_bytes(mutate=_sin_size), "sin_size.xlsx")
    assert not at.exception
    assert at.session_state["resultado"] is None
    sug = {s.clave: s for s in at.session_state["diagnostico"].sugerencias}
    assert sug["proyecto:Size"].requiere_usuario
    assert sug["proyecto:Size"].recomendado is None
    assert "para calcular" in _html(at)
    # The button is never a dead end: pressing it says exactly what is missing.
    boton = _boton(at, "btn_confirmar")
    assert not boton.disabled
    boton.click().run()
    assert not at.exception
    assert at.session_state["resultado"] is None
    assert "Antes de calcular, completa" in _html(at)
    assert "Tamaño del software" in _html(at)
    # Typing the value and pressing again calculates.
    vacio = next(n for n in at.number_input if n.value is None)
    vacio.set_value(12.5).run()
    _boton(at, "btn_confirmar").click().run()
    assert not at.exception
    assert at.session_state["resultado"].entradas.proyecto.size_ksloc == 12.5
    assert len(at.tabs) == 7


def test_assistant_currency_requires_explicit_confirmation():
    def mutate(w):
        _celda_proyecto(w, "moneda").value = "EUR"

    at = _subir(_bytes(mutate=mutate), "eur.xlsx")
    assert not at.exception
    assert at.session_state["diagnostico"] is not None
    _boton(at, "btn_confirmar").click().run()
    assert at.session_state["resultado"] is None
    assert "Antes de calcular, completa" in _html(at)
    at.checkbox[0].check().run()
    _boton(at, "btn_confirmar").click().run()
    assert not at.exception
    assert at.session_state["resultado"].entradas.proyecto.moneda == "USD"


def test_assistant_uses_budget_size_as_recommendation_for_size():
    def mutate(w):
        _celda_proyecto(w, "Size").value = None

    at = _subir(_bytes(mutate=mutate))
    sug = {s.clave: s for s in at.session_state["diagnostico"].sugerencias}
    assert sug["proyecto:Size"].recomendado == 32
    assert not sug["proyecto:Size"].requiere_usuario
    assert not _boton(at, "btn_confirmar").disabled
    _boton(at, "btn_confirmar").click().run()
    assert not at.exception
    assert at.session_state["resultado"].entradas.proyecto.size_ksloc == 32
    assert len(at.download_button) == 5


def test_assistant_slider_change_while_waiting_does_not_calculate(monkeypatch):
    calls = _trace_pipeline(monkeypatch)
    at = _subir(_bytes(mutate=_sin_size))
    assert at.session_state["diagnostico"] is not None
    antes = len(calls)
    # The slider lives in the results tab, so move it through session state.
    at.session_state["x_pct"] = 35.0
    at.run()
    assert not at.exception
    assert len(calls) == antes
    assert at.session_state["resultado"] is None
    assert at.session_state["last_x_pct"] == 35.0
    assert at.session_state["resultado"] is None


def test_removing_file_during_assistant_clears_state():
    at = _subir(_bytes(mutate=_sin_c_pm))
    assert at.session_state["diagnostico"] is not None
    at.file_uploader[0].clear().run()
    assert not at.exception
    for key in ESTADO:
        assert at.session_state[key] is None
    assert "Tengo mi Excel" in _html(at)  # the landing no longer repeats it in a banner
    assert _landing_ok(at)
