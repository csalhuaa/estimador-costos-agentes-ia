"""Guided web form: fill the inputs step by step, without an Excel file.

The form only collects values; ``modelo.plantilla.construir_desde_formulario``
turns them into a regular workbook, which then follows the same path as an
uploaded file (validation, assistant if something is missing, calculation).
"""

from __future__ import annotations

import streamlit as st

from modelo import asistente
from modelo.asistente import Sugerencia
from modelo.constantes import NOMBRES_EM, constantes_predeterminadas
from modelo import niveles_cocomo as nc

from . import vistas
from .formato import html

PASOS = (
    ("Tu proyecto", "folder_open"),
    ("Agentes de IA", "smart_toy"),
    ("Ajustes COCOMO", "tune"),
    ("Revisar y calcular", "task_alt"),
)
_SF = tuple(constantes_predeterminadas().sf_nominal)
_FACTORES = (*_SF, *NOMBRES_EM, "SCED_EM", "SCED_pct")
HORAS_MES = 152


def _estado() -> dict:
    s = st.session_state
    if s.get("form_vals") is None:
        try:
            from modelo.plantilla import valores_por_defecto

            base = dict(valores_por_defecto())
        except Exception:  # noqa: BLE001 -- fall back to the assistant's catalog
            base = {}
        for simbolo, (_, rec, _, _) in asistente.PROYECTO.items():
            base.setdefault(f"proyecto:{simbolo}", rec)
        for simbolo, (_, trio, _) in asistente.AGENTES.items():
            base.setdefault(f"parametros_ia:{simbolo}", trio)
        base["proyecto:moneda"] = "USD"
        for clave in ("proyecto:nombre",):
            base[clave] = base.get(clave) or ""
        s.form_vals = base
        s.form_defaults = dict(base)
        s.form_store = {}
        s.form_paso = 0
        s.form_size_modo = "Líneas de código"
        s.form_cpm_modo = "Desde mi tarifa por hora"
        s.form_tipico = True
    if s.get("form_niveles") is None:
        v = s.form_vals
        niveles = {}
        for sim in nc.FACTORES:
            clave = "proyecto:SCED_EM" if sim == "SCED" else f"proyecto:{sim}"
            niveles[sim] = nc.nivel_de(sim, v.get(clave, nc.FACTORES[sim][3]["Nominal"]))
        s.form_niveles = niveles
    return s.form_vals


def reiniciar() -> None:
    for clave in ("form_vals", "form_defaults", "form_store", "form_paso", "form_niveles"):
        st.session_state.pop(clave, None)


def _campo(titulo: str, icono: str, clave_exp: str, recomendado, clave_key: str):
    """Card shell for a step-1 field, with explanation underneath."""
    caja = st.container(border=True, key=f"ecq_{clave_key}")
    with caja:
        st.markdown(
            f'<div class="ec-card-h"><span class="ec-ic" aria-hidden="true">{icono}</span>'
            f'<div class="t"><b>{html(titulo)}</b></div></div>',
            unsafe_allow_html=True,
        )
    return caja


def _explicar(clave: str, recomendado):
    try:
        from modelo.explicaciones import explicar

        return explicar(clave, recomendado)
    except Exception:  # noqa: BLE001
        return None


def _nota(clave: str, recomendado, texto_extra: str = "") -> None:
    exp = _explicar(clave, recomendado)
    if exp:
        st.markdown(
            f'<div class="ec-q">{html(exp["que_es"])}</div>'
            f'<div class="ec-reco"><span class="ec-reco-ic" aria-hidden="true">lightbulb</span>'
            f'<span>{html(texto_extra or exp["porque"])}</span></div>',
            unsafe_allow_html=True,
        )
    elif texto_extra:
        st.caption(texto_extra)


