"""Page sections. One screen per view: short labels, charts first, details on hover."""

import pandas as pd
import streamlit as st

from . import graficos
from .componentes import kpi, pie, tabla, titulo_panel
from .formato import etiqueta, html, num, pct, usd, usd_corto
from .iconos import svg

# Heights are not fixed in px: keyed containers take their share of the window
# through CSS (interfaz/tema.py, --ec-h-*), and charts stretch to fill them.
_ESTIRAR = {"width": "stretch", "height": "stretch"}

_PROBLEMA = {
    "E01": "Falta este dato",
    "E02": "Debe ser un número",
    "E03": "Valor fuera del rango permitido",
    "E04": "Debe cumplir mínimo ≤ esperado ≤ máximo",
    "E05": "Revisa origen, estudios o justificación",
    "E06": "La moneda debe ser USD (convierte los montos)",
    "E07": "Falta una hoja o fila de la plantilla",
    "E08": "Llena presupuesto y sprints, o deja ambos vacíos",
    "E09": "Marca al menos un rubro o sprint en alcance",
    "E10": "Las horas por actividad superan el total",
    "E11": "Escribe Si o No",
    "E12": "El archivo no se puede abrir como Excel .xlsx",
    "E13": "Fecha no válida",
}


def _esperado(res):
    return next(e for e in res.decision.escenarios if e.nombre == "esperado")


# ---------------------------------------------------------------------------------
# Landing, errors
# ---------------------------------------------------------------------------------


def inicio() -> None:
    st.markdown(
        """
<div class="ec-land">
<h2>Sube tu libro Excel y obtén la respuesta en segundos</h2>
<p>Comparamos el costo de tu proyecto con y sin agentes de IA. Si a tu archivo le
faltan datos, te recomendamos valores para que puedas calcular igual.</p>
</div>
<div class="ec-cards">
<div class="ec-card"><div class="n">1</div><b>Sube el Excel</b><span>Plantilla de 9 hojas (.xlsx)</span></div>
<div class="ec-card"><div class="n">2</div><b>Completa lo que falte</b><span>Te sugerimos valores; tú confirmas</span></div>
<div class="ec-card"><div class="n">3</div><b>Mira la decisión</b><span>¿Conviene? ¿Cuánto ahorras?</span></div>
<div class="ec-card"><div class="n">4</div><b>Descarga el reporte</b><span>Excel, texto, JSON o imagen</span></div>
</div>
""",
        unsafe_allow_html=True,
    )
    st.info(
        "Sube un archivo Excel (.xlsx) en la barra superior para empezar.",
        icon=":material/upload_file:",
    )


def _lista_problemas(lista, alto: int | None = None) -> None:
    filas = "".join(
        f'<div class="ec-fix">{svg("x_circle", 14)} '
        f"<b>{html(_PROBLEMA.get(p.codigo, p.mensaje))}</b> · "
        f'<code>{html(p.hoja)}{"!" + html(p.celda) if p.celda else ""}</code> '
        f'<span style="opacity:.6">{html(p.mensaje)}</span></div>'
        for p in lista
    )
    with st.container(height=alto, border=False) if alto else st.container():
        st.markdown(filas, unsafe_allow_html=True)


def problemas(lista) -> None:
    st.error(
        f"Tu archivo tiene {len(lista)} problema(s) que no podemos completar "
        "automáticamente. Corrígelos en el Excel y vuelve a subirlo."
    )
    _lista_problemas(lista, alto=420)


# ---------------------------------------------------------------------------------
# Assistant: missing data
# ---------------------------------------------------------------------------------


_GRUPOS = ("Proyecto", "Factores COCOMO", "Agentes de IA", "Estudios")
_EJEMPLO = {
    "proyecto:Size": "Solo tú lo sabes. Ej.: 0.38 = 380 líneas de código",
}


def _fmt(valor) -> str:
    if valor is None:
        return "vacío"
    if isinstance(valor, float):
        return format(valor, ".6g")
    return str(valor)


def _vacio_txt(valor) -> bool:
    return valor is None or str(valor).strip() == ""


def _es_moneda_distinta(s) -> bool:
    return s.clave == "proyecto:moneda" and not _vacio_txt(s.actual)


