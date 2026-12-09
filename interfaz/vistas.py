"""Page sections. One screen per view: short labels, charts first, details on hover."""

import pandas as pd
import streamlit as st

from modelo import asistente as _catalogo

from . import graficos
from .componentes import info, kpi, pie, tabla, tabla_texto, titulo_panel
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


def inicio(plantilla_bytes=None, ejemplo_bytes=None) -> str | None:
    """Home: three clear ways to start. Returns the chosen action or None."""
    st.markdown(
        """
<div class="ec-land">
<h2>¿Conviene usar agentes de IA en tu proyecto?</h2>
<p>Comparamos el costo de tu proyecto con y sin agentes de IA en tres escenarios.
Elige cómo quieres empezar: no necesitas tener todos los datos, te ayudamos con el resto.</p>
</div>
""",
        unsafe_allow_html=True,
    )
    accion = None
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1, st.container(border=True, key="ecl_subir"):
        st.markdown(
            '<div class="ec-opt"><span class="ec-opt-ic" aria-hidden="true">upload_file</span>'
            "<h3>Tengo mi Excel</h3><span>Súbelo arriba. Si le falta algo, te recomendamos "
            "los valores y tú confirmas.</span></div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="ec-opt-hint"><span aria-hidden="true">⬆</span> Arrástralo al cuadro de arriba</div>',
            unsafe_allow_html=True,
        )
    with c2, st.container(border=True, key="ecl_form"):
        st.markdown(
            '<div class="ec-opt"><span class="ec-opt-ic" aria-hidden="true">edit_note</span>'
            "<h3>Llenar un formulario</h3><span>Sin Excel: responde unas preguntas guiadas "
            "(4 pasos) y calculamos por ti.</span></div>",
            unsafe_allow_html=True,
        )
        if st.button("Empezar formulario", type="primary", icon=":material/arrow_forward:",
                     width="stretch", key="btn_form"):
            accion = "formulario"
    with c3, st.container(border=True, key="ecl_plant"):
        st.markdown(
            '<div class="ec-opt"><span class="ec-opt-ic" aria-hidden="true">download</span>'
            "<h3>Descargar la plantilla</h3><span>El Excel de 9 hojas listo para llenar "
            "(celdas amarillas), o un ejemplo ya lleno.</span></div>",
            unsafe_allow_html=True,
        )
        d1, d2 = st.columns(2, gap="small")
        if plantilla_bytes:
            d1.download_button("Plantilla", data=plantilla_bytes, file_name="plantilla_entradas.xlsx",
                               mime=_DESCARGAS[0][3], icon=":material/download:", width="stretch",
                               key="dl_plantilla")
        if ejemplo_bytes:
            d2.download_button("Ejemplo", data=ejemplo_bytes, file_name="ejemplo_entradas.xlsx",
                               mime=_DESCARGAS[0][3], icon=":material/download:", width="stretch",
                               key="dl_ejemplo")
    st.markdown('<div class="ec-or"><span>o</span></div>', unsafe_allow_html=True)
    _, centro, _ = st.columns([1.3, 1, 1.3])
    with centro:
        if ejemplo_bytes and st.button("Probar con un proyecto de ejemplo", icon=":material/play_circle:",
                                       width="stretch", key="btn_demo"):
            accion = "ejemplo"
    return accion


