"""Altair charts that inherit the active Streamlit theme (light or dark).

Colores (paleta validada para daltonismo, ver skill de visualización):
- Ahorro / pérdida: azul ↔ rojo (polaridad), siempre con etiqueta de texto.
- Categorías: azul, naranja, aqua, amarillo, en ese orden fijo.
"""

import altair as alt
import pandas as pd
import streamlit as st

from .formato import etiqueta, usd, usd_corto

AHORRA = "#257DE0"
PIERDE = "#DC3C3D"
NEUTRO = "#8A8F98"
CATEGORIAS = ["#257DE0", "#F47230", "#00B894", "#F2A600"]
BAJA, SUBE = "#F47230", "#257DE0"
ORDEN = ["Pesimista", "Esperado", "Optimista"]
_FUENTE_NUM = "JetBrains Mono, monospace"


def _tinta() -> str:
    """Text ink for chart labels in the active theme (light or dark)."""
    try:
        oscuro = getattr(st.context.theme, "type", None) == "dark"
    except Exception:  # noqa: BLE001 -- outside a running app
        oscuro = False
    return "#EFEFEF" if oscuro else "#191919"


def _limpio(chart, alto: int | None = None):
    """Shared chart chrome. ``alto=None`` lets the chart stretch to its panel."""
    if alto:
        chart = chart.properties(height=alto)
    return (
        chart.configure_view(strokeWidth=0)
        .configure_axis(grid=False, domainOpacity=0.35, tickOpacity=0.35, labelFontSize=11)
    )


def costos(base, escenarios, alto: int | None = None):
    """Costo del proyecto sin agentes frente a cada escenario con agentes."""
    filas = [
        {
            "Caso": "Sin agentes",
            "Costo": base.C_trad,
            "Tipo": "Sin agentes",
            "Etiqueta": usd_corto(base.C_trad),
        }
    ]
    for e in escenarios:
        c = e.resultado.C_ia
        filas.append(
            {
                "Caso": e.nombre.capitalize(),
                "Costo": c,
                "Tipo": "Más barato" if c <= base.C_trad else "Más caro",
                "Etiqueta": usd_corto(c),
            }
        )
    datos = pd.DataFrame(filas)
    orden = ["Sin agentes", *ORDEN]
    escala = alt.Scale(
        domain=["Sin agentes", "Más barato", "Más caro"], range=[NEUTRO, AHORRA, PIERDE]
    )
    tope = max(f["Costo"] for f in filas) * 1.18 or 1
    base_ch = alt.Chart(datos).encode(
        x=alt.X("Caso:N", sort=orden, title=None, axis=alt.Axis(labelAngle=0, labelFontSize=12)),
    )
    barras = base_ch.mark_bar(size=46, cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        y=alt.Y("Costo:Q", title=None, axis=None, scale=alt.Scale(domain=[0, tope])),
        color=alt.Color("Tipo:N", scale=escala, legend=None),
        tooltip=[alt.Tooltip("Caso:N"), alt.Tooltip("Etiqueta:N", title="Costo")],
    )
    texto = base_ch.mark_text(dy=-9, fontSize=12, fontWeight=600, font=_FUENTE_NUM, color=_tinta()).encode(
        y="Costo:Q", text="Etiqueta:N"
    )
    linea = (
        alt.Chart(pd.DataFrame({"y": [base.C_trad]}))
        .mark_rule(strokeDash=[4, 4], color=NEUTRO, opacity=0.8)
        .encode(y="y:Q")
    )
    return _limpio(barras + linea + texto, alto)