def _pide(s) -> bool:
    return s.requiere_usuario or _es_moneda_distinta(s)


def _chip(texto: str, clase: str) -> str:
    return f'<span class="ec-badge {clase}">{html(texto)}</span>'


def _celda_nombre(s) -> str:
    fuente = _EJEMPLO.get(s.clave, s.fuente) if s.requiere_usuario else s.fuente
    return (
        f'<div class="ec-rn"><b>{html(s.etiqueta)}</b>'
        f'<span class="ec-why">{html(s.motivo)}</span>'
        f'<span class="ec-src" title="{html(fuente)}">{html(fuente)}</span></div>'
    )


def _fila(s, clave_base: str, intento: bool, trio: bool):
    """One table row. Returns (value, error message or None)."""
    error = None
    with st.container(key=f"ecr_{clave_base}"):
        if trio:
            c_nom, c1, c2, c3, c_est = st.columns([2.5, 0.85, 0.85, 0.85, 1.05], vertical_alignment="center")
        else:
            c_nom, c_val, c_est = st.columns([2.5, 2.55, 1.05], vertical_alignment="center")
        c_nom.markdown(_celda_nombre(s), unsafe_allow_html=True)

        if trio:
            valores = [
                col.number_input(
                    nombre, value=float(v), min_value=0.0, format="%g", step=0.01,
                    key=f"{clave_base}_{suf}", label_visibility="collapsed",
                )
                for col, nombre, v, suf in zip(
                    (c1, c2, c3), ("Mínimo", "Esperado", "Máximo"), s.recomendado, ("mi", "es", "ma")
                )
            ]
            if not valores[0] <= valores[1] <= valores[2]:
                error = "Mín ≤ Esperado ≤ Máx"
            valor = tuple(float(x) for x in valores)
        elif _es_moneda_distinta(s):
            ok = c_val.checkbox("Mis montos ya están en USD", key=f"{clave_base}_ok")
            valor = "USD"
            if not ok:
                error = "Marca la casilla o convierte tus montos"
        elif s.tipo == "texto" and s.clave.startswith("estudios:M"):
            valor = c_val.selectbox(
                "Valor", ["Por revisar", "Si", "No"], key=f"{clave_base}_sel",
                label_visibility="collapsed",
            )
        elif s.tipo == "texto":
            valor = c_val.text_input(
                "Valor", value="" if s.recomendado is None else _fmt(s.recomendado),
                key=f"{clave_base}_txt", label_visibility="collapsed",
            ).strip()
            if not valor:
                error = "Escribe un valor"
        else:
            opcional = bool(s.extra.get("opcional"))
            valor = c_val.number_input(
                "Valor",
                value=None if s.recomendado is None else float(s.recomendado),
                min_value=0.0, format="%g",
                step=1.0 if s.clave.endswith("n_u") else 0.01,
                placeholder="Opcional: déjalo vacío" if opcional else "Escribe el valor aquí",
                key=f"{clave_base}_num", label_visibility="collapsed",
            )
            if valor is None and not opcional:
                error = "Falta este dato"
            elif valor is not None and valor <= 0 and not s.clave.startswith("estudios:"):
                error = "Debe ser mayor que 0"

        if error and (intento or _pide(s)):
            chip = _chip(error if intento else ("Escríbelo" if s.requiere_usuario else "Confírmalo"),
                         "bad" if intento else "need")
        elif _pide(s):
            chip = _chip("Listo", "ok")
        else:
            chip = _chip("Recomendado", "ok")
        c_est.markdown(chip, unsafe_allow_html=True)
    return valor, error


def _cabecera(columnas, titulos) -> None:
    cols = st.columns(columnas)
    for col, titulo in zip(cols, titulos):
        col.markdown(f'<div class="ec-th">{html(titulo)}</div>', unsafe_allow_html=True)