def _paso_proyecto(v: dict) -> None:
    s = st.session_state
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with _campo("Nombre del proyecto", "badge", "proyecto:nombre", None, "nombre"):
            v["proyecto:nombre"] = st.text_input(
                "Nombre", value=v.get("proyecto:nombre") or "", placeholder="Ej.: Sistema de matrícula",
                key="fq_nombre", label_visibility="collapsed",
            )
            st.markdown('<div class="ec-q">Solo para identificar tu proyecto en los reportes.</div>',
                        unsafe_allow_html=True)

        with _campo("Tamaño del software", "code", "proyecto:Size", None, "size"):
            modo = st.segmented_control(
                "Unidad", ["Líneas de código", "KSLOC"], default=s.form_size_modo,
                key="fq_size_modo", label_visibility="collapsed",
            ) or s.form_size_modo
            s.form_size_modo = modo
            actual = v.get("proyecto:Size")
            if modo == "Líneas de código":
                lineas = st.number_input(
                    "Líneas de código", value=None if actual is None else float(actual) * 1000,
                    min_value=0.0, step=100.0, format="%g", placeholder="Ej.: 12000",
                    key="fq_lineas", label_visibility="collapsed",
                )
                v["proyecto:Size"] = None if not lineas else lineas / 1000
                if lineas:
                    st.markdown(f'<div class="ec-conv">= <b>{lineas / 1000:g}</b> KSLOC</div>',
                                unsafe_allow_html=True)
            else:
                v["proyecto:Size"] = st.number_input(
                    "KSLOC", value=actual, min_value=0.0, step=0.1, format="%g",
                    placeholder="Ej.: 12", key="fq_ksloc", label_visibility="collapsed",
                )
            _nota("proyecto:Size", None,
                  "Cuenta las líneas de código lógicas (sin comentarios ni líneas vacías) que tendrá "
                  "el sistema. Si aún no existe, estima comparando con un proyecto parecido.")

        with _campo("Duración prevista", "calendar_month", "proyecto:T", None, "t"):
            v["proyecto:T"] = st.number_input(
                "Meses", value=v.get("proyecto:T"), min_value=0.0, step=1.0, format="%g",
                placeholder="Opcional: déjalo vacío", key="fq_t", label_visibility="collapsed",
            ) or None
            _nota("proyecto:T", None)

    with c2:
        with _campo("Costo de una persona por mes (USD)", "payments", "proyecto:c_pm", 1027.03, "cpm"):
            modo = st.segmented_control(
                "Cómo", ["Desde mi tarifa por hora", "Directo en USD"], default=s.form_cpm_modo,
                key="fq_cpm_modo", label_visibility="collapsed",
            ) or s.form_cpm_modo
            s.form_cpm_modo = modo
            if modo == "Desde mi tarifa por hora":
                a, b = st.columns(2, gap="small")
                tarifa = a.number_input("Tarifa por hora (S/)", value=s.get("fq_tarifa_v", 25.0),
                                        min_value=0.0, step=1.0, format="%g", key="fq_tarifa")
                tc = b.number_input("Tipo de cambio (S/ por US$)", value=s.get("fq_tc_v", 3.70),
                                    min_value=0.01, step=0.01, format="%g", key="fq_tc")
                s.fq_tarifa_v, s.fq_tc_v = tarifa, tc
                v["proyecto:c_pm"] = round(tarifa * HORAS_MES / tc, 2) if tarifa and tc else None
                if v["proyecto:c_pm"]:
                    st.markdown(
                        f'<div class="ec-conv">S/ {tarifa:g} × {HORAS_MES} h ÷ {tc:g} = '
                        f'<b>US$ {v["proyecto:c_pm"]:,.2f}</b> por persona-mes</div>',
                        unsafe_allow_html=True,
                    )
            else:
                v["proyecto:c_pm"] = st.number_input(
                    "USD", value=v.get("proyecto:c_pm"), min_value=0.0, step=10.0, format="%g",
                    key="fq_cpm", label_visibility="collapsed",
                )
            _nota("proyecto:c_pm", 1027.03)

        with _campo("Personas que usarán agentes de IA", "group", "proyecto:n_u", 1.0, "nu"):
            v["proyecto:n_u"] = float(st.number_input(
                "Personas", value=int(v.get("proyecto:n_u") or 1), min_value=1, step=1,
                key="fq_nu", label_visibility="collapsed",
            ))
            _nota("proyecto:n_u", 1.0)

        with _campo("Fracción del trabajo que los agentes pueden hacer", "percent", "proyecto:f", 0.59, "f"):
            v["proyecto:f"] = st.slider(
                "f", min_value=0.40, max_value=0.80, value=float(v.get("proyecto:f") or 0.59), step=0.01,
                key="fq_f", label_visibility="collapsed",
                format="%.2f",
            )
            _nota("proyecto:f", 0.59)