def _lista_problemas(lista, alto: int | None = None) -> None:
    filas = "".join(
        f'<div class="ec-fix">{svg("x_circle", 14)} '
        f"<b>{html(_PROBLEMA.get(p.codigo, p.mensaje))}</b> · "
        f'<code>{html(p.hoja)}{"!" + html(p.celda) if p.celda else ""}</code> '
        f'<span class="ec-muted">{html(p.mensaje)}</span></div>'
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
_ICONO = {
    "Proyecto": "folder_open",
    "Factores COCOMO": "tune",
    "Agentes de IA": "smart_toy",
    "Estudios": "menu_book",
}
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


def _explicacion(s):
    """Plain-language explanation for a suggestion; None if unavailable."""
    try:
        from modelo.explicaciones import explicar

        exp = dict(explicar(s.clave, s.recomendado))
        simbolo = s.clave.split(":", 1)[-1]
        base = _catalogo.AGENTES.get(simbolo) if s.clave.startswith("parametros_ia:") else None
        if base and s.fuente != base[2] and s.tipo == "trio":
            # The range came from the user's own studies, not from the catalog.
            lo, mid, hi = (float(x) for x in s.recomendado)
            coma = lambda x: _fmt(x).replace(".", ",")
            exp["porque"] = (
                f"Te recomendamos usar entre {coma(lo)} y {coma(hi)}, con {coma(mid)} esperado: "
                f"{s.fuente[0].lower()}{s.fuente[1:]}."
            )
        return exp
    except Exception:  # noqa: BLE001 -- explanations must never break the form
        return None


def _rango_html(trio) -> str:
    """Min–expected–max drawn as a small range bar."""
    lo, mid, hi = (float(x) for x in trio)
    tope = max(hi, 1e-9) * 1.12
    pos = lambda v: max(0.0, min(100.0, v / tope * 100))
    return (
        '<div class="ec-range">'
        f'<div class="bar"><div class="span" style="left:{pos(lo):.1f}%;width:{max(pos(hi) - pos(lo), 1.2):.1f}%"></div>'
        f'<div class="pt" style="left:{pos(mid):.1f}%"></div></div>'
        f'<div class="lbl"><span>mín <b>{_fmt(lo)}</b></span><span>esperado <b>{_fmt(mid)}</b></span>'
        f"<span>máx <b>{_fmt(hi)}</b></span></div></div>"
    )


def _validar(s, valor):
    """Error message for a value, or None."""
    if s.tipo == "trio":
        if valor is None or any(v is None for v in valor):
            return "Completa mínimo, esperado y máximo"
        if not valor[0] <= valor[1] <= valor[2]:
            return "Debe cumplirse mín ≤ esperado ≤ máx"
        return None
    if _es_moneda_distinta(s):
        return None if valor == "USD" else "Marca la casilla o convierte tus montos"
    if s.tipo == "texto":
        return None if valor and str(valor).strip() else "Escribe un valor"
    if valor is None:
        return None if s.extra.get("opcional") else "Falta este dato"
    if valor <= 0 and not s.clave.startswith("estudios:"):
        return "Debe ser mayor que 0"
    return None


def _guardar(store, clave, widget_key, transformar=lambda x: x):
    """on_change callback: keep the edit even when the card is filtered out."""
    def _cb():
        store[clave] = transformar(st.session_state.get(widget_key))
    return _cb


def _tarjeta(s, idx: str, store: dict, intento: bool):
    """Interactive card. Returns (value used, error or None)."""
    pide = _pide(s)
    personal = store.get(f"{s.clave}::mio", pide)
    valor = store.get(s.clave, None if pide else s.recomendado)
    if _es_moneda_distinta(s) and s.clave not in store:
        valor = None
    error = _validar(s, valor)
    estado = "bad" if (error and intento) else ("need" if error else ("own" if personal and not pide else "ok"))
    texto_estado = {
        "bad": error,
        "need": "Escríbelo" if s.requiere_usuario else "Confírmalo",
        "own": "Tu valor",
        "ok": "Listo" if pide else "Recomendado",
    }[estado]
    with st.container(border=True, key=f"ecc_{estado}_{idx}"):
        icono = _ICONO.get(s.grupo, "info")
        porque = s.motivo and f'<span class="why">{html(s.motivo)}</span>'
        st.markdown(
            f'<div class="ec-card-h"><span class="ec-ic" aria-hidden="true">{icono}</span>'
            f'<div class="t"><b>{html(s.etiqueta)}</b>{porque or ""}</div>'
            f'<span class="ec-badge {estado}">{html(texto_estado)}</span></div>',
            unsafe_allow_html=True,
        )
        exp = _explicacion(s)
        if not pide:
            cambiar = st.toggle(
                "Usar otro valor",
                value=personal,
                key=f"{idx}_mio",
                on_change=_guardar(store, f"{s.clave}::mio", f"{idx}_mio"),
            )
            if not cambiar:
                valor = s.recomendado
                store.pop(s.clave, None)
        else:
            cambiar = True

        if not cambiar:
            cuerpo = (
                _rango_html(s.recomendado)
                if s.tipo == "trio"
                else f'<div class="ec-big{" txt" if s.tipo == "texto" or s.recomendado is None else ""}" '
                f'title="{html(_fmt(s.recomendado))}">'
                f'{html(_fmt(s.recomendado) if s.recomendado is not None else "Vacío (opcional)")}</div>'
            )
            st.markdown(cuerpo, unsafe_allow_html=True)
        elif s.tipo == "trio":
            base = valor if valor is not None else s.recomendado
            cols = st.columns(3, gap="small")
            nuevos = []
            for col, nombre, v, suf in zip(cols, ("Mínimo", "Esperado", "Máximo"), base, ("mi", "es", "ma")):
                k = f"{idx}_{suf}"
                nuevos.append(col.number_input(nombre, value=float(v), min_value=0.0, format="%g", step=0.01, key=k))
            valor = tuple(float(x) for x in nuevos)
            store[s.clave] = valor
            st.markdown(_rango_html(valor) if not _validar(s, valor) else "", unsafe_allow_html=True)
        elif _es_moneda_distinta(s):
            k = f"{idx}_ok"
            ok = st.checkbox(
                "Mis montos ya están en USD", value=valor == "USD", key=k,
                on_change=_guardar(store, s.clave, k, lambda x: "USD" if x else None),
            )
            valor = "USD" if ok else None
            store[s.clave] = valor
        elif s.tipo == "texto" and s.clave.startswith("estudios:M"):
            k = f"{idx}_sel"
            opciones = ["Por revisar", "Si", "No"]
            actual = valor if valor in opciones else "Por revisar"
            valor = st.selectbox("Valor", opciones, index=opciones.index(actual), key=k, label_visibility="collapsed")
            store[s.clave] = valor
        elif s.tipo == "texto":
            k = f"{idx}_txt"
            valor = st.text_input(
                "Valor", value="" if valor is None else _fmt(valor), key=k, label_visibility="collapsed"
            ).strip()
            store[s.clave] = valor
        else:
            k = f"{idx}_num"
            opcional = bool(s.extra.get("opcional"))
            valor = st.number_input(
                "Valor",
                value=None if valor is None else float(valor),
                min_value=0.0, format="%g",
                step=1.0 if s.clave.endswith("n_u") else 0.01,
                placeholder="Opcional: déjalo vacío" if opcional else "Escribe el valor aquí",
                key=k, label_visibility="collapsed",
            )
            store[s.clave] = valor

        fuente = _EJEMPLO.get(s.clave, s.fuente) if s.requiere_usuario else s.fuente
        if exp:
            st.markdown(
                f'<div class="ec-reco"><span class="ec-reco-ic" aria-hidden="true">lightbulb</span>'
                f"<span>{html(exp['porque'])}</span></div>",
                unsafe_allow_html=True,
            )
            with st.popover("¿Qué es esto?", icon=":material/help:"):
                st.markdown(f"**{s.etiqueta}**")
                st.markdown(exp["que_es"])
                st.markdown(f":material/trending_up: {exp['impacto']}")
                st.markdown(f":material/tips_and_updates: {exp['consejo']}")
                st.caption(f"Fuente: {fuente}")
        else:
            st.markdown(f'<div class="ec-card-f" title="{html(fuente)}">{html(fuente)}</div>', unsafe_allow_html=True)
    return valor, _validar(s, valor)


def _anillo(hechos: int, total: int, color: str) -> str:
    """Small SVG progress ring."""
    frac = hechos / total if total else 1
    r, c = 30, 2 * 3.14159 * 30
    return (
        f'<svg width="76" height="76" viewBox="0 0 76 76" class="ec-ring" aria-hidden="true" focusable="false">'
        f'<circle cx="38" cy="38" r="{r}" fill="none" stroke="currentColor" stroke-opacity=".12" stroke-width="7"/>'
        f'<circle cx="38" cy="38" r="{r}" fill="none" stroke="{color}" stroke-width="7" stroke-linecap="round" '
        f'stroke-dasharray="{c * frac:.1f} {c:.1f}" transform="rotate(-90 38 38)"/>'
        f'<text x="38" y="43" text-anchor="middle" font-size="15" font-weight="700" fill="currentColor">{hechos}/{total}</text></svg>'
    )


def asistente(diagnostico, errores_confirmacion=None, al_confirmar=None):
    """Interactive review: filterable cards with the recommended value already chosen.

    When the user presses Calcular and nothing is missing, ``al_confirmar(valores)``
    runs here (progress next to the button) and the page reruns. Without
    ``al_confirmar`` the confirmed values are returned instead.
    """
    sug = diagnostico.sugerencias
    orden = lambda s: (not _pide(s), _GRUPOS.index(s.grupo) if s.grupo in _GRUPOS else 9)
    items = sorted((s for s in sug if s.tipo != "accion"), key=orden)
    acciones = [s for s in sug if s.tipo == "accion"]
    pend = diagnostico.pendientes
    huella = (st.session_state.get("file_hash") or "x")[:10]
    marca_intento = f"asis_intento_{huella}"
    intento = bool(st.session_state.get(marca_intento))
    store = st.session_state.setdefault(f"asis_store_{huella}", {})

    # Current values (from the store) decide progress before rendering the cards.
    def actual(s):
        if s.clave in store and (_pide(s) or store.get(f"{s.clave}::mio")):
            return store[s.clave]
        return None if _pide(s) else s.recomendado

    errores_previos = {s.clave: _validar(s, actual(s)) for s in items}
    total = len(items)
    cabecera = st.empty()  # filled after the cards, so it reflects the latest edits

    lista, lado = st.columns([3.1, 1], gap="medium")
    with lista:
        conteo = {g: sum(s.grupo == g for s in items) for g in _GRUPOS}
        opciones = [f"Todo · {total}"]
        faltan = [s for s in items if errores_previos[s.clave]]
        if faltan:
            opciones.append(f"Por completar · {len(faltan)}")
        opciones += [f"{g} · {n}" for g, n in conteo.items() if n]
        filtro = st.segmented_control(
            "Filtrar", opciones, default=opciones[1] if faltan else opciones[0],
            key=f"asis_filtro_{huella}_{len(faltan) > 0}", label_visibility="collapsed",
        ) or opciones[0]
        if filtro.startswith("Por completar"):
            visibles = [s for s in items if errores_previos[s.clave]]
        elif filtro.startswith("Todo"):
            visibles = items
        else:
            grupo = filtro.split(" · ")[0]
            visibles = [s for s in items if s.grupo == grupo]

        with st.container(key="eca_lista"):
            cols = st.columns(2, gap="small")
            for n, s in enumerate(visibles):
                idx = f"as_{huella}_{items.index(s)}"
                with cols[n % 2]:
                    _tarjeta(s, idx, store, intento)
            if not visibles:
                st.success("¡Nada pendiente aquí!", icon=":material/check_circle:")

    # Values for every item, including the ones filtered out of view.
    valores: dict = {}
    errores: list[str] = []
    for s in items:
        v = actual(s)
        e = _validar(s, v)
        if e:
            errores.append(f"{s.etiqueta}: {e}")
        elif v is not None or s.extra.get("opcional"):
            valores[s.clave] = v
    hechos = total - len(errores)
    if pend:
        titulo, bajada, tono = (
            f"Corrige {len(pend)} error(es) en tu Excel para poder calcular",
            "Lo demás ya tiene un valor recomendado.", "bad",
        )
    elif errores:
        titulo = f"Falta{'n' if len(errores) > 1 else ''} {len(errores)} dato(s) para calcular"
        bajada = f"Completamos {hechos} de {total} con valores recomendados. Completa lo que está en naranja."
        tono = "need"
    else:
        titulo = f"Completamos {total} dato(s) de tu Excel"
        bajada = "Todo listo. Revisa si quieres (activa «Usar otro valor» para cambiar uno) y pulsa Calcular."
        tono = "ok"
    cabecera.markdown(
        f'<div class="ec-wiz"><div class="ec-wiz-t"><h2>{html(titulo)}</h2><p>{html(bajada)}</p></div>'
        f'<div class="ec-steps2"><span class="s {tono} on">1 Revisa</span><i></i>'
        f'<span class="s">2 Calcula</span><i></i><span class="s">3 Resultado</span></div></div>',
        unsafe_allow_html=True,
    )

    with lado, st.container(border=True, key="eca_lado"):
        color = "var(--ec-neg)" if pend else ("var(--ec-warn)" if errores else "var(--ec-pos)")
        st.markdown(
            f'<div class="ec-prog">{_anillo(hechos, total, color)}<div>'
            f'<b>{"Listo para calcular" if not errores and not pend else "Casi listo"}</b>'
            f'<span>{hechos} de {total} datos completos</span></div></div>',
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
                st.caption(f"Se agregarán hojas que faltaban ({', '.join(s.recomendado)}).")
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
        elif errores:
            st.caption(f"{len(errores)} para completar · usa el filtro «Por completar».")
        elif not pend:
            st.caption("Tu Excel original no se modifica.")

        if pulsado and not errores and not pend:
            st.session_state.pop(marca_intento, None)
            if al_confirmar is None:
                return valores
            # Only flag the request here; the app runs the calculation at the top
            # of the next pass with a full-width progress panel (see app.py).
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


def _certeza(d) -> tuple[str, str]:
    """Plain-language label for robustness: (css class, text)."""
    por = {e.nombre: (0.0 if abs(e.resultado.ahorro_neto) < 0.005 else e.resultado.ahorro_neto) > 0
           for e in d.escenarios}
    a_favor = [n for n, v in por.items() if v]
    conviene = d.veredicto == "conviene"
    if d.robusta:
        texto = ("Seguro: conviene en los 3 escenarios" if conviene
                 else "Seguro: no conviene en ningún escenario")
        return "", texto
    en_contra = [n for n, v in por.items() if not v]
    if conviene and en_contra:
        return "ec-warn", f"Incierto: en el {' y '.join(en_contra)} ya no conviene"
    if not conviene and a_favor:
        return "ec-warn", f"Incierto: solo conviene en el {' y '.join(a_favor)}"
    return "ec-warn", "Incierto: el resultado depende de cómo rindan los agentes"


_AYUDA_CERTEZA = (
    "Calculamos 3 escenarios con los valores mínimo, esperado y máximo de los agentes: "
    "pesimista (los agentes rinden poco y cuestan más), esperado (lo más probable) y optimista "
    "(rinden mucho y cuestan menos). Si los 3 dan la misma respuesta, el resultado es seguro; "
    "si no, depende de cómo les vaya a los agentes en tu equipo."
)


def resumen(res) -> None:
    d, b = res.decision, res.base
    e_esp = _esperado(res)
    esp = e_esp.resultado
    positivo = d.veredicto == "conviene"
    parte = esp.ahorro_neto / b.C_trad if b.C_trad else 0
    clase_cert, texto_cert = _certeza(d)

    cols = st.columns([2.35, 1, 1, 1, 1, 1], gap="small")
    with cols[0]:
        tag = (
            f'<span class="ec-tag {clase_cert}">'
            f'{svg("check_circle" if not clase_cert else "exclamation_triangle", 12)} '
            f"{html(texto_cert)}</span>"
        )
        sub = (
            f"Ahorran {usd(esp.ahorro_bruto)} y cuestan {usd(esp.C_adop)}: ganas {usd(esp.ahorro_neto)}."
            if positivo
            else f"Ahorran {usd(esp.ahorro_bruto)} pero cuestan {usd(esp.C_adop)}: pierdes "
            f"{usd(abs(esp.ahorro_neto))}."
        )
        st.markdown(
            f'<div class="ec-verdict {"pos" if positivo else "neg"}">'
            f'<div class="ic" aria-hidden="true">{svg("check_circle" if positivo else "x_circle", 34)}</div><div>'
            f'<div class="t">{"Conviene usar agentes" if positivo else "No conviene usar agentes"}</div>'
            f'<div class="s">{html(sub)}</div>'
            f'<div class="ec-tagrow">{tag}{info(_AYUDA_CERTEZA)}</div></div></div>',
            unsafe_allow_html=True,
        )
    with cols[1]:
        kpi("Sin agentes", usd_corto(b.C_trad), "costo sin IA",
            ayuda=f"Lo que costaría hacer el proyecto sin agentes de IA, según COCOMO II: "
                  f"{num(b.PM, 1)} persona-mes × {usd(res.entradas.proyecto.c_pm)}. Es la referencia "
                  "contra la que comparamos.")
    with cols[2]:
        kpi("Con agentes", usd_corto(esp.C_ia), "si usas agentes",
            "pos" if esp.C_ia < b.C_trad else "neg",
            ayuda="Costo del proyecto usando agentes (escenario esperado): el costo sin agentes, menos "
                  "las horas que ahorran, más lo que cuesta usarlos. Si es menor que «Sin agentes», conviene.")
    with cols[3]:
        kpi(
            "Ahorro neto",
            ("+" if esp.ahorro_neto > 0 else "") + usd_corto(esp.ahorro_neto),
            ("ahorras " if esp.ahorro_neto > 0 else "pierdes ") + f"{pct(abs(parte), 0)} del costo",
            "pos" if esp.ahorro_neto > 0 else "neg",
            ayuda="La diferencia entre lo que ahorran los agentes y lo que cuesta usarlos. "
                  "Positivo = ganas dinero; negativo = pierdes. Es lo que decide el veredicto.",
            lado="der",
        )
    with cols[4]:
        rbc = esp.rbc
        kpi(
            "Beneficio / costo",
            "—" if rbc is None else num(rbc, 2),
            "sin costo de adopción" if rbc is None else (
                f"US$ 1 rinde US$ {num(rbc, 2)}"
            ),
            "" if rbc is None else ("pos" if rbc > 1 else "neg"),
            ayuda="Cuánto te devuelve cada dólar que pones en agentes. Mayor que 1 = recuperas más "
                  f"de lo que gastas (conviene); menor que 1 = pierdes. Valor exacto: {num(rbc, 4) if rbc else '—'}.",
            lado="der",
        )
    with cols[5]:
        m = esp.recuperacion_meses
        dentro = m is not None and esp.recupera_dentro_de_T
        kpi(
            "Recuperas en",
            "No recupera" if m is None else _tiempo(m),
            (("dentro del plazo · " if dentro else "plazo: ") + _tiempo(b.T)) if m is not None
            else "no se recupera",
            "pos" if dentro else "neg",
            ayuda="Cuánto tiempo del proyecto pasa hasta que el ahorro cubre lo invertido en agentes. "
                  "Si es más largo que la duración del proyecto, no alcanzas a recuperarlo.",
            lado="der",
        )

    c1, c2, c3 = st.columns([1.05, 1, 1.15], gap="small")
    with c1, st.container(border=True, key="ecp_costo"):
        titulo_panel(
            "Costo del proyecto", "USD",
            ayuda="La barra gris es el costo sin agentes (y la línea punteada). Las otras 3 son el costo "
                  "con agentes en cada escenario: azul si queda por debajo (conviene), rojo si queda "
                  "por encima (sale más caro).",
        )
        st.altair_chart(graficos.costos(b, d.escenarios), **_ESTIRAR)
        baratos = [e.nombre for e in d.escenarios if e.resultado.C_ia <= b.C_trad]
        if len(baratos) == 3:
            lectura = "En los 3 escenarios, con agentes cuesta <b>menos</b>."
        elif not baratos:
            lectura = "En los 3 escenarios, con agentes cuesta <b>más</b>."
        else:
            lectura = f"Con agentes solo cuesta menos en el escenario <b>{' y '.join(baratos)}</b>."
        pie(f"<b>Cómo leerlo:</b> {lectura}")
    with c2, st.container(border=True, key="ecp_gasto"):
        titulo_panel(
            "¿En qué se gasta?", "costo de usar agentes",
            ayuda="Lo que cuesta adoptar agentes en el escenario esperado, por partes: licencias, "
                  "capacitación, integración y uso (revisar y corregir lo que hace la IA, API y defectos). "
                  "El trozo más grande es el que más conviene reducir.",
        )
        if esp.C_adop > 0:
            st.altair_chart(graficos.desglose(e_esp), **_ESTIRAR)
            k = e_esp.costos
            partes = {"licencias": k.C_lic, "capacitación": k.C_cap, "integración": k.C_int,
                      "uso del agente": max(esp.C_adop - k.C_fijo, 0.0)}
            mayor = max(partes, key=partes.get)
            pie(f"<b>Cómo leerlo:</b> lo que más pesa es <b>{mayor}</b> "
                f"({pct(partes[mayor] / esp.C_adop, 0)} de {usd(esp.C_adop)}).")
        else:
            st.info("Sin costos de adopción en este escenario.", icon=":material/info:")
    with c3, st.container(border=True, key="ecp_mueve"):
        titulo_panel(
            "¿Qué mueve el ahorro?", f"si cambia ±{d.x_pct:.0f} %",
            ayuda=f"Cuánto cambiaría tu ahorro si un dato fuera {d.x_pct:.0f} % mayor (azul) o menor "
                  "(naranja), dejando lo demás igual. Las barras más largas son los datos que más "
                  "deciden el resultado: vale la pena medirlos bien.",
        )
        st.altair_chart(graficos.tornado(d.sensibilidad, d.x_pct, top=5), **_ESTIRAR)
        if d.sensibilidad:
            top = d.sensibilidad[0]
            lo, hi = sorted((top.efecto_bajo, top.efecto_alto))
            gira = (esp.ahorro_neto > 0) != (esp.ahorro_neto + lo > 0) or (esp.ahorro_neto > 0) != (esp.ahorro_neto + hi > 0)
            pie(
                f"<b>Cómo leerlo:</b> <b>{html(etiqueta(top.parametro))}</b> es lo que más pesa"
                + (": un error de ±{:.0f} % en ese dato cambia la decisión.".format(d.x_pct) if gira else ".")
            )

    _umbral(res)


def _umbral(res) -> None:
    esp = _esperado(res)
    r, r_min = esp.valores.r, esp.resultado.r_estrella
    tope = max(r, r_min, 0.01) * 1.25
    ancho = min(r / tope * 100, 100)
    marca = min(max(r_min / tope * 100, 0), 100)
    ok = r >= r_min
    color = "var(--ec-pos)" if ok else "var(--ec-neg)"
    ayuda = (
        "La barra de color es cuánto más rápido se espera que trabajen los agentes en el trabajo "
        "delegable. La rayita negra es el mínimo necesario para no perder dinero. Si la barra no "
        "llega a la rayita, no conviene; si la pasa, conviene."
    )
    with st.container(border=True, key="ec_umbral"):
        a, b = st.columns([1.3, 3], vertical_alignment="center", gap="medium")
        a.markdown(
            f'<div class="ec-ph"><h2 class="h">¿Rinden lo suficiente?</h2></div>'
            f'<div class="ec-foot" style="margin-top:.1rem">Los agentes deben ahorrar al menos '
            f"<b>{pct(r_min, 0)}</b> del tiempo; se espera <b>{pct(r, 0)}</b> "
            f'<span class="{"ec-pos" if ok else "ec-neg"}">'
            f'{"✓ alcanza" if ok else "✗ no alcanza"}</span></div>',
            unsafe_allow_html=True,
            help=ayuda,
        )
        b.markdown(
            f'<div class="ec-bullet"><div class="fill" style="width:{ancho:.1f}%;background:{color}"></div>'
            f'<div class="mark" style="left:{marca:.1f}%"><i>mínimo para no perder: {pct(r_min, 0)}</i></div></div>'
            f'<div class="ec-bullet-leg"><span>0 %</span><span>se espera {pct(r, 0)}</span>'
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
        tabla_texto(
            ["Parámetro", "Mín", "Esperado", "Máx", "Origen", "Estudios", "Justificación"],
            [
                [
                    html(etiqueta(n)),
                    html(_dato(getattr(par, n).minimo)),
                    html(_dato(getattr(par, n).esperado)),
                    html(_dato(getattr(par, n).maximo)),
                    html(getattr(par, n).origen),
                    html("; ".join(getattr(par, n).ids_estudios) or "—"),
                    html(getattr(par, n).justificacion),
                ]
                for n in nombres
            ],
            "Parámetros y su origen",
            "par",
            numericas=(1, 2, 3),
        )
    izq, der = st.columns([3, 2], gap="medium")
    with izq, st.container(border=True, key="ech_est"):
        titulo_panel("Estudios", f"{len(e.estudios)} registrados")
        if e.estudios:
            tabla_texto(
                ["Id", "Autores", "Año", "Título", "r", "Cumple", "Enlace"],
                [
                    [
                        html(s.id),
                        html(s.autores),
                        html(s.ano),
                        html(s.titulo),
                        "—" if s.r_equivalente is None else html(s.r_equivalente),
                        html(s.cumple),
                        _enlace(s.doi_url),
                    ]
                    for s in e.estudios
                ],
                "Estudios registrados",
                "est",
                numericas=(4,),
                cortas=(0, 2),
            )
        else:
            st.caption("Sin estudios registrados.")
    with der, st.container(border=True, key="ech_avi"):
        titulo_panel("Avisos", f"{len(e.avisos)}")
        if e.avisos:
            tabla_texto(
                ["Aviso", "Detalle", "Celda"],
                [
                    [
                        html(_AVISO.get(a.codigo, a.codigo)),
                        html(a.mensaje),
                        html(f"{a.hoja}!{a.celda}".rstrip("!")),
                    ]
                    for a in e.avisos
                ],
                "Avisos",
                "avi",
            )
        else:
            st.caption("Sin avisos.")


def _dato(valor) -> str:
    return "—" if valor is None else str(valor)


def _enlace(url: str | None) -> str:
    """Link cell; only http(s) addresses become anchors."""
    if not url:
        return "—"
    if url.lower().startswith(("http://", "https://")):
        return f'<a href="{html(url)}" target="_blank" rel="noopener noreferrer">{html(url)}</a>'
    return html(url)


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
                f'<div class="ec-dl"><span class="material-symbols-rounded ec-dl-ic" aria-hidden="true">'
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


# ---------------------------------------------------------------------------------
# 1b. Plain-language explanation ("¿Por qué?")
# ---------------------------------------------------------------------------------


def _balanza(i) -> str:
    """Two horizontal bars: what you gain vs. what it costs (stacked by item)."""
    tope = max(i.ganas, i.cuesta, 1e-9)
    colores = ("#257DE0", "#F47230", "#00B894", "#F2A600")
    segmentos = "".join(
        f'<span style="width:{v / tope * 100:.2f}%;background:{c}" title="{html(n)}: US$ {v:,.0f}"></span>'
        for (n, v), c in zip(i.componentes_costo, colores)
        if v > 0
    )
    leyenda = "".join(
        f'<i><b style="background:{c}"></b>{html(n.split(" (")[0])}</i>'
        for (n, v), c in zip(i.componentes_costo, colores)
        if v > 0
    )
    return (
        '<div class="ec-bal">'
        f'<div class="row"><span class="lbl">Lo que ganas</span><div class="track">'
        f'<span style="width:{i.ganas / tope * 100:.2f}%;background:var(--ec-pos)"></span></div>'
        f'<b class="ec-num">{usd(i.ganas)}</b></div>'
        f'<div class="row"><span class="lbl">Lo que cuesta</span><div class="track">{segmentos}</div>'
        f'<b class="ec-num">{usd(i.cuesta)}</b></div>'
        f'<div class="leg">{leyenda}</div></div>'
    )


def porque(res, asistidos=None) -> None:
    """Tell the story of the result in plain words."""
    from modelo.interpretacion import interpretar

    i = interpretar(res, asistidos=len(asistidos or ()))
    clase = "pos" if i.conviene else "neg"
    izq, der = st.columns([1.15, 1], gap="medium")
    with izq:
        st.markdown(
            f'<div class="ec-why-head {clase}">'
            f'<div class="ic" aria-hidden="true">{svg("check_circle" if i.conviene else "x_circle", 30)}</div>'
            f"<div><h2>{html(i.titular)}</h2><p>{html(i.resumen)}</p></div></div>"
            + _balanza(i),
            unsafe_allow_html=True,
        )
    with der:
        seguridad = i.pasos[-1]
        st.markdown(
            f'<div class="ec-why-sure {seguridad.tono}"><span class="t">{html(seguridad.titulo)}</span>'
            f'<b>{html(seguridad.cifra)}</b><p>{html(seguridad.texto)}</p></div>',
            unsafe_allow_html=True,
        )

    izq, der = st.columns([1.15, 1], gap="medium")
    with izq, st.container(key="ecw_pasos"):
        cols = st.columns(2, gap="small")
        for n, paso in enumerate(i.pasos[:4]):
            with cols[n % 2]:
                st.markdown(
                    f'<div class="ec-step-card {paso.tono}"><span class="t">{html(paso.titulo)}</span>'
                    f'<b class="ec-num">{html(paso.cifra)}</b><p>{html(paso.texto)}</p></div>',
                    unsafe_allow_html=True,
                )
    with der, st.container(key="ecw_lado"):
        st.markdown(
            '<div class="ec-why-list"><h3>¿Qué cambiaría la decisión?</h3>'
            + "".join(f"<div><span aria-hidden='true'>↻</span>{html(c)}</div>" for c in i.cambiaria)
            + '</div><div class="ec-why-list rec"><h3>Qué te recomendamos</h3>'
            + "".join(f"<div><span aria-hidden='true'>→</span>{html(r)}</div>" for r in i.recomendaciones)
            + "</div>",
            unsafe_allow_html=True,
        )
