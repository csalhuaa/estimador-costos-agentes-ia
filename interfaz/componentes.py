"""Small presentational building blocks shared by the views."""

import streamlit as st

from .formato import html
from .iconos import svg


def marca() -> None:
    st.markdown(
        f'<div class="ec-brand"><div class="ec-logo">{svg("chart_bar", 18)}</div>'
        "<div><h1>Estimador de agentes IA</h1>"
        "<small>¿Conviene usar agentes de IA en tu proyecto?</small></div></div>",
        unsafe_allow_html=True,
    )


def glosario() -> None:
    st.markdown(
        """
**Sin agentes** · costo del proyecto según COCOMO II.

**Con agentes** · costo sin agentes menos el ahorro neto.

**Ahorro neto** · horas ahorradas menos licencias, API, capacitación,
integración, revisión, retrabajo y defectos.

**RBC** · beneficio ÷ costo. Mayor que 1: cada dólar en agentes devuelve más de uno.

**r / r\\*** · reducción de esfuerzo esperada / mínima para no perder dinero.

**Escenarios** · pesimista, esperado y optimista usan mínimo, mediana y máximo.

**Sensibilidad** · cuánto cambia el ahorro si un dato sube o baja un x %.
"""
    )


def chips(pares: list[tuple[str, str]]) -> None:
    celdas = "".join(
        f'<span class="ec-chip">{html(k)} <b>{html(v)}</b></span>' for k, v in pares
    )
    st.markdown(f'<div class="ec-chips">{celdas}</div>', unsafe_allow_html=True)


def info(texto: str, lado: str = "") -> str:
    """Small ⓘ icon that shows ``texto`` on hover or keyboard focus (pure CSS)."""
    return (
        f'<span class="ec-i {lado}" tabindex="0" aria-label="{html(texto)}">i'
        f'<span class="ec-tipbox">{html(texto)}</span></span>'
    )


def kpi(etiqueta: str, valor: str, sub: str = "", clase: str = "", ayuda: str = "",
        lado: str = "") -> None:
    st.markdown(
        f'<div class="ec-kpi {clase}"><div class="l">{html(etiqueta)}</div>'
        f'<div class="v">{html(valor)}</div><div class="s">{html(sub)}</div></div>',
        unsafe_allow_html=True,
        help=ayuda or None,
    )


def titulo_panel(titulo: str, detalle: str = "", ayuda: str = "") -> None:
    st.markdown(
        f'<div class="ec-ph"><b class="h">{html(titulo)}</b><span>{html(detalle)}</span></div>',
        unsafe_allow_html=True,
        help=ayuda or None,
    )


def pie(cuerpo_html: str) -> None:
    """Short reading line under a chart. ``cuerpo_html`` must be pre-escaped."""
    st.markdown(f'<div class="ec-foot">{cuerpo_html}</div>', unsafe_allow_html=True)


def tabla(encabezados: list[str], filas: list[tuple[list[str], str]]) -> None:
    """Ledger table. Each row is (cells, css_class); cells must be pre-escaped."""
    cabeza = "".join(f"<th>{html(h)}</th>" for h in encabezados)
    cuerpo = "".join(
        f'<tr class="{clase}">' + "".join(f"<td>{c}</td>" for c in celdas) + "</tr>"
        for celdas, clase in filas
    )
    st.markdown(
        f'<div class="ec-table"><table><thead><tr>{cabeza}</tr></thead>'
        f"<tbody>{cuerpo}</tbody></table></div>",
        unsafe_allow_html=True,
    )