def asistente(diagnostico, errores_confirmacion=None, al_confirmar=None):
    """Guided review: one row per problem, recommended value already filled in.

    When the user presses Calcular and nothing is missing, ``al_confirmar(valores)``
    runs right here (with visible progress next to the button) and the page reruns.
    Without ``al_confirmar`` the confirmed values are returned instead.
    """
    sug = diagnostico.sugerencias
    orden = lambda s: (not _pide(s), _GRUPOS.index(s.grupo) if s.grupo in _GRUPOS else 9)
    simples = sorted((s for s in sug if s.tipo in ("numero", "texto")), key=orden)
    trios = sorted((s for s in sug if s.tipo == "trio"), key=orden)
    acciones = [s for s in sug if s.tipo == "accion"]
    pend = diagnostico.pendientes
    pedir = [s for s in simples if _pide(s)]
    huella = (st.session_state.get("file_hash") or "x")[:10]
    marca_intento = f"asis_intento_{huella}"
    intento = bool(st.session_state.get(marca_intento))
    total = len(simples) + len(trios)

    if pend:
        titulo = f"Corrige {len(pend)} error(es) en tu Excel para poder calcular"
        bajada = "Lo demás ya tiene un valor recomendado. Mira el panel de la derecha."
    elif pedir:
        titulo = f"Falta{'n' if len(pedir) > 1 else ''} {len(pedir)} dato(s) que solo tú conoces"
        bajada = "Complétalo(s) en las filas naranjas. El resto ya tiene un valor recomendado."
    else:
        titulo = f"Completamos {total} dato(s) de tu Excel"
        bajada = "Revisa los valores recomendados (puedes cambiarlos) y pulsa Calcular."
    paso1 = "bad" if pend else ("need" if pedir else "ok")
    st.markdown(
        f'<div class="ec-wiz"><div class="ec-wiz-t"><h2>{html(titulo)}</h2><p>{html(bajada)}</p></div>'
        f'<div class="ec-steps2"><span class="s {paso1} on">1 Revisa</span><i></i>'
        f'<span class="s">2 Calcula</span><i></i><span class="s">3 Resultado</span></div></div>',
        unsafe_allow_html=True,
    )

    lista, lado = st.columns([3.1, 1], gap="medium")
    valores: dict = {}
    errores: list[str] = []
    with lista, st.container(key="eca_lista", border=True):
        indice = 0
        if simples:
            st.markdown('<div class="ec-sec2">Datos del proyecto</div>', unsafe_allow_html=True)
            _cabecera([2.5, 2.55, 1.05], ["Dato · qué pasaba · de dónde sale", "Valor que usaremos", "Estado"])
            for s in simples:
                valor, error = _fila(s, f"as_{huella}_{indice}", intento, trio=False)
                indice += 1
                if error:
                    errores.append(f"{s.etiqueta}: {error}")
                elif valor is not None or s.extra.get("opcional"):
                    valores[s.clave] = valor
        if trios:
            st.markdown('<div class="ec-sec2">Parámetros de los agentes de IA</div>', unsafe_allow_html=True)
            _cabecera([2.5, 0.85, 0.85, 0.85, 1.05], ["Parámetro · qué pasaba · de dónde sale", "Mínimo", "Esperado", "Máximo", "Estado"])
            for s in trios:
                valor, error = _fila(s, f"as_{huella}_{indice}", intento, trio=True)
                indice += 1
                if error:
                    errores.append(f"{s.etiqueta}: {error}")
                else:
                    valores[s.clave] = valor

    with lado, st.container(border=True, key="eca_lado"):
        listos = total - len(pedir)
        st.markdown(
            '<div class="ec-sum">'
            f'<div><span class="ec-dot ok"></span><b>{listos}</b> recomendado(s)</div>'
            + (f'<div><span class="ec-dot need"></span><b>{len(pedir)}</b> para completar</div>' if pedir else "")
            + (f'<div><span class="ec-dot bad"></span><b>{len(pend)}</b> error(es) en el Excel</div>' if pend else "")
            + "</div>",
            unsafe_allow_html=True,
        )
        for s in acciones:
            if s.clave == "caso:omitir":
                valores[s.clave] = st.toggle(
                    "Calcular sin datos reales", value=True, key=f"as_{huella}_omitir",
                    help=f"Tus hojas de presupuesto y sprints tienen {s.motivo}. "
                    "Si lo activas, se calcula solo la estimación.",
                )
            else:
                valores[s.clave] = True
        if pend:
            st.markdown('<div class="ec-err"><b>Corrige en tu Excel y vuelve a subirlo:</b></div>', unsafe_allow_html=True)
            _lista_problemas(pend, alto=min(70 * len(pend) + 10, 240))
        if errores_confirmacion:
            st.markdown('<div class="ec-err"><b>El cálculo rechazó estos valores:</b></div>', unsafe_allow_html=True)
            _lista_problemas(errores_confirmacion, alto=120)

        pulsado = st.button(
            "Calcular", type="primary", icon=":material/play_arrow:", width="stretch",
            disabled=bool(pend), key="btn_confirmar",
        )
        if pulsado and errores:
            st.session_state[marca_intento] = True
            intento = True
        if errores and intento:
            st.markdown(
                '<div class="ec-err"><b>Antes de calcular, completa:</b><br>'
                + "<br>".join(f"· {html(e)}" for e in errores[:6]) + "</div>",
                unsafe_allow_html=True,
            )
        elif not pend:
            st.caption("Tu Excel original no se modifica.")

        if pulsado and not errores and not pend:
            st.session_state.pop(marca_intento, None)
            if al_confirmar is None:
                return valores
            with st.spinner("Calculando… unos segundos"):
                al_confirmar(valores)
            st.rerun()
    if pulsado and errores:
        st.rerun()
    return None


