"""Plain-language interpretation of a result: why it pays off (or not).

Pure and deterministic: it only reads ``Resultados`` and turns the model's own
quantities (F7, F17–F31) into short sentences a non-expert can follow. It never
recalculates the decision; it explains the one the model already made.
"""

from __future__ import annotations

from dataclasses import dataclass, field

_ETIQUETAS = {
    "r": "la reducción de esfuerzo que logran los agentes (r)",
    "rho_rev": "las horas extra de revisión",
    "rho_retr": "las horas extra de retrabajo",
    "c_api_h": "el costo de API por hora",
    "delta": "los defectos extra",
    "h_def": "las horas para corregir cada defecto",
    "p_lic": "el precio de la licencia",
    "h_cap": "las horas de capacitación",
    "h_int": "las horas de integración",
    "size_ksloc": "el tamaño del software",
    "c_pm": "el costo por persona-mes",
    "f": "la parte del trabajo que se puede delegar (f)",
    "n_u": "el número de personas con agentes",
}


@dataclass(frozen=True)
class Paso:
    titulo: str
    cifra: str
    texto: str
    tono: str  # "pos" | "neg" | "neutro"


@dataclass(frozen=True)
class Interpretacion:
    conviene: bool
    titular: str
    resumen: str
    pasos: tuple[Paso, ...]
    cambiaria: tuple[str, ...]
    recomendaciones: tuple[str, ...]
    ganas: float
    cuesta: float
    componentes_costo: tuple[tuple[str, float], ...] = field(default=())


def _usd(valor: float, signo: bool = False, decimales: int = 0) -> str:
    texto = f"US$ {abs(valor):,.{decimales}f}".replace(",", " ").replace(".", ",")
    if valor < 0:
        return f"−{texto}"
    return f"+{texto}" if signo and valor > 0 else texto


def _pct(valor: float, decimales: int = 0) -> str:
    return f"{valor * 100:.{decimales}f} %".replace(".", ",")


def _horas(valor: float) -> str:
    return f"{valor:,.0f}".replace(",", " ") + " h"


def _meses(valor: float) -> str:
    if valor < 1:
        dias = valor * 30
        return "menos de un día" if dias < 1 else f"{dias:.0f} días".replace(".", ",")
    return f"{valor:.1f} meses".replace(".", ",")


def _puntos(margen: float) -> str:
    valor = abs(margen) * 100
    return (f"{valor:.1f}" if valor < 1 else f"{valor:.0f}").replace(".", ",") + " puntos"