def desglose(escenario, alto: int | None = None):
    """Dónde se va el costo de adoptar agentes (escenario esperado)."""
    k, r = escenario.costos, escenario.resultado
    uso = max(r.C_adop - k.C_fijo, 0.0)
    filas = [
        ("Licencias", k.C_lic),
        ("Capacitación", k.C_cap),
        ("Integración", k.C_int),
        ("Uso del agente", uso),
    ]
    total = sum(v for _, v in filas)
    datos = pd.DataFrame(
        [
            {
                "Concepto": n,
                "Costo": v,
                "Etiqueta": usd_corto(v),
                "Parte": f"{(v / total * 100) if total else 0:.0f} %",
            }
            for n, v in filas
        ]
    )
    nombres = [n for n, _ in filas]
    color = alt.Color(
        "Concepto:N",
        scale=alt.Scale(domain=nombres, range=CATEGORIAS),
        sort=nombres,
        legend=alt.Legend(orient="right", title=None, labelFontSize=12, symbolType="circle"),
    )
    dona = (
        alt.Chart(datos)
        .mark_arc(
            innerRadius=alt.ExprRef("min(width, height) * 0.30"),
            outerRadius=alt.ExprRef("min(width, height) * 0.47"),
            padAngle=0.02,
            cornerRadius=3,
        )
        .encode(
            theta=alt.Theta("Costo:Q", stack=True),
            color=color,
            order=alt.Order("orden:Q"),
            tooltip=[
                alt.Tooltip("Concepto:N"),
                alt.Tooltip("Etiqueta:N", title="Costo"),
                alt.Tooltip("Parte:N", title="Parte"),
            ],
        )
        .transform_calculate(orden=f"indexof({nombres!r}, datum.Concepto)")
    )
    centro = (
        alt.Chart(pd.DataFrame({"t": [usd_corto(total)], "s": ["total"]}))
        .mark_text(fontSize=17, fontWeight=600, font=_FUENTE_NUM, dy=-6, color=_tinta())
        .encode(text="t:N")
    )
    sub = (
        alt.Chart(pd.DataFrame({"t": ["costo total"]}))
        .mark_text(fontSize=11, opacity=0.6, dy=13, color=_tinta())
        .encode(text="t:N")
    )
    capas = dona + centro + sub
    if alto:
        capas = capas.properties(height=alto)
    return capas.configure_view(strokeWidth=0)


def tornado(sensibilidad, x_pct: float, top: int | None = None, alto: int | None = None):
    """Cambio del ahorro neto esperado cuando cada parámetro sube o baja x %."""
    filas_s = list(sensibilidad)[:top] if top else list(sensibilidad)
    orden = [etiqueta(f.parametro) for f in filas_s]
    bajar, subir = f"Baja {x_pct:.0f} %", f"Sube {x_pct:.0f} %"
    filas = []
    for fila in filas_s:
        for direccion, efecto in ((bajar, fila.efecto_bajo), (subir, fila.efecto_alto)):
            filas.append(
                {
                    "Parámetro": etiqueta(fila.parametro),
                    "Si el parámetro…": direccion,
                    "Cambio": efecto,
                    "Etiqueta": usd(efecto, signo=True),
                }
            )
    datos = pd.DataFrame(filas)
    barras = (
        alt.Chart(datos)
        .mark_bar(cornerRadius=2)
        .encode(
            y=alt.Y(
                "Parámetro:N",
                sort=orden,
                title=None,
                axis=alt.Axis(labelLimit=170, labelFontSize=11.5),
                scale=alt.Scale(paddingInner=0.35, paddingOuter=0.15),
            ),
            yOffset=alt.YOffset("Si el parámetro…:N", sort=[bajar, subir]),
            x=alt.X(
                "Cambio:Q",
                title=None,
                axis=alt.Axis(format="$,.0f", tickCount=5, grid=True, gridOpacity=0.15),
            ),
            color=alt.Color(
                "Si el parámetro…:N",
                scale=alt.Scale(domain=[bajar, subir], range=[BAJA, SUBE]),
                legend=alt.Legend(orient="top", title=None, labelFontSize=11.5),
            ),
            tooltip=[
                alt.Tooltip("Parámetro:N"),
                alt.Tooltip("Si el parámetro…:N"),
                alt.Tooltip("Etiqueta:N", title="Cambio en el ahorro"),
            ],
        )
    )
    cero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(opacity=0.5).encode(x="x:Q")
    return _limpio((barras + cero).properties(padding={"left": 4, "right": 18, "top": 4, "bottom": 4}), alto)