# ---------------------------------------------------------------------------------
# Header context
# ---------------------------------------------------------------------------------


def contexto(res, asistidos=None) -> None:
    p, b = res.entradas.proyecto, res.base
    pares = [
        ("Proyecto", p.nombre or "Sin nombre"),
        ("Tamaño", f"{num(p.size_ksloc, 2)} KSLOC"),
        ("Persona-mes", usd(p.c_pm)),
        ("Usuarios IA", str(p.n_u)),
        ("Duración", f"{num(b.T, 2)} meses"),
    ]
    celdas = "".join(
        f'<span class="ec-chip">{html(k)} <b>{html(v)}</b></span>' for k, v in pares
    )
    with st.container(key="ec_ctx"):
        izq, der = st.columns([5, 1.25], vertical_alignment="center")
    izq.markdown(f'<div class="ec-chips">{celdas}</div>', unsafe_allow_html=True)
    if asistidos:
        with der.popover(
            f"{len(asistidos)} datos recomendados",
            icon=":material/auto_awesome:",
            width="stretch",
        ):
            st.caption("Valores que confirmaste en el asistente:")
            st.dataframe(
                [
                    {
                        "Dato": nombre,
                        "Valor": " / ".join(num(x, 4) for x in v)
                        if isinstance(v, tuple)
                        else ("vacío" if v is None else (num(v, 4) if isinstance(v, float) else str(v))),
                    }
                    for nombre, v in asistidos
                ],
                hide_index=True,
                width="stretch",
                height=min(36 * len(asistidos) + 40, 320),
            )


# ---------------------------------------------------------------------------------
# 1. Summary dashboard
# ---------------------------------------------------------------------------------


def _tiempo(meses: float) -> str:
    """Months, or days when it is less than a month (30 days per month)."""
    if meses < 1:
        dias = meses * 30
        return "< 1 día" if dias < 1 else f"{num(dias, 1)} días"
    return f"{num(meses, 1)} meses"


def _coinciden(d) -> int:
    signo = lambda e: (0.0 if abs(e.resultado.ahorro_neto) < 0.005 else e.resultado.ahorro_neto) > 0
    esperado = signo(next(e for e in d.escenarios if e.nombre == "esperado"))
    return sum(signo(e) == esperado for e in d.escenarios)


