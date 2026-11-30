"""Streamlit entry point for the COCOMO II + AI agents cost estimator.

Orchestration only: layout order and controls. Rendering lives in ``interfaz``;
all calculations live in ``modelo`` and are reached through ``interfaz.estado``.
"""

import streamlit as st

from interfaz import estado, vistas
from interfaz.componentes import glosario, marca
from interfaz.tema import aplicar_tema

st.set_page_config(
    page_title="Estimador de agentes IA",
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="collapsed",
)
aplicar_tema()
estado.inicializar()
st.session_state.setdefault("x_pct", 20.0)

# Top bar -------------------------------------------------------------------------
izq, centro, der = st.columns([2.2, 3.4, 0.9], gap="small", vertical_alignment="center")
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
    with st.popover("Ayuda", icon=":material/help:", width="stretch"):
        glosario()

x_pct = float(st.session_state.x_pct)
if archivo is not None:
    with st.spinner("Revisando tu archivo…"):
        estado.procesar(archivo, x_pct)
else:
    estado.limpiar()

s = st.session_state

# Body ----------------------------------------------------------------------------
if archivo is None and s.resultado is None and not s.problemas:
    vistas.inicio()
elif s.diagnostico is not None and s.resultado is None:
    vistas.asistente(
        s.diagnostico,
        s.problemas,
        al_confirmar=lambda valores: estado.confirmar(archivo, valores, x_pct),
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
    t_res, t_esc, t_sens, t_val, t_evid, t_exp = st.tabs(
        [
            ":material/dashboard: Resumen",
            ":material/table_chart: Escenarios",
            ":material/tune: Sensibilidad",
            ":material/fact_check: Datos reales",
            ":material/menu_book: Evidencia",
            ":material/download: Exportar",
        ]
    )
    with t_res:
        vistas.resumen(res)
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
