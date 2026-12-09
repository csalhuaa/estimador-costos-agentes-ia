"""Explicaciones en lenguaje sencillo para las tarjetas de datos faltantes.

Para cada dato que el asistente propone completar, ``explicar`` devuelve cuatro
textos pensados para alguien que no es experto:

* ``que_es``: qué significa la variable, en palabras de todos los días.
* ``porque``: por qué recomendamos ese valor (siempre empieza con «Te recomendamos »).
* ``consejo``: cómo obtener el valor propio.
* ``impacto``: cómo cambia el resultado si el valor sube.

Módulo puro: solo texto, sin lectura de archivos ni dependencias del cálculo.
"""

from __future__ import annotations

from math import isfinite

# --------------------------------------------------------------------------------
# Formato de valores
# --------------------------------------------------------------------------------


def _num(x: float, decimales: int = 2) -> str:
    """Número sin ceros sobrantes y con coma decimal (0,59; 1 027,03; 20)."""
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x):
        return str(x)
    texto = f"{x:,.{decimales}f}".replace(",", " ").replace(".", ",")
    if "," in texto:
        texto = texto.rstrip("0").rstrip(",")
    return texto or "0"


def _valor(x, tipo: str) -> str:
    """Un valor suelto según su tipo (pct, usd, meses, num, txt)."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return str(x)
    if tipo == "pct":
        return f"{_num(x)} ({_num(x * 100, 1)} %)"
    if tipo == "pct100":
        return f"{_num(x)} %"
    if tipo == "usd":
        return f"US$ {_num(x)}"
    if tipo == "meses":
        return f"{_num(x)} meses"
    return _num(x)


def _formatear(recomendado, tipo: str) -> str:
    """Valor recomendado listo para la frase; tupla -> «entre X y Y, con Z esperado»."""
    if isinstance(recomendado, (tuple, list)):
        v = list(recomendado)
        if all(isinstance(i, str) for i in v):
            return ", ".join(v)
        if len(v) == 3:
            mn, esp, mx = (_valor(i, tipo) for i in v)
            if mn == mx:
                return mn
            return f"entre {mn} y {mx}, con {esp} esperado"
        if len(v) == 2:
            return f"entre {_valor(v[0], tipo)} y {_valor(v[1], tipo)}"
        return ", ".join(_valor(i, tipo) for i in v)
    return _valor(recomendado, tipo)


# --------------------------------------------------------------------------------
# Catálogo
# --------------------------------------------------------------------------------

_SIN_GENERICO = "que lo ingreses tú, porque solo tú conoces este dato de tu proyecto."

_NOMINAL = (
    "es el nivel nominal de COCOMO II.2000: promedio, sin ajustes. "
    "Es un buen punto de partida si aún no conoces el detalle."
)


def _e(que_es, razon, consejo, impacto, tipo="num", sin=None):
    return {
        "que_es": que_es,
        "razon": razon,
        "consejo": consejo,
        "impacto": impacto,
        "tipo": tipo,
        "sin": sin,
    }


_SUBE_COSTO = "Si sube, aumenta el esfuerzo y el costo estimado"
_SUBE_COSTO_IA = "Si sube, aumenta el costo de usar agentes"

EXPLICACIONES: dict[str, dict] = {
    # --- proyecto ---
    "proyecto:nombre": _e(
        "Cómo se llamará tu proyecto en los reportes.",
        "usamos el nombre de tu archivo para que lo reconozcas fácil en los resultados.",
        "Escribe el nombre con el que tu equipo conoce el proyecto.",
        "No cambia el costo; solo identifica el reporte",
        "txt",
    ),
    "proyecto:moneda": _e(
        "La moneda en la que están todos tus montos.",
        "el modelo trabaja solo en dólares (USD); con otra moneda los resultados saldrían mal.",
        "Si tus montos están en soles, conviértelos a dólares en tu Excel antes de cargarlos.",
        "No cambia el cálculo; asegura que los montos estén en dólares",
        "txt",
    ),
    "proyecto:Size": _e(
        "El tamaño del software en KSLOC (miles de líneas de código): 10 KSLOC son 10 000 líneas.",
        "es el tamaño supuesto en tu presupuesto inicial, así ambos cálculos son comparables.",
        "Estima las líneas de código de un proyecto parecido y divídelas entre 1 000.",
        "Si sube, aumentan el costo del proyecto y el ahorro posible",
        "num",
        "que lo ingreses tú: es el dato que más pesa en el costo y solo tú conoces el alcance.",
    ),
    "proyecto:SCED_EM": _e(
        "Cuánto encarece acortar el plazo respecto al ideal; 1 significa plazo normal.",
        "1 es el valor nominal: no comprimes ni estiras el cronograma.",
        "Si tu plazo es más corto que el que estima COCOMO, súbelo según su tabla; si no, déjalo en 1.",
        _SUBE_COSTO,
    ),
    "proyecto:SCED_pct": _e(
        "Qué porcentaje del plazo ideal te dan: 100 % es plazo normal, 80 % es un 20 % más corto.",
        "100 % es el plazo nominal, sin presión extra de calendario.",
        "Divide el plazo que te dan entre el plazo que estima COCOMO y multiplica por 100.",
        "Si sube, se alarga el plazo estimado",
        "pct100",
    ),
    "proyecto:c_pm": _e(
        "Lo que le cuesta a tu organización una persona trabajando un mes completo (sueldo y cargas).",
        "usamos la tarifa de referencia del equipo: S/ 25 por hora × 152 horas al mes ÷ tipo de cambio 3,70.",
        "Toma el costo mensual total de una persona (sueldo más beneficios) y pásalo a dólares.",
        "Si sube, aumentan el costo base y el ahorro en dólares",
        "usd",
    ),
    "proyecto:f": _e(
        "La parte del esfuerzo del proyecto en la que los agentes de IA pueden ayudar (programar, probar, documentar).",
        "es el centro del rango 0,55 a 0,61 que da el manual de COCOMO II para el esfuerzo que se puede reducir.",
        "Estima qué porcentaje del trabajo de tu equipo es programar, probar y documentar.",
        "Si sube, aumenta el ahorro posible con agentes",
        "pct",
    ),
    "proyecto:T": _e(
        "Cuántos meses durará tu proyecto; sirve para calcular licencias y el tiempo de recuperación.",
        "es la duración que esperas para tu proyecto; con ella calculamos el costo de licencias.",
        "Si tu cronograma ya está definido, escribe sus meses; si no, déjalo vacío.",
        "Si sube, aumenta el costo de licencias de los agentes",
        "meses",
        "dejarlo vacío: así usamos la duración que COCOMO estima según el tamaño y los factores.",
    ),
    "proyecto:n_u": _e(
        "Cuántas personas de tu equipo usarán agentes de IA.",
        "es el mínimo posible, una persona, y te da un escenario prudente para empezar.",
        "Cuenta a las personas que de verdad usarán el agente de código cada semana.",
        "Si sube, aumenta el costo de usar agentes (licencias y capacitación)",
    ),
    # --- parametros_ia ---
    "parametros_ia:r": _e(
        "Qué parte del esfuerzo delegable se ahorra al usar agentes de IA: 0,2 significa 20 % menos horas.",
        "resume la literatura: el mínimo viene de Becker 2025 (si fue peor, se toma 0), el esperado es la mediana de 4 estudios y el máximo viene de Peng 2023.",
        "Mide cuánto tardas en tareas parecidas con y sin agente, o usa los estudios de tu hoja «estudios».",
        "Si sube, aumenta el ahorro",
        "pct",
    ),
    "parametros_ia:rho_rev": _e(
        "Tiempo extra que pasas revisando lo que escribe la IA, por cada hora delegada (0,1 son unos 6 minutos).",
        "Becker 2025 midió que revisar la salida de la IA toma cerca de 9 % del tiempo; el rango cubre casos más exigentes.",
        "Anota cuánto tardas revisando lo que genera el agente y divídelo entre las horas que le delegaste.",
        _SUBE_COSTO_IA,
        "pct",
    ),
    "parametros_ia:rho_retr": _e(
        "Tiempo extra para rehacer lo que la IA no resolvió bien, por cada hora delegada.",
        "Ogenrwot 2026 y Vukovic 2026 reportan retrabajo en una escala parecida a la de la revisión, por eso usamos valores similares.",
        "Cuenta las horas que gastas rehaciendo salidas del agente y divídelas entre las horas delegadas.",
        _SUBE_COSTO_IA,
        "pct",
    ),
    "parametros_ia:c_api_h": _e(
        "Lo que pagas al proveedor de IA por el uso (API) en cada hora de trabajo que le delegas.",
        "con una suscripción fija no hay cobro por uso; el máximo sale del mayor gasto por uso de los estudios E05, E06 y E09.",
        "Revisa la factura de uso de tu proveedor de IA y divide el gasto entre las horas delegadas.",
        _SUBE_COSTO_IA,
        "usd",
    ),
    "parametros_ia:delta": _e(
        "Defectos (errores) extra que el código con IA podría traer por cada hora delegada.",
        "Cotroneo 2025 halló defectos similares o menores que en código humano; dejamos un margen pequeño por prudencia.",
        "Compara en tu historial de errores el código con y sin agente, por hora trabajada.",
        _SUBE_COSTO_IA,
    ),
    "parametros_ia:h_def": _e(
        "Cuántas horas toma corregir un defecto o error que dejó el agente.",
        "no hay un dato publicado; es un supuesto moderado y por eso lo probamos con un rango para ver su efecto.",
        "Mira en tu tablero de errores cuánto demora en promedio arreglar uno.",
        _SUBE_COSTO_IA,
        "horas",
    ),
    "parametros_ia:p_lic": _e(
        "Lo que cuesta al mes la licencia de la herramienta de IA para una persona.",
        "el plan individual de un agente de código cuesta cerca de US$ 20 al mes; sería 0 si ya la tienes incluida.",
        "Mira el precio mensual del plan que contratarías o pregunta a TI si ya hay licencias.",
        _SUBE_COSTO_IA,
        "usd",
    ),
    "parametros_ia:h_cap": _e(
        "Horas que cada persona dedica a aprender a usar la herramienta de IA.",
        "es un supuesto conservador: una inducción breve basta para empezar, y el máximo cubre una capacitación más completa.",
        "Pregunta cuánto durará la inducción o el curso y suma el tiempo de práctica.",
        _SUBE_COSTO_IA,
        "horas",
    ),
    "parametros_ia:h_int": _e(
        "Horas totales para dejar la herramienta lista: configurar repositorio, permisos y flujo de trabajo.",
        "es un supuesto conservador: configurar el repositorio y el flujo toma pocas horas, y el máximo cubre entornos más complejos.",
        "Pide a quien administra tus repositorios una estimación de horas de configuración.",
        _SUBE_COSTO_IA,
        "horas",
    ),
    # --- estudios ---
    "estudios:A": _e(
        "El código corto que identifica cada estudio de la literatura, por ejemplo E05.",
        "es un código único que generamos para que ningún estudio repita identificador.",
        "Usa el código que prefieras, pero que no se repita en la hoja de estudios.",
        "No cambia el resultado; solo identifica el estudio",
        "txt",
    ),
    "estudios:M": _e(
        "Si el estudio cumple tus criterios para respaldar r: Si, No o Por revisar.",
        "«Por revisar» es lo más seguro: el estudio no entra al cálculo de r hasta que lo confirmes.",
        "Lee el estudio y marca Si solo si es comparable con tu caso (agentes de código, medición real).",
        "Si lo cambias a Si, el estudio entra al rango de r",
        "txt",
    ),
    "estudios:L": _e(
        "El r equivalente: la reducción de esfuerzo que reportó el estudio, entre 0 y 1 (0,25 = 25 %).",
        "convertimos el porcentaje que escribiste a decimal, que es lo que usa el modelo.",
        "Si el estudio da un porcentaje de ahorro de tiempo, divídelo entre 100.",
        "Si sube, sube el rango de r y con él el ahorro",
        "pct",
        "dejarlo vacío: así el estudio no influye en r hasta que tengas el dato.",
    ),
    # --- caso / estructura ---
    "caso:omitir": _e(
        "Los datos reales de un proyecto ya hecho (presupuesto y sprints), usados para validar la estimación.",
        "calculamos solo la estimación y dejamos fuera la validación con datos reales, que tiene problemas.",
        "Si tienes presupuesto y costos por sprint, corrígelos en tu libro y vuelve a cargarlo.",
        "No cambia la estimación; solo quita la comparación con datos reales",
        "omitir",
    ),
    "estructura:hojas": _e(
        "Las pestañas del libro de Excel que el modelo necesita para funcionar.",
        "sin ellas el modelo no encuentra sus datos; las crearemos con el formato de la plantilla.",
        "Descarga la plantilla oficial y copia tus datos a cada hoja.",
        "No cambia números, pero sin estas hojas no se puede calcular",
        "hojas",
    ),
}

_DESC_SF = {
    "PREC": "Qué tan familiar es este tipo de proyecto para tu equipo.",
    "FLEX": "Cuánta flexibilidad hay para cumplir requisitos y procesos.",
    "RESL": "Cuánto de la arquitectura y los riesgos se resolvió antes de programar.",
    "TEAM": "Qué tan bien se entienden y colaboran los interesados y el equipo.",
    "PMAT": "Qué tan maduros y ordenados son los procesos de tu organización.",
}

_DESC_EM = {
    "RELY": "Qué tan grave sería que el software falle.",
    "DATA": "Qué tan grande es la base de datos frente al programa.",
    "CPLX": "Qué tan compleja es la lógica y los cálculos del software.",
    "RUSE": "Cuánto se diseña el código para reutilizarlo en otros proyectos.",
    "DOCU": "Cuánta documentación exige el proyecto.",
    "TIME": "Qué parte del tiempo de procesamiento disponible usará el programa.",
    "STOR": "Qué parte de la memoria disponible usará el programa.",
    "PVOL": "Qué tan seguido cambia la plataforma (sistema, nube, librerías).",
    "ACAP": "Qué tan capaces son los analistas del equipo.",
    "PCAP": "Qué tan capaces son los programadores del equipo.",
    "PCON": "Qué tan estable es el equipo (poca rotación de personal).",
    "APEX": "Cuánta experiencia tiene el equipo en este tipo de aplicación.",
    "PLEX": "Cuánta experiencia tiene el equipo con la plataforma técnica.",
    "LTEX": "Cuánta experiencia tiene el equipo con el lenguaje y las herramientas.",
    "TOOL": "Qué tan buenas son las herramientas de desarrollo que usan.",
    "SITE": "Qué tan dispersos están los equipos y qué tan bien se comunican.",
}

for _sf, _d in _DESC_SF.items():
    EXPLICACIONES[f"proyecto:{_sf}"] = _e(
        f"{_d} Es un factor de escala de COCOMO.",
        _NOMINAL,
        f"Compara tu proyecto con la tabla de {_sf} de COCOMO II; si dudas, deja el valor promedio.",
        "Si sube, aumenta el esfuerzo y el costo (más es peor)",
    )
for _em, _d in _DESC_EM.items():
    EXPLICACIONES[f"proyecto:{_em}"] = _e(
        f"{_d} Es un multiplicador: 1 = promedio.",
        _NOMINAL,
        f"Elige en la tabla de {_em} de COCOMO II el nivel que describe a tu equipo; si dudas, deja 1.",
        _SUBE_COSTO,
    )

_GENERICA = _e(
    "Un dato que necesita el modelo para calcular tu estimación.",
    "es el valor más prudente que conocemos para este dato.",
    "Revisa los documentos de tu proyecto o consulta a tu equipo para obtener tu propio valor.",
    "Si sube, puede cambiar el costo estimado",
)

# --------------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------------


def _porque(e: dict, recomendado) -> str:
    tipo = e["tipo"]
    if tipo == "omitir":
        if recomendado:
            return f"Te recomendamos omitir esta parte: {e['razon']}"
        return f"Te recomendamos revisarla antes de usarla: {e['razon']}"
    if recomendado is None or (isinstance(recomendado, (tuple, list)) and not recomendado):
        sin = e["sin"] or _SIN_GENERICO
        return f"Te recomendamos {sin}"
    if tipo == "hojas":
        return f"Te recomendamos agregar las hojas faltantes ({_formatear(recomendado, tipo)}): {e['razon']}"
    valor = _formatear(recomendado, tipo)
    if isinstance(recomendado, (tuple, list)) and len(recomendado) == 3:
        return f"Te recomendamos usar {valor}: {e['razon']}"
    return f"Te recomendamos {valor}: {e['razon']}"


def explicar(clave: str, recomendado=None) -> dict:
    """Explica una variable en lenguaje sencillo.

    ``clave`` tiene la forma ``grupo:símbolo`` (``proyecto:c_pm``,
    ``parametros_ia:r``, ``estudios:M9``, ``caso:omitir``...). Las claves de
    estudios con número de fila (``estudios:M9``) se resuelven por su columna.
    Nunca lanza: una clave desconocida recibe un texto genérico.
    """
    try:
        clave = str(clave)
        e = EXPLICACIONES.get(clave)
        if e is None and clave.startswith("estudios:") and len(clave) > 9:
            e = EXPLICACIONES.get(f"estudios:{clave[9].upper()}")
        e = e or _GENERICA
        return {
            "que_es": e["que_es"],
            "porque": _porque(e, recomendado),
            "consejo": e["consejo"],
            "impacto": e["impacto"],
        }
    except Exception:  # noqa: BLE001 -- el texto de ayuda nunca debe romper la interfaz
        g = _GENERICA
        return {
            "que_es": g["que_es"],
            "porque": f"Te recomendamos {_SIN_GENERICO}",
            "consejo": g["consejo"],
            "impacto": g["impacto"],
        }