def resumen(res) -> None:
    d, b = res.decision, res.base
    esp = _esperado(res).resultado
    positivo = d.veredicto == "conviene"
    parte = esp.ahorro_neto / b.C_trad if b.C_trad else 0
    n = _coinciden(d)

    cols = st.columns([2.35, 1, 1, 1, 1, 1], gap="small")
    with cols[0]:
        tag = (
            f'<span class="ec-tag">{svg("check_circle", 12)} Robusta · {n} de 3 escenarios coinciden</span>'
            if d.robusta
            else f'<span class="ec-tag ec-warn">{svg("exclamation_triangle", 12)} Sensible a los parámetros · {n} de 3 coinciden</span>'
        )
        sub = (
            f"Ahorras {usd(esp.ahorro_neto)} ({pct(parte, 0)}) en el escenario esperado"
            if positivo
            else f"En el escenario esperado el ahorro neto es {usd(esp.ahorro_neto, signo=True)}"
        )
        st.markdown(
            f'<div class="ec-verdict {"pos" if positivo else "neg"}">'
            f'<div class="ic">{svg("check_circle" if positivo else "x_circle", 34)}</div><div>'
            f'<div class="t">{"Conviene usar agentes" if positivo else "No conviene usar agentes"}</div>'
            f'<div class="s">{html(sub)}</div>{tag}</div></div>',
            unsafe_allow_html=True,
        )
    with cols[1]:
        kpi("Sin agentes", usd_corto(b.C_trad), f"{num(b.PM, 1)} persona-mes", ayuda="COCOMO II (F7)")
    with cols[2]:
        kpi("Con agentes", usd_corto(esp.C_ia), "escenario esperado", ayuda="F31")
    with cols[3]:
        kpi(
            "Ahorro neto",
            ("+" if esp.ahorro_neto > 0 else "") + usd_corto(esp.ahorro_neto),
            f"{pct(parte, 1)} del costo",
            "pos" if esp.ahorro_neto > 0 else "neg",
            ayuda="Ahorro bruto − costo de adopción (F21)",
        )
    with cols[4]:
        rbc = esp.rbc
        kpi(
            "Beneficio / costo",
            "—" if rbc is None else num(rbc, 4),
            "sin costo de adopción" if rbc is None else f"US$ {num(rbc, 2)} por cada US$ 1",
            "" if rbc is None else ("pos" if rbc > 1 else "neg"),
            ayuda="RBC (F22): mayor que 1 conviene",
        )
    with cols[5]:
        m = esp.recuperacion_meses
        kpi(
            "Recuperas en",
            "No recupera" if m is None else _tiempo(m),
            f"plazo {_tiempo(b.T)}",
            "neg" if m is None or not esp.recupera_dentro_de_T else "pos",
            ayuda="Meses para amortizar la inversión",
        )

    c1, c2, c3 = st.columns([1.05, 1, 1.15], gap="small")
    with c1, st.container(border=True, key="ecp_costo"):
        titulo_panel("Costo del proyecto", "USD")
        st.altair_chart(graficos.costos(b, d.escenarios), **_ESTIRAR)
        ahorran = sum(e.resultado.C_ia <= b.C_trad for e in d.escenarios)
        pie(f"Con agentes cuesta menos en <b>{ahorran} de 3</b> escenarios.")
    with c2, st.container(border=True, key="ecp_gasto"):
        e = _esperado(res)
        titulo_panel("¿En qué se gasta?", "adopción · esperado")
        if e.resultado.C_adop > 0:
            st.altair_chart(graficos.desglose(e), **_ESTIRAR)
        else:
            st.info("Sin costos de adopción en este escenario.", icon=":material/info:")
        pie(
            f"Fijo <b>{usd(e.costos.C_fijo)}</b> · uso <b>{usd(e.costos.u, 2)}</b> por hora delegada"
        )
    with c3, st.container(border=True, key="ecp_mueve"):
        titulo_panel("¿Qué mueve el ahorro?", f"si cambia ±{d.x_pct:.0f} %")
        st.altair_chart(graficos.tornado(d.sensibilidad, d.x_pct, top=5), **_ESTIRAR)
        if d.sensibilidad:
            pie(f"Mide con más cuidado: <b>{html(etiqueta(d.sensibilidad[0].parametro))}</b>")

    _umbral(res)