def interpretar(res, asistidos: int = 0) -> Interpretacion:
    """Build the explanation for the expected scenario of ``res``."""
    base = res.base
    p = res.entradas.proyecto
    d = res.decision
    esc = {e.nombre: e for e in d.escenarios}
    e = esc["esperado"]
    r_val, k, ec = e.valores, e.costos, e.resultado
    conviene = d.veredicto == "conviene"

    horas_ahorradas = base.H_trad * r_val.r
    horas_delegadas_restantes = base.H_trad * (1 - r_val.r)
    uso = ec.C_adop - k.C_fijo
    componentes = (
        ("Licencias", k.C_lic),
        ("Capacitación", k.C_cap),
        ("Integración", k.C_int),
        ("Uso del agente (revisión, retrabajo, API y defectos)", uso),
    )
    mayor_nombre, mayor_valor = max(componentes, key=lambda x: x[1])
    mayor_texto = {
        "Licencias": "las licencias",
        "Capacitación": "la capacitación",
        "Integración": "la integración",
    }.get(mayor_nombre, "el uso del agente (revisar y corregir lo que hace la IA)")
    personas = f"{p.n_u} persona" + ("s" if p.n_u != 1 else "")
    rbc_txt = f"{ec.rbc:.2f}".replace(".", ",") if ec.rbc is not None else ""
    neto = ec.ahorro_neto

    # Headline -------------------------------------------------------------------
    if conviene:
        titular = "Sí conviene: los agentes te ahorran más de lo que cuestan"
        resumen = (
            f"En el escenario esperado, los agentes ahorran {_usd(ec.ahorro_bruto)} en horas de trabajo "
            f"y usarlos cuesta {_usd(ec.C_adop)}. Te quedan {_usd(neto)} a favor "
            f"({_pct(neto / base.C_trad, 1)} del costo del proyecto)."
        )
    else:
        titular = "No conviene: usar agentes cuesta más de lo que te ahorra"
        resumen = (
            f"En el escenario esperado, los agentes ahorran {_usd(ec.ahorro_bruto)} en horas de trabajo, "
            f"pero usarlos cuesta {_usd(ec.C_adop)}. Pierdes {_usd(abs(neto))} "
            f"({_pct(abs(neto) / base.C_trad, 1)} del costo del proyecto)."
        )

    # Story in four steps -----------------------------------------------------------
    pasos = [
        Paso(
            "1 · Lo que ganas",
            _usd(ec.ahorro_bruto),
            f"Del trabajo total, el {_pct(p.f)} se puede delegar a los agentes ({_horas(base.H_trad)}). "
            f"Se espera que lo hagan un {_pct(r_val.r)} más rápido: ahorras unas "
            f"{_horas(horas_ahorradas)}, que a {_usd(base.t_h, decimales=2)} la hora valen {_usd(ec.ahorro_bruto)}.",
            "pos",
        ),
        Paso(
            "2 · Lo que cuesta usarlos",
            _usd(ec.C_adop),
            f"{_usd(k.C_fijo)} fijos (licencias para {personas} durante {_meses(base.T)}, "
            f"capacitación e integración) y {_usd(uso)} por uso: revisar, corregir y pagar la API "
            f"cuesta {_usd(k.u, decimales=2)} por cada una de las {_horas(horas_delegadas_restantes)} que siguen "
            f"pasando por los agentes. Lo que más pesa: {mayor_texto}.",
            "neg",
        ),
        Paso(
            "3 · El balance",
            _usd(neto, signo=True),
            (
                f"Ganas más de lo que gastas: por cada US$ 1 que inviertes en agentes recuperas "
                f"US$ {rbc_txt}"
                + (
                    f"; el gasto se recupera a los {_meses(ec.recuperacion_meses)} del proyecto."
                    if ec.recuperacion_meses
                    else "."
                )
                if conviene and ec.rbc
                else (
                    f"Gastas más de lo que ganas: por cada US$ 1 que inviertes en agentes solo vuelven "
                    f"US$ {rbc_txt}."
                    if ec.rbc is not None
                    else "No hay costo de adopción, así que todo el ahorro queda a favor."
                )
            ),
            "pos" if conviene else "neg",
        ),
        Paso(
            "4 · El punto de equilibrio",
            "Inalcanzable" if ec.r_estrella > 1 else f"{_pct(ec.r_estrella)} mínimo",
            (
                "Ni aunque los agentes hicieran todo el trabajo delegable al instante se compensarían "
                "sus costos fijos y de uso: el costo de adoptarlos es demasiado alto para este proyecto."
            )
            if ec.r_estrella > 1
            else
            (
                f"Para no perder dinero, los agentes deben hacer el trabajo delegable al menos un "
                f"{_pct(ec.r_estrella)} más rápido. La evidencia indica {_pct(r_val.r)}, "
                + (
                    f"es decir {_puntos(ec.margen)} por encima."
                    if ec.margen >= 0
                    else f"es decir {_puntos(ec.margen)} por debajo."
                )
            ),
            "pos" if ec.margen >= 0 else "neg",
        ),
    ]

    # How sure is it? -----------------------------------------------------------
    pes, opt = esc["pesimista"].resultado.ahorro_neto, esc["optimista"].resultado.ahorro_neto
    coinciden = sum((x.resultado.ahorro_neto > 0.005) == conviene for x in d.escenarios)
    if d.robusta and conviene:
        seguridad = (
            f"Los tres escenarios coinciden: aun en el peor caso el balance es {_usd(pes, signo=True)} "
            f"y en el mejor {_usd(opt, signo=True)}."
        )
    elif d.robusta:
        seguridad = (
            f"Los tres escenarios coinciden: el balance va de {_usd(pes, signo=True)} (pesimista) "
            f"a {_usd(opt, signo=True)} (optimista); ni en el mejor caso conviene."
        )
    else:
        seguridad = (
            f"Solo {coinciden} de 3 escenarios coinciden: en el peor caso el balance es "
            f"{_usd(pes, signo=True)} y en el mejor {_usd(opt, signo=True)}. La decisión depende de "
            "qué tan buenos resulten los agentes en tu equipo."
        )
    pasos.append(Paso("5 · ¿Qué tan seguro es?", f"{coinciden} de 3 escenarios", seguridad,
                      "pos" if d.robusta else "neutro"))

    # What would change the decision ------------------------------------------------
    cambiaria = []
    delegable = "del tiempo del trabajo delegable"
    if conviene:
        cambiaria.append(
            f"Dejaría de convenir si los agentes ahorran menos del {_pct(ec.r_estrella)} {delegable} "
            f"(hoy se espera {_pct(r_val.r)})."
        )
        cambiaria.append(
            f"También si el costo de usarlos sube de {_usd(ec.C_adop)} a más de {_usd(ec.ahorro_bruto)}."
        )
    else:
        if ec.r_estrella > 1:
            cambiaria.append(
                "Mejorar la velocidad de los agentes no alcanza: hay que bajar sus costos "
                "(licencias, capacitación o revisión) o aplicarlos a un proyecto más grande."
            )
        else:
            cambiaria.append(
                f"Convendría si los agentes lograran ahorrar más del {_pct(ec.r_estrella)} {delegable} "
                f"(hoy se espera {_pct(r_val.r)})."
            )
        ejemplo = (
            f"por ejemplo, reduciendo {mayor_texto} en unos {_usd(abs(neto))}."
            if mayor_valor >= abs(neto)
            else f"es decir, reduciendo los costos en unos {_usd(abs(neto))}."
        )
        cambiaria.append(
            f"O si el costo de usarlos bajara de {_usd(ec.C_adop)} a menos de {_usd(ec.ahorro_bruto)}: {ejemplo}"
        )
    if d.sensibilidad:
        top = d.sensibilidad[0]
        lo, hi = sorted((top.efecto_bajo, top.efecto_alto))
        nombre = _ETIQUETAS.get(top.parametro, top.parametro)
        gira = (neto + lo) * (neto + hi) < 0 or (neto > 0) != (neto + lo > 0) or (neto > 0) != (neto + hi > 0)
        cambiaria.append(
            f"El dato que más pesa es {nombre}: si varía ±{d.x_pct:.0f} %, el balance se mueve entre "
            f"{_usd(neto + lo, signo=True)} y {_usd(neto + hi, signo=True)}"
            + (" — basta eso para cambiar la decisión." if gira else ".")
        )

    # What we recommend -----------------------------------------------------------
    rec = []
    if conviene and d.robusta:
        rec.append("Adelante: conviene incluso con supuestos pesimistas. Empieza con el equipo completo.")
    elif conviene:
        rec.append("Haz primero un piloto de 2 a 4 semanas y mide cuánto tiempo ahorran de verdad los agentes.")
    elif not conviene and not d.robusta:
        rec.append("No lo descartes aún: con mejores resultados sí conviene. Prueba un piloto pequeño y mide el ahorro real.")
    else:
        rec.append("Con estos datos no conviene. Úsalos solo en tareas repetitivas o espera mejores precios.")
    if mayor_nombre.startswith("Uso") and uso > 0:
        rec.append("El mayor costo es revisar y corregir lo que hace la IA: define buenas prácticas de revisión y pruebas automáticas.")
    elif mayor_nombre == "Licencias":
        rec.append("El mayor costo son las licencias: dalas solo a quienes programan o busca un plan más económico.")
    elif mayor_nombre == "Capacitación":
        rec.append("La capacitación pesa mucho: aprovecha tutoriales gratuitos o capacita a un referente que enseñe al resto.")
    if p.size_ksloc < 2:
        rec.append("Tu proyecto es pequeño: los costos fijos pesan más. En proyectos grandes el ahorro crece.")
    if asistidos:
        rec.append(f"Calculamos con {asistidos} valor(es) recomendados: reemplázalos por datos tuyos para mayor precisión.")

    return Interpretacion(
        conviene=conviene,
        titular=titular,
        resumen=resumen,
        pasos=tuple(pasos),
        cambiaria=tuple(cambiaria),
        recomendaciones=tuple(rec),
        ganas=ec.ahorro_bruto,
        cuesta=ec.C_adop,
        componentes_costo=componentes,
    )