def ahorro_escenarios(escenarios, alto: int | None = None):
    """Ahorro neto por escenario alrededor de cero."""
    filas = [
        {
            "Escenario": e.nombre.capitalize(),
            "Ahorro neto": e.resultado.ahorro_neto,
            "Resultado": "Ahorra" if e.resultado.ahorro_neto >= 0 else "Pierde",
            "Etiqueta": usd(e.resultado.ahorro_neto, signo=True),
        }
        for e in escenarios
    ]
    datos = pd.DataFrame(filas)
    valores = [f["Ahorro neto"] for f in filas]
    lo, hi = min(0.0, *valores), max(0.0, *valores)
    pad = max(hi - lo, 1.0) * 0.35
    escala = alt.Scale(domain=["Ahorra", "Pierde"], range=[AHORRA, PIERDE])
    base = alt.Chart(datos).encode(
        y=alt.Y(
            "Escenario:N",
            sort=ORDEN,
            title=None,
            axis=alt.Axis(labelFontSize=12),
            scale=alt.Scale(paddingInner=0.45, paddingOuter=0.25),
        )
    )
    barras = base.mark_bar(cornerRadius=3).encode(
        x=alt.X("Ahorro neto:Q", title=None, axis=None, scale=alt.Scale(domain=[lo - pad, hi + pad])),
        color=alt.Color("Resultado:N", scale=escala, legend=None),
        tooltip=[alt.Tooltip("Escenario:N"), alt.Tooltip("Etiqueta:N", title="Ahorro neto")],
    )
    pos = base.transform_filter(alt.datum["Ahorro neto"] >= 0).mark_text(
        align="left", dx=6, fontSize=12, fontWeight=600, font=_FUENTE_NUM, color=_tinta()
    ).encode(x="Ahorro neto:Q", text="Etiqueta:N")
    neg = base.transform_filter(alt.datum["Ahorro neto"] < 0).mark_text(
        align="right", dx=-6, fontSize=12, fontWeight=600, font=_FUENTE_NUM, color=_tinta()
    ).encode(x="Ahorro neto:Q", text="Etiqueta:N")
    cero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(opacity=0.6).encode(x="x:Q")
    return _limpio(barras + cero + pos + neg, alto)


def real_vs_estimado(presupuesto, estimado, real, alto: int | None = None):
    """Presupuesto del equipo, estimación con agentes y costo real."""
    filas = [
        ("Presupuesto", presupuesto, NEUTRO),
        ("Estimado", estimado, AHORRA),
        ("Real", real, CATEGORIAS[1]),
    ]
    datos = pd.DataFrame(
        [{"Cifra": n, "Costo": v, "Etiqueta": usd_corto(v)} for n, v, _ in filas]
    )
    tope = max(v for _, v, _ in filas) * 1.2 or 1
    base = alt.Chart(datos).encode(
        x=alt.X("Cifra:N", sort=[n for n, _, _ in filas], title=None, axis=alt.Axis(labelAngle=0, labelFontSize=12))
    )
    barras = base.mark_bar(size=52, cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        y=alt.Y("Costo:Q", axis=None, title=None, scale=alt.Scale(domain=[0, tope])),
        color=alt.Color(
            "Cifra:N",
            scale=alt.Scale(domain=[n for n, _, _ in filas], range=[c for _, _, c in filas]),
            legend=None,
        ),
        tooltip=[alt.Tooltip("Cifra:N"), alt.Tooltip("Etiqueta:N", title="Costo")],
    )
    texto = base.mark_text(dy=-9, fontSize=12, fontWeight=600, font=_FUENTE_NUM, color=_tinta()).encode(
        y="Costo:Q", text="Etiqueta:N"
    )
    return _limpio(barras + texto, alto)
