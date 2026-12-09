"""Small presentational building blocks shared by the views."""

import streamlit as st
import streamlit.components.v1 as componentes

from .formato import html
from .iconos import svg


def marca() -> None:
    st.markdown(
        f'<div class="ec-brand"><div class="ec-logo" aria-hidden="true">{svg("chart_bar", 18)}</div>'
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
        f'<span class="ec-i {lado}" tabindex="0" role="img" aria-label="{html(texto)}">i'
        f'<span class="ec-tipbox">{html(texto)}</span></span>'
    )


def kpi(etiqueta: str, valor: str, sub: str = "", clase: str = "", ayuda: str = "",
        lado: str = "") -> None:
    st.markdown(
        f'<div class="ec-kpi {clase}"><div class="l"><span>{html(etiqueta)}</span>'
        f'{info(ayuda, lado) if ayuda else ""}</div>'
        f'<div class="v">{html(valor)}</div><div class="s">{html(sub)}</div></div>',
        unsafe_allow_html=True,
    )


def titulo_panel(titulo: str, detalle: str = "", ayuda: str = "") -> None:
    st.markdown(
        f'<div class="ec-ph"><h2 class="h">{html(titulo)}</h2><span>{html(detalle)}</span></div>',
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


def tabla_texto(encabezados: list[str], filas: list[list[str]], nombre: str, clave: str,
                numericas: tuple[int, ...] = (), cortas: tuple[int, ...] = ()) -> None:
    """Wrapping text table inside a keyboard-scrollable region.

    Unlike ``tabla`` (numeric ledger), long cells wrap so nothing is cut off.
    Cells must be pre-escaped; ``numericas`` lists right-aligned column indexes and
    ``cortas`` the ones that must not wrap (ids, years).
    """
    cabeza = "".join(f'<th scope="col">{html(h)}</th>' for h in encabezados)
    cuerpo = "".join(
        "<tr>"
        + "".join(
            f'<td class="num">{c}</td>' if i in numericas
            else (f'<td class="nw">{c}</td>' if i in cortas else f"<td>{c}</td>")
            for i, c in enumerate(celdas)
        )
        + "</tr>"
        for celdas in filas
    )
    st.markdown(
        f'<div class="ec-tscroll {clave}" tabindex="0" role="region" aria-label="{html(nombre)}">'
        f'<table class="ec-ttext"><thead><tr>{cabeza}</tr></thead><tbody>{cuerpo}</tbody></table></div>',
        unsafe_allow_html=True,
    )


# Runs once per session from app.py. Streamlit serves ``<html lang="en">`` and an
# English uploader; this sets the page language and names the upload button in
# Spanish for screen readers. The observer is limited to the uploader.
_JS_ACCESIBILIDAD = """
<script>
(function () {
  var P = window.parent, D = P.document;
  D.documentElement.lang = "es";
  if (P.__ecObs) { P.__ecObs.disconnect(); }
  function traducir(raiz) {
    raiz.querySelectorAll('[data-testid="stFileUploaderDropzoneInstructions"]').forEach(function (n) {
      n.setAttribute("aria-hidden", "true");
    });
    raiz.querySelectorAll('[data-testid="stFileUploaderDropzone"] button').forEach(function (b) {
      if (/^(upload|browse files)$/i.test((b.textContent || "").trim()) || b.getAttribute("aria-label") === "Upload") {
        b.setAttribute("aria-label", "Elegir archivo");
      }
    });
  }
  var intentos = 0;
  var espera = setInterval(function () {
    var u = D.querySelector('[data-testid="stFileUploader"]');
    if (u || ++intentos > 40) {
      clearInterval(espera);
      if (!u) { return; }
      traducir(u);
      P.__ecObs = new P.MutationObserver(function () { traducir(u); });
      P.__ecObs.observe(u, { childList: true, subtree: true });
    }
  }, 250);
  if (!P.__ecEsc) {
    P.__ecEsc = true;
    D.addEventListener("keydown", function (e) {
      var a = D.activeElement;
      if (e.key === "Escape" && a && a.classList && a.classList.contains("ec-i")) { a.blur(); }
    });
  }
})();
</script>
"""


def accesibilidad() -> None:
    """Page language and uploader labels in Spanish (zero-height, hidden iframe)."""
    componentes.html(_JS_ACCESIBILIDAD, height=0, tab_index=-1)