def _sugerencia(clave: str, etiqueta: str, grupo: str, recomendado, fuente: str, tipo="numero"):
    return Sugerencia(clave=clave, grupo=grupo, etiqueta=etiqueta, motivo="", tipo=tipo,
                      actual=recomendado, recomendado=recomendado, fuente=fuente)


def _tarjetas(sugerencias, prefijo: str) -> None:
    store = st.session_state.form_store
    cols = st.columns(2, gap="small")
    for n, sug in enumerate(sugerencias):
        with cols[n % 2]:
            vistas._tarjeta(sug, f"{prefijo}_{n}", store, False)


def _valor_tarjeta(sug):
    store = st.session_state.form_store
    if store.get(f"{sug.clave}::mio") and sug.clave in store:
        return store[sug.clave]
    return sug.recomendado


def _agentes(v: dict):
    out = []
    for sim, (etiqueta, trio, fuente) in asistente.AGENTES.items():
        valor = tuple(float(x) for x in v.get(f"parametros_ia:{sim}", trio))
        if valor != tuple(float(x) for x in trio):
            fuente = "son los valores de la plantilla oficial, respaldados por su hoja «estudios»"
        out.append(_sugerencia(f"parametros_ia:{sim}", etiqueta, "Agentes de IA", valor, fuente, "trio"))
    return out


def _factores(v: dict):
    out = []
    for sim in _FACTORES:
        etiqueta, rec, fuente, _ = asistente.PROYECTO[sim]
        valor = v.get(f"proyecto:{sim}", rec)
        out.append(_sugerencia(f"proyecto:{sim}", etiqueta, "Factores COCOMO", float(valor), fuente))
    return out


def _paso_agentes(v: dict) -> None:
    st.markdown(
        '<div class="ec-q" style="margin-bottom:.4rem">Estos valores vienen de estudios publicados '
        "sobre agentes de IA en programación. Si no tienes datos propios, déjalos así: "
        "el cálculo prueba el mínimo, el esperado y el máximo.</div>",
        unsafe_allow_html=True,
    )
    _tarjetas(_agentes(v), "fa")


def _valores_factores() -> dict[str, float]:
    niveles = st.session_state.form_niveles
    return {sim: nc.FACTORES[sim][3][niveles[sim]] for sim in nc.FACTORES}


def _ajustados() -> list[str]:
    return [sim for sim, nivel in st.session_state.form_niveles.items() if nivel != "Nominal"]


