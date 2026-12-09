"""Streamlit entry point for the COCOMO II + AI agents cost estimator.

Orchestration only: layout order and controls. Rendering lives in ``interfaz``;
all calculations live in ``modelo`` and are reached through ``interfaz.estado``.
"""

import streamlit as st

from interfaz import estado, formulario, vistas
from interfaz.componentes import accesibilidad, glosario, marca
from interfaz.tema import aplicar_tema

st.set_page_config(
    page_title="Estimador de agentes IA",
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="collapsed",
)
aplicar_tema()
accesibilidad()
estado.inicializar()
st.session_state.setdefault("x_pct", 20.0)
st.session_state.setdefault("fuente", None)
st.session_state.setdefault("modo", None)


@st.cache_data(show_spinner=False)
def _plantillas():
    """Downloadable template and filled example (built once per server)."""
    try:
        from modelo import plantilla

        return plantilla.generar_plantilla(), plantilla.ejemplo()
    except Exception:  # noqa: BLE001 -- the home page must load even without them
        return None, None


def _calcular_formulario(valores: dict) -> None:
    """Build a workbook from the form and send it through the normal path."""
    import tempfile
    from pathlib import Path

    from modelo import plantilla

    nombre = (valores.get("proyecto:nombre") or "formulario").strip()
    seguro = "".join(c if c.isalnum() else "_" for c in nombre)[:40] or "formulario"
    with tempfile.TemporaryDirectory() as tmp:
        ruta = plantilla.construir_desde_formulario(valores, Path(tmp) / f"{seguro}.xlsx")
        estado.usar_fuente(ruta.name, ruta.read_bytes(), "formulario")

# Top bar -------------------------------------------------------------------------
izq, centro, der = st.columns([2.1, 3.1, 1.45], gap="small", vertical_alignment="center")
with izq:
    marca()
with centro:
    archivo = st.file_uploader(
        "Libro de entradas (.xlsx)",
        type=["xlsx"],
        help="Plantilla de 9 hojas. Si faltan datos, te ayudamos a completarlos.",
        label_visibility="collapsed",
    )
with der:
    a, b = st.columns([1, 1], gap="small")
    with a.popover("Ayuda", icon=":material/help:", width="stretch"):
        glosario()
    if b.button("Inicio", icon=":material/home:", width="stretch", key="btn_inicio"):
        estado.volver_al_inicio()
        formulario.reiniciar()
        st.rerun()

x_pct = float(st.session_state.x_pct)
s = st.session_state
if archivo is not None and s.fuente is not None:
    s.fuente, s.modo = None, None  # a real upload always wins
fuente = archivo if archivo is not None else s.fuente
if fuente is not None:
    with st.spinner("Revisando tu archivo…"):
        estado.procesar(fuente, x_pct)
    if getattr(fuente, "origen", None) == "formulario" and s.resultado is not None and not s.libro_completado:
        s.libro_completado = (fuente.name, fuente.getvalue())
elif s.modo != "formulario":
    estado.limpiar()

# A confirmed assistant calculation runs here, before drawing the body, so the
# result appears in this same pass (no blank page between screens).
if fuente is not None:
    estado.ejecutar_pendiente(fuente, x_pct)

# Body ----------------------------------------------------------------------------
if fuente is None and s.modo == "formulario":
    formulario.render(_calcular_formulario)
elif fuente is None and s.resultado is None and not s.problemas:
    plantilla_bytes, ejemplo_bytes = _plantillas()
    accion = vistas.inicio(plantilla_bytes, ejemplo_bytes)
    if accion == "formulario":
        s.modo = "formulario"
        st.rerun()
    elif accion == "ejemplo" and ejemplo_bytes:
        estado.usar_fuente("ejemplo_entradas.xlsx", ejemplo_bytes, "ejemplo")
        st.rerun()
elif s.diagnostico is not None and s.resultado is None:
    vistas.asistente(
        s.diagnostico,
        s.problemas,
        al_confirmar=estado.pedir_calculo,
    )
elif s.problemas:
    vistas.problemas(s.problemas)
elif s.error_inesperado:
    st.error(s.error_inesperado)
    if s.error_detalle:
        with st.expander("Detalle técnico (envíalo si el problema continúa)"):
            st.code(s.error_detalle)
elif s.resultado is not None:
    res = s.resultado
    vistas.contexto(res, s.asistidos)
    t_res, t_por, t_esc, t_sens, t_val, t_evid, t_exp = st.tabs(
        [
            ":material/dashboard: Resumen",
            ":material/lightbulb: ¿Por qué?",
            ":material/table_chart: Escenarios",
            ":material/tune: Sensibilidad",
            ":material/fact_check: Datos reales",
            ":material/menu_book: Evidencia",
            ":material/download: Exportar",
        ]
    )
    with t_res:
        vistas.resumen(res)
    with t_por:
        vistas.porque(res, s.asistidos)
    with t_esc:
        vistas.escenarios(res)
    with t_sens:
        vistas.sensibilidad(res)
    with t_val:
        vistas.validacion(res)
    with t_evid:
        vistas.evidencia(res)
    with t_exp:
        vistas.exportar(s.reportes, s.libro_completado)