def _umbral(res) -> None:
    esp = _esperado(res)
    r, r_min = esp.valores.r, esp.resultado.r_estrella
    tope = max(r, r_min, 0.01) * 1.25
    ancho = min(r / tope * 100, 100)
    marca = min(max(r_min / tope * 100, 0), 100)
    ok = r >= r_min
    color = "var(--ec-pos)" if ok else "var(--ec-neg)"
    with st.container(border=True, key="ec_umbral"):
        a, b = st.columns([1.3, 3], vertical_alignment="center", gap="medium")
        a.markdown(
            '<div class="ec-ph"><b class="h">Umbral de rentabilidad</b></div>'
            f'<div class="ec-foot" style="margin-top:.1rem">La IA debe reducir al menos '
            f"<b>{pct(r_min)}</b> del esfuerzo; la evidencia indica <b>{pct(r)}</b> "
            f'<span class="{"ec-pos" if ok else "ec-neg"}">'
            f'{"✓ supera" if ok else "✗ no alcanza"}</span></div>',
            unsafe_allow_html=True,
        )
        b.markdown(
            f'<div class="ec-bullet"><div class="fill" style="width:{ancho:.1f}%;background:{color}"></div>'
            f'<div class="mark" style="left:{marca:.1f}%"><i>mínimo r* {pct(r_min, 0)}</i></div></div>'
            f'<div class="ec-bullet-leg"><span>0 %</span><span>esperado r = {pct(r, 0)}</span>'
            f"<span>{pct(tope, 0)}</span></div>",
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------------
# 2. Scenarios
# ---------------------------------------------------------------------------------


def escenarios(res) -> None:
    e = res.decision.escenarios

    def rbc(x):
        return num(x.resultado.rbc, 4) if x.resultado.rbc is not None else "—"

    def recup(x):
        m = x.resultado.recuperacion_meses
        return "No recupera" if m is None else _tiempo(m)

    def fila(nombre, valores, clase=""):
        return ([html(nombre), *valores], clase)

    izq, der = st.columns([1.55, 1], gap="medium")
    with izq, st.container(border=True, key="ecf_esc_tabla"):
        titulo_panel("Tres escenarios", "mínimo · mediana · máximo de cada parámetro")
        tabla(
            ["", "Pesimista", "Esperado", "Optimista"],
            [
                fila("Reducción de esfuerzo (r)", [pct(x.valores.r) for x in e]),
                fila("Reducción mínima (r*)", [pct(x.resultado.r_estrella) for x in e]),
                fila("Costo fijo de adopción", [usd(x.costos.C_fijo) for x in e]),
                fila("Costo por hora delegada", [usd(x.costos.u, 2) for x in e]),
                fila("Costo total de adopción", [usd(x.resultado.C_adop) for x in e]),
                fila("Ahorro bruto", [usd(x.resultado.ahorro_bruto) for x in e]),
                fila(
                    "Ahorro neto",
                    [
                        f'<span class="{"ec-pos" if x.resultado.ahorro_neto >= 0 else "ec-neg"}">'
                        f"{usd(x.resultado.ahorro_neto, signo=True)}</span>"
                        for x in e
                    ],
                    "ec-total",
                ),
                fila("Costo con agentes", [usd(x.resultado.C_ia) for x in e]),
                fila("Beneficio / costo", [rbc(x) for x in e]),
                fila("Recuperación", [recup(x) for x in e]),
            ],
        )
    with der, st.container(border=True, key="ecf_esc_graf"):
        titulo_panel("¿Supera el umbral?", "r frente a r*")
        filas = "".join(
            f'<div class="ec-fix">{html(x.nombre.capitalize())}: r = <b>{pct(x.valores.r)}</b> · '
            f"r* = <b>{pct(x.resultado.r_estrella)}</b> "
            + (
                f'<span class="ec-pos">{svg("check_circle", 13)} supera</span>'
                if x.valores.r >= x.resultado.r_estrella
                else f'<span class="ec-neg">{svg("x_circle", 13)} no alcanza</span>'
            )
            + "</div>"
            for x in e
        )
        st.markdown(f'<div class="ec-list">{filas}</div>', unsafe_allow_html=True)
        titulo_panel("Ahorro neto por escenario", "USD")
        st.altair_chart(graficos.ahorro_escenarios(e), **_ESTIRAR)
        pie("A la derecha de la línea se ahorra; a la izquierda se pierde.")


# ---------------------------------------------------------------------------------
# 3. Sensitivity
# ---------------------------------------------------------------------------------


def sensibilidad(res) -> float:
    """Render the tornado and the ± control. Returns the selected x %."""
    d = res.decision
    with st.container(border=True, key="ecf_sens"):
        titulo_col, control_col = st.columns([3, 1.1], vertical_alignment="center")
        with titulo_col:
            titulo_panel(
                f"Cambio en el ahorro neto si un dato sube o baja {d.x_pct:.0f} %",
                "cada dato se mueve solo, el resto queda igual · USD",
            )
        with control_col:
            x_pct = st.slider(
                "Variación para sensibilidad (± %)",
                min_value=5.0,
                max_value=50.0,
                step=1.0,
                key="x_pct",
                format="±%d %%",
                label_visibility="collapsed",
            )
        st.altair_chart(graficos.tornado(d.sensibilidad, d.x_pct), **_ESTIRAR)
        top = "".join(
            f'<span class="ec-chip"><b>{i}. {html(etiqueta(f.parametro))}</b> '
            f'<span class="ec-num">{usd(min(f.efecto_bajo, f.efecto_alto), signo=True)} '
            f"a {usd(max(f.efecto_bajo, f.efecto_alto), signo=True)}</span></span>"
            for i, f in enumerate(d.sensibilidad[:3], 1)
        )
        st.markdown(
            f'<div class="ec-chips"><span class="ec-foot" style="margin:0">'
            f"Los que más pesan, mídelos con datos propios:</span>{top}</div>",
            unsafe_allow_html=True,
        )
    return x_pct


# ---------------------------------------------------------------------------------
# 4. Validation against actual data
# ---------------------------------------------------------------------------------


def validacion(res) -> None:
    if res.contraste is None or res.costo_real is None:
        st.info(
            "Tu archivo no trae datos reales (presupuesto y sprints), así que solo "
            "mostramos la estimación.",
            icon=":material/analytics:",
        )
        return
    cr, ct = res.costo_real, res.contraste
    esp = _esperado(res).resultado

    def marca(ok, si, no):
        ico = svg("check_circle", 14) if ok else svg("x_circle", 14)
        return f'<span class="{"ec-pos" if ok else "ec-neg"}">{ico} {si if ok else no}</span>'

    izq, der = st.columns([1, 1.25], gap="medium")
    with izq, st.container(border=True, key="ecf_val_graf"):
        titulo_panel("Presupuesto, estimado y real", "USD")
        st.altair_chart(
            graficos.real_vs_estimado(cr.C_presup, esp.C_ia, cr.C_real), **_ESTIRAR
        )
        pie(f"{cr.n_sprints} sprint(s) registrados · {num(cr.horas_totales, 1)} h reales")
    with der, st.container(border=True, key="ecf_val_tabla"):
        titulo_panel("¿Qué tan cerca estuvo la estimación?")
        tabla(
            ["Criterio", "Valor", ""],
            [
                (["Error frente al real (meta ≤ 25 %)", pct(ct.err_estimacion_ia),
                  marca(ct.cumple_exactitud, "Cumple", "No cumple")], ""),
                (["COCOMO frente al presupuesto", pct(ct.err_cocomo_vs_presup), "—"], ""),
                (["Presupuesto frente al real", pct(ct.desviacion_presup), "—"], ""),
                (["Decisión estable", "—",
                  "robusta" if ct.decision_estable else "sensible a los parámetros"], ""),
                (["COCOMO II verificado con el manual", "—",
                  marca(ct.verificacion_cocomo_ok, "Correcta", "Fallida")], ""),
            ],
        )


# ---------------------------------------------------------------------------------
# 5. Evidence
# ---------------------------------------------------------------------------------

_AVISO = {
    "A01": "f fuera de 0,55–0,61",
    "A02": "r no coincide con los estudios",
    "A03": "Pocos estudios para r",
    "A04": "Supuesto declarado",
    "A05": "Horas por actividad incompletas",
    "A06": "Constante por defecto",
    "A07": "El presupuesto ya incluía agentes",
    "A08": "Estudio sin criterios confirmados",
}


def evidencia(res) -> None:
    e = res.entradas
    par = e.parametros
    nombres = ("r", "rho_rev", "rho_retr", "c_api_h", "delta", "h_def", "p_lic", "h_cap", "h_int")
    with st.container(border=True, key="ech_par"):
        titulo_panel(
            "¿De dónde sale cada parámetro?",
            "Los supuestos no tienen estudio publicado: léelos con cautela",
        )
        st.dataframe(
            [
                {
                    "Parámetro": etiqueta(n),
                    "Mín": getattr(par, n).minimo,
                    "Esperado": getattr(par, n).esperado,
                    "Máx": getattr(par, n).maximo,
                    "Origen": getattr(par, n).origen,
                    "Estudios": "; ".join(getattr(par, n).ids_estudios) or "—",
                    "Justificación": getattr(par, n).justificacion,
                }
                for n in nombres
            ],
            width="stretch",
            hide_index=True,
            height="stretch",
        )
    izq, der = st.columns([3, 2], gap="medium")
    with izq, st.container(border=True, key="ech_est"):
        titulo_panel("Estudios", f"{len(e.estudios)} registrados")
        if e.estudios:
            st.dataframe(
                [
                    {
                        "Id": s.id,
                        "Autores": s.autores,
                        "Año": s.ano,
                        "Título": s.titulo,
                        "r": s.r_equivalente,
                        "Cumple": s.cumple,
                        "Enlace": s.doi_url or None,
                    }
                    for s in e.estudios
                ],
                width="stretch",
                hide_index=True,
                height="stretch",
                column_config={"Enlace": st.column_config.LinkColumn("Enlace")},
            )
        else:
            st.caption("Sin estudios registrados.")
    with der, st.container(border=True, key="ech_avi"):
        titulo_panel("Avisos", f"{len(e.avisos)}")
        if e.avisos:
            st.dataframe(
                [
                    {
                        "Aviso": _AVISO.get(a.codigo, a.codigo),
                        "Detalle": a.mensaje,
                        "Celda": f"{a.hoja}!{a.celda}".rstrip("!"),
                    }
                    for a in e.avisos
                ],
                width="stretch",
                hide_index=True,
                height="stretch",
            )
        else:
            st.caption("Sin avisos.")


# ---------------------------------------------------------------------------------
# 6. Export
# ---------------------------------------------------------------------------------

_DESCARGAS = (
    ("reporte.xlsx", "Libro Excel", "Cifras con fórmula y celda de origen",
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "table_chart"),
    ("reporte.md", "Informe en texto", "Resumen legible para documentar", "text/markdown", "description"),
    ("resultados.json", "Datos JSON", "Para otras herramientas", "application/json", "data_object"),
    ("sensibilidad.png", "Gráfico", "Imagen para informes", "image/png", "image"),
)


def exportar(reportes: dict | None, libro_completado=None) -> None:
    if not reportes:
        return
    tarjetas = [
        (archivo, titulo, detalle, mime, icono, reportes.get(archivo))
        for archivo, titulo, detalle, mime, icono in _DESCARGAS
    ]
    if libro_completado:
        nombre, datos = libro_completado
        tarjetas.append(
            (nombre, "Tu Excel completado", "Con los datos que confirmaste",
             _DESCARGAS[0][3], "auto_awesome", datos)
        )
    columnas = st.columns(len(tarjetas), gap="small")
    for indice, (columna, (archivo, titulo, detalle, mime, icono, datos)) in enumerate(
        zip(columnas, tarjetas)
    ):
        with columna, st.container(border=True, key=f"ecx_{indice}"):
            st.markdown(
                f'<div class="ec-dl"><span class="material-symbols-rounded ec-dl-ic">'
                f"{icono}</span><b>{html(titulo)}</b><span>{html(detalle)}</span>"
                f"<code>{html(archivo)}</code></div>",
                unsafe_allow_html=True,
            )
            if datos is not None:
                st.download_button(
                    "Descargar",
                    data=datos,
                    file_name=archivo,
                    mime=mime,
                    icon=":material/download:",
                    width="stretch",
                    key=f"dl_{indice}",
                    type="primary" if indice == 0 else "secondary",
                )
    if "reporte.md" in reportes:
        with st.container(border=True, key="ecv_prev"):
            titulo_panel("Vista previa del informe", "reporte.md")
            with st.container(key="ecv_scroll"):
                st.markdown(reportes["reporte.md"].decode("utf-8"))