def _paso_cocomo(v: dict) -> None:
    s = st.session_state
    valores = _valores_factores()
    efecto = nc.efecto_relativo(valores, v.get("proyecto:Size"))
    cambio = (efecto - 1) * 100
    ajustados = _ajustados()
    if abs(cambio) < 0.5:
        clase, texto = "ok", "Igual que un proyecto típico"
    elif cambio > 0:
        clase, texto = "bad", f"{cambio:+.0f} % más esfuerzo que un proyecto típico"
    else:
        clase, texto = "pos", f"{abs(cambio):.0f} % menos esfuerzo que un proyecto típico"

    cab, accion = st.columns([4, 1.2], vertical_alignment="center", gap="medium")
    with cab:
        st.markdown(
            f'<div class="ec-effort {clase}"><div class="g">×{efecto:.2f}</div><div>'
            f"<b>{html(texto)}</b><span>Elige el nivel que mejor describe tu proyecto. "
            f"«Nominal» es el promedio: si no estás seguro, déjalo así. "
            f"{len(ajustados)} de {len(nc.FACTORES)} factores ajustados.</span></div></div>",
            unsafe_allow_html=True,
        )
    with accion:
        if st.button("Todo típico", icon=":material/restart_alt:", width="stretch",
                     disabled=not ajustados, key="fq_reset_niveles"):
            for sim in nc.FACTORES:
                s.form_niveles[sim] = "Nominal"
                s.pop(f"fq_nivel_{sim}", None)
            st.rerun()

    conteo = {g: sum(1 for f in nc.FACTORES.values() if f[0] == g) for g in nc.GRUPOS}
    opciones = [f"{g} · {conteo[g]}" for g in nc.GRUPOS]
    elegido = st.segmented_control(
        "Grupo", opciones, default=opciones[0], key="fq_grupo", label_visibility="collapsed",
    ) or opciones[0]
    grupo = elegido.split(" · ")[0]

    simbolos = [sim for sim, f in nc.FACTORES.items() if f[0] == grupo]
    cols = st.columns(2, gap="small")
    for n, sim in enumerate(simbolos):
        _, nombre, que_mide, tabla = nc.FACTORES[sim]
        actual = s.form_niveles[sim]
        with cols[n % 2], st.container(border=True, key=f"ecq_f_{sim}"):
            valor = tabla[actual]
            nominal = tabla["Nominal"]
            if abs(valor - nominal) < 1e-9:
                chip = '<span class="ec-badge ok">Típico</span>'
            elif (valor > nominal):
                chip = '<span class="ec-badge need">▲ más esfuerzo</span>'
            else:
                chip = '<span class="ec-badge own">▼ menos esfuerzo</span>'
            st.markdown(
                f'<div class="ec-card-h"><span class="ec-ic" aria-hidden="true">tune</span>'
                f'<div class="t"><b>{html(nombre)}</b><span class="ec-q">{html(que_mide)}</span></div>'
                f"{chip}</div>",
                unsafe_allow_html=True,
            )
            nuevo = st.select_slider(
                nombre, options=list(tabla), value=actual, key=f"fq_nivel_{sim}",
                label_visibility="collapsed",
                format_func=lambda n, t=tabla: f"{n} ({t[n]:g})",
            )
            if nuevo != actual:
                s.form_niveles[sim] = nuevo
                st.rerun()


def _recolectar(v: dict) -> dict:
    valores = {k: val for k, val in v.items() if k.startswith("proyecto:") and k.split(":")[1] not in _FACTORES}
    for sug in _agentes(v):
        valores[sug.clave] = tuple(float(x) for x in _valor_tarjeta(sug))
    niveles = st.session_state.form_niveles
    for sim, valor in _valores_factores().items():
        if sim == "SCED":
            valores["proyecto:SCED_EM"] = valor
            valores["proyecto:SCED_pct"] = nc.SCED_PCT[niveles[sim]]
        else:
            valores[f"proyecto:{sim}"] = valor
    if not (valores.get("proyecto:nombre") or "").strip():
        valores["proyecto:nombre"] = "Proyecto sin nombre"
    return valores


def _faltantes(valores: dict) -> list[tuple[str, int]]:
    faltan = []
    if not valores.get("proyecto:Size"):
        faltan.append(("Tamaño del software", 0))
    if not valores.get("proyecto:c_pm"):
        faltan.append(("Costo de una persona por mes", 0))
    for clave, val in valores.items():
        if clave.startswith("parametros_ia:") and not val[0] <= val[1] <= val[2]:
            faltan.append((f"{asistente.AGENTES[clave.split(':')[1]][0]}: mín ≤ esperado ≤ máx", 1))
    return faltan


def _paso_revisar(v: dict, al_calcular) -> None:
    valores = _recolectar(v)
    faltan = _faltantes(valores)
    izq, der = st.columns([2, 1], gap="medium")
    with izq, st.container(border=True, key="ecq_resumen"):
        def fila(nombre, valor, paso):
            return (f'<div class="ec-rv"><span>{html(nombre)}</span><b>{html(valor)}</b>'
                    f'<i>paso {paso + 1}</i></div>')
        size = valores.get("proyecto:Size")
        filas = [
            fila("Proyecto", valores["proyecto:nombre"], 0),
            fila("Tamaño", f"{size:g} KSLOC" if size else "— falta", 0),
            fila("Costo persona-mes", f"US$ {valores['proyecto:c_pm']:,.2f}" if valores.get("proyecto:c_pm") else "— falta", 0),
            fila("Personas con agentes", f"{int(valores['proyecto:n_u'])}", 0),
            fila("Duración", f"{valores['proyecto:T']:g} meses" if valores.get("proyecto:T") else "la estima COCOMO", 0),
            fila("Fracción reducible (f)", f"{valores['proyecto:f']:.2f}", 0),
        ]
        propios = [s for s in _agentes(v) if st.session_state.form_store.get(f"{s.clave}::mio")]
        filas.append(fila("Parámetros de agentes", f"{9 - len(propios)} recomendados · {len(propios)} tuyos", 1))
        ajustados = _ajustados()
        efecto = nc.efecto_relativo(_valores_factores(), valores.get("proyecto:Size"))
        filas.append(fila(
            "Factores COCOMO",
            "todos típicos" if not ajustados else f"{len(ajustados)} ajustados · esfuerzo ×{efecto:.2f}",
            2,
        ))
        st.markdown('<div class="ec-sec2">Resumen de tus datos</div>' + "".join(filas), unsafe_allow_html=True)
    with der, st.container(border=True, key="ecq_calc"):
        listo = not faltan
        st.markdown(
            f'<div class="ec-prog">{vistas._anillo(8 - len(faltan), 8, "var(--ec-pos)" if listo else "var(--ec-warn)")}'
            f'<div><b>{"Todo listo" if listo else "Falta poco"}</b>'
            f'<span>{"Pulsa Calcular para ver el resultado." if listo else "Completa lo que falta:"}</span></div></div>',
            unsafe_allow_html=True,
        )
        for nombre, paso in faltan:
            if st.button(f"{nombre} → ir al paso {paso + 1}", key=f"fq_ir_{nombre}", width="stretch"):
                st.session_state.form_paso = paso
                st.rerun()
        if st.button("Calcular", type="primary", icon=":material/play_arrow:", width="stretch",
                     disabled=not listo, key="btn_form_calcular"):
            with st.spinner("Generando tu Excel y calculando…"):
                al_calcular(valores)
            st.rerun()
        st.caption("También podrás descargar el Excel generado con tus datos.")


def render(al_calcular) -> None:
    """Draw the wizard. ``al_calcular(valores)`` builds the workbook and calculates."""
    v = _estado()
    s = st.session_state
    paso = s.form_paso

    pasos_html = "".join(
        f'<span class="s {"on" if i == paso else ("done" if i < paso else "")}">'
        f'<span class="n">{"✓" if i < paso else i + 1}</span>{html(nombre)}</span>'
        + ("<i></i>" if i < len(PASOS) - 1 else "")
        for i, (nombre, _) in enumerate(PASOS)
    )
    st.markdown(
        f'<div class="ec-wiz"><div class="ec-wiz-t"><h2>Formulario guiado</h2>'
        f"<p>Paso {paso + 1} de {len(PASOS)} · {html(PASOS[paso][0])}. "
        "Cada dato trae un valor recomendado y te explicamos por qué.</p></div>"
        f'<div class="ec-steps3">{pasos_html}</div></div>',
        unsafe_allow_html=True,
    )

    with st.container(key="ecq_cuerpo"):
        if paso == 0:
            _paso_proyecto(v)
        elif paso == 1:
            _paso_agentes(v)
        elif paso == 2:
            _paso_cocomo(v)
        else:
            _paso_revisar(v, al_calcular)

    atras, _, sig = st.columns([1, 3, 1], vertical_alignment="center")
    with atras:
        if paso > 0 and st.button("Atrás", icon=":material/arrow_back:", width="stretch", key="fq_atras"):
            s.form_paso = paso - 1
            st.rerun()
        elif paso == 0 and st.button("Salir", icon=":material/close:", width="stretch", key="fq_salir"):
            s.modo = None
            st.rerun()
    with sig:
        if paso < len(PASOS) - 1 and st.button("Siguiente", type="primary", icon=":material/arrow_forward:",
                                               icon_position="right", width="stretch", key="fq_sig"):
            s.form_paso = paso + 1
            st.rerun()
