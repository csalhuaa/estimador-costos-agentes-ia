"""Asistente de datos faltantes para el libro de entradas (M0+).

En lugar de rechazar un libro incompleto, el asistente:

1. ``diagnosticar`` detecta datos vacíos, filas u hojas faltantes, valores no
   numéricos o fuera de rango y rangos desordenados, y propone para cada uno un
   valor recomendado con su fuente.
2. El usuario revisa, edita y confirma esos valores en la interfaz.
3. ``completar`` escribe los valores confirmados en una COPIA del libro; luego el
   cálculo normal (``pipeline.ejecutar``) valida esa copia con las reglas de M0.

El libro original nunca se modifica. Todo parámetro de agentes completado por el
asistente queda marcado como ``Supuesto declarado`` con su justificación, así la
evidencia sigue siendo trazable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil, isfinite
from pathlib import Path
from statistics import median
import tempfile
from datetime import date

from openpyxl import load_workbook

from .carga import HOJAS, PARAMETROS, cargar_entradas
from .constantes import NOMBRES_EM, constantes_predeterminadas
from .errores import ErrorDeEntrada, Problema

# --------------------------------------------------------------------------------
# Catálogo de recomendaciones
# --------------------------------------------------------------------------------

_SF = constantes_predeterminadas().sf_nominal

#: símbolo -> (etiqueta, valor recomendado, fuente, regla)
#: regla: "pos" (> 0), "f" (0 < f < 1), "entero" (entero ≥ 1), "opcional" (> 0 o vacío)
PROYECTO: dict[str, tuple[str, object, str, str]] = {
    "nombre": ("Nombre del proyecto", None, "Nombre del archivo", "texto"),
    "moneda": ("Moneda", "USD", "El modelo trabaja solo en USD", "texto"),
    "Size": ("Tamaño del software (KSLOC)", None, "Dato propio del proyecto", "pos"),
    **{
        sf: (f"Factor de escala {sf}", v, "Nivel nominal COCOMO II.2000", "pos")
        for sf, v in _SF.items()
    },
    **{
        em: (f"Multiplicador {em}", 1.0, "Nivel nominal COCOMO II.2000", "pos")
        for em in NOMBRES_EM
    },
    "SCED_EM": ("Multiplicador de plazo", 1.0, "Nominal: sin compresión", "pos"),
    "SCED_pct": ("Compresión de plazo (%)", 100.0, "Nominal: 100 %", "pos"),
    "c_pm": (
        "Costo por persona-mes (USD)",
        1027.03,
        "S/ 25/h × 152 h ÷ TC 3,70 (tarifa de referencia del equipo)",
        "pos",
    ),
    "f": (
        "Fracción de esfuerzo reducible",
        0.59,
        "Centro del rango 0,55–0,61 del manual COCOMO II",
        "f",
    ),
    "T": (
        "Duración prevista (meses)",
        None,
        "Vacío: se usa la duración estimada por COCOMO",
        "opcional",
    ),
    "n_u": ("Personas que usarán agentes", 1.0, "Mínimo: una persona", "entero"),
}

#: símbolo -> (etiqueta, (mín, esperado, máx), fuente)
AGENTES: dict[str, tuple[str, tuple[float, float, float], str]] = {
    "r": (
        "Reducción de esfuerzo (r)",
        (0.0, 0.21, 0.56),
        "Becker 2025 (mín, r<0 → 0), mediana de 4 estudios (0,21), Peng 2023 (máx)",
    ),
    "rho_rev": (
        "Revisión extra por hora delegada",
        (0.05, 0.11, 0.20),
        "Becker 2025: revisar la salida de la IA ≈ 9 % del tiempo",
    ),
    "rho_retr": (
        "Retrabajo extra por hora delegada",
        (0.05, 0.10, 0.20),
        "Ogenrwot 2026, Vukovic 2026 (misma escala que revisión)",
    ),
    "c_api_h": (
        "Costo de API por hora delegada (USD)",
        (0.0, 0.0, 7.94),
        "Suscripción sin cobro por uso; máx. pago por uso (E05, E06, E09)",
    ),
    "delta": (
        "Defectos extra por hora delegada",
        (0.0, 0.02, 0.05),
        "Cotroneo 2025 (defectos similares o menores que humano)",
    ),
    "h_def": (
        "Horas para corregir un defecto",
        (1.0, 2.0, 4.0),
        "Supuesto con sensibilidad (sin dato publicado)",
    ),
    "p_lic": (
        "Licencia por usuario al mes (USD)",
        (0.0, 20.0, 20.0),
        "Plan individual de agente de código: USD 20/mes",
    ),
    "h_cap": (
        "Horas de capacitación por persona",
        (0.0, 2.0, 8.0),
        "Supuesto conservador: inducción breve a la herramienta",
    ),
    "h_int": (
        "Horas de integración (total)",
        (0.0, 4.0, 16.0),
        "Supuesto conservador: configurar repositorio y flujo",
    ),
}

ORIGENES = ("Estudio", "Supuesto declarado")
_HOJAS_CASO = ("presupuesto_inicial", "costo_real_sprint")
_HOJAS_INFORMATIVAS = ("LEEME", "verificacion", "rangos", "constantes", "estudios")


# --------------------------------------------------------------------------------
# Contratos
# --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Sugerencia:
    """Un dato que el asistente propone completar o corregir.

    ``tipo``: ``numero`` | ``texto`` | ``trio`` | ``accion``.
    ``recomendado``: valor propuesto (``None`` = el usuario debe escribirlo, salvo
    en campos opcionales donde significa «dejar vacío»).
    """

    clave: str
    grupo: str
    etiqueta: str
    motivo: str
    tipo: str
    actual: object
    recomendado: object
    fuente: str
    requiere_usuario: bool = False
    extra: dict = field(default_factory=dict, compare=False)


@dataclass(frozen=True)
class Diagnostico:
    sugerencias: tuple[Sugerencia, ...]
    pendientes: tuple[Problema, ...]

    @property
    def completo(self) -> bool:
        """True cuando el libro puede calcularse tal cual."""
        return not self.sugerencias and not self.pendientes


# --------------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------------


def _numero(valor) -> tuple[str, float | None]:
    """Devuelve ('vacio'|'invalido'|'ok', número)."""
    if valor is None or (isinstance(valor, str) and valor.strip() == ""):
        return "vacio", None
    if isinstance(valor, (bool, date)):
        return "invalido", None
    try:
        numero = float(str(valor).strip().replace(",", "."))
    except (TypeError, ValueError, OverflowError):
        return "invalido", None
    return ("ok", numero) if isfinite(numero) else ("invalido", None)


def _vacio(valor) -> bool:
    return valor is None or str(valor).strip() == ""


def _filas_simbolos(ws, columna: str, desde: int) -> dict[str, int]:
    filas: dict[str, int] = {}
    for fila in range(desde, ws.max_row + 1):
        valor = ws[f"{columna}{fila}"].value
        if not _vacio(valor):
            filas.setdefault(str(valor).strip(), fila)
    return filas


def _fila_libre(ws, columnas: str, desde: int) -> int:
    """Primera fila después del último símbolo cuyas columnas estén vacías."""
    ultima = desde - 1
    for fila in range(desde, ws.max_row + 1):
        if any(not _vacio(ws[f"{c}{fila}"].value) for c in columnas[:1]):
            ultima = fila
    fila = ultima + 1
    while any(not _vacio(ws[f"{c}{fila}"].value) for c in columnas):
        fila += 1
    return fila


class _Formulas:
    """Libro con fórmulas, cargado solo si hace falta (mejora mensajes)."""

    def __init__(self, ruta: Path):
        self.ruta, self._wb, self._intentado = ruta, None, False

    def libro(self):
        if not self._intentado:
            self._intentado = True
            try:
                self._wb = load_workbook(self.ruta, data_only=False, keep_links=False)
            except Exception:  # noqa: BLE001 -- solo se usa para mejorar mensajes
                self._wb = None
        return self._wb

    def cerrar(self):
        if self._wb is not None:
            self._wb.close()


def _formula_sin_valor(wf, hoja: str, celda: str, valor) -> bool:
    if wf is None or valor is not None or not celda:
        return False
    wb = wf.libro()
    if wb is None or hoja not in wb.sheetnames:
        return False
    bruto = wb[hoja][celda].value
    return isinstance(bruto, str) and bruto.startswith("=")


def _abrir(ruta: Path):
    """Libro con valores (editable en memoria; el original no se toca)."""
    return load_workbook(ruta, data_only=True, keep_links=False)


# --------------------------------------------------------------------------------
# Detección
# --------------------------------------------------------------------------------


def _estudios_elegibles(wv) -> list[tuple[str, float]]:
    if "estudios" not in wv.sheetnames:
        return []
    ws = wv["estudios"]
    elegibles = []
    for fila in range(6, 26):
        ident = ws[f"A{fila}"].value
        estado, r_eq = _numero(ws[f"L{fila}"].value)
        cumple = str(ws[f"M{fila}"].value or "").strip().casefold()
        if not _vacio(ident) and estado == "ok" and 0 <= r_eq <= 1 and cumple in ("si", "sí"):
            elegibles.append((str(ident).strip(), r_eq))
    return elegibles


def _ids_estudios(wv) -> set[str]:
    if "estudios" not in wv.sheetnames:
        return set()
    ws = wv["estudios"]
    return {
        str(ws[f"A{f}"].value).strip()
        for f in range(6, 26)
        if not _vacio(ws[f"A{f}"].value)
    }


def _detectar_estructura(wv) -> list[Sugerencia]:
    faltan = [h for h in HOJAS if h not in wv.sheetnames]
    if not faltan:
        return []
    return [
        Sugerencia(
            clave="estructura:hojas",
            grupo="Estructura",
            etiqueta="Hojas faltantes",
            motivo="El libro no tiene: " + ", ".join(faltan),
            tipo="accion",
            actual=None,
            recomendado=tuple(faltan),
            fuente="Se agregan con el formato de la plantilla",
        )
    ]


def _detectar_proyecto(wv, wf, ruta: Path) -> list[Sugerencia]:
    sugerencias = []
    ws = wv["proyecto"] if "proyecto" in wv.sheetnames else None
    filas = _filas_simbolos(ws, "B", 5) if ws is not None else {}
    tam_presupuesto = None
    if "presupuesto_inicial" in wv.sheetnames:
        estado, valor = _numero(wv["presupuesto_inicial"]["B6"].value)
        if estado == "ok" and valor > 0:
            tam_presupuesto = valor

    for simbolo, (etiqueta, recomendado, fuente, regla) in PROYECTO.items():
        fila = filas.get(simbolo)
        celda = f"C{fila}" if fila else ""
        actual = ws[celda].value if (ws is not None and celda) else None
        grupo = (
            "Factores COCOMO"
            if simbolo in _SF or simbolo in NOMBRES_EM or simbolo.startswith("SCED")
            else "Proyecto"
        )
        motivo = None
        if fila is None:
            motivo = "Falta la fila en el libro"
        elif regla == "texto":
            if _vacio(actual):
                motivo = "Está vacío"
            elif simbolo == "moneda" and str(actual).strip() != "USD":
                motivo = f"Dice {str(actual).strip()}; el modelo trabaja en USD"
                fuente = (
                    "Confirma USD solo si tus montos ya están en dólares; "
                    "si no, conviértelos en tu Excel"
                )
        else:
            estado, numero = _numero(actual)
            if estado == "vacio":
                motivo = None if regla == "opcional" else "Está vacío"
            elif estado == "invalido":
                motivo = "No es un número"
            elif regla == "f" and not 0 < numero < 1:
                motivo = "Debe estar entre 0 y 1"
            elif regla == "entero" and (numero < 1 or not numero.is_integer()):
                motivo = "Debe ser un entero mayor o igual que 1"
                if numero >= 1:
                    recomendado = float(ceil(numero))
                    fuente = "Redondeado hacia arriba"
            elif regla in ("pos", "opcional") and numero <= 0:
                motivo = "Debe ser mayor que 0"
        if motivo is None:
            continue
        if _formula_sin_valor(wf, "proyecto", celda, actual):
            motivo = "Fórmula sin calcular (abre y guarda el libro en Excel)"
        requiere = False
        if simbolo == "nombre":
            recomendado = ruta.stem
        elif simbolo == "Size":
            if tam_presupuesto is not None:
                recomendado, fuente = tam_presupuesto, "Tamaño supuesto del presupuesto inicial"
            else:
                recomendado, requiere = None, True
        sugerencias.append(
            Sugerencia(
                clave=f"proyecto:{simbolo}",
                grupo=grupo,
                etiqueta=etiqueta,
                motivo=motivo,
                tipo="texto" if regla == "texto" else "numero",
                actual=actual,
                recomendado=recomendado,
                fuente=fuente,
                requiere_usuario=requiere,
                extra={"simbolo": simbolo, "fila": fila, "opcional": regla == "opcional"},
            )
        )
    return sugerencias


def _detectar_agentes(wv, wf) -> list[Sugerencia]:
    sugerencias = []
    ws = wv["parametros_ia"] if "parametros_ia" in wv.sheetnames else None
    filas = _filas_simbolos(ws, "A", 6) if ws is not None else {}
    ids_validos = _ids_estudios(wv)
    elegibles = _estudios_elegibles(wv)

    for simbolo in PARAMETROS:
        etiqueta, (r_min, r_esp, r_max), fuente = AGENTES[simbolo]
        origen_rec, ids_rec = "Supuesto declarado", ()
        if simbolo == "r" and elegibles:
            valores_r = [v for _, v in elegibles]
            r_min, r_esp, r_max = min(valores_r), median(valores_r), max(valores_r)
            origen_rec = "Estudio"
            ids_rec = tuple(i for i, _ in elegibles)
            fuente = f"Mín, mediana y máx de {len(elegibles)} estudios elegibles de tu hoja"
        defecto = (r_min, r_esp, r_max)
        fila = filas.get(simbolo)
        motivos = []

        if fila is None:
            sugerencias.append(
                Sugerencia(
                    clave=f"parametros_ia:{simbolo}",
                    grupo="Agentes de IA",
                    etiqueta=etiqueta,
                    motivo="Falta la fila en el libro",
                    tipo="trio",
                    actual=None,
                    recomendado=defecto,
                    fuente=fuente,
                    extra={
                        "simbolo": simbolo,
                        "fila": None,
                        "origen": origen_rec,
                        "ids": ids_rec,
                        "justificacion": f"Recomendado por el asistente: {fuente}.",
                    },
                )
            )
            continue

        crudos = [ws[f"{c}{fila}"].value for c in "DEF"]
        trio = []
        for indice, (crudo, por_defecto) in enumerate(zip(crudos, defecto)):
            estado, numero = _numero(crudo)
            celda = f"{'DEF'[indice]}{fila}"
            if estado == "vacio":
                motivos.append(
                    "Fórmula sin calcular"
                    if _formula_sin_valor(wf, "parametros_ia", celda, crudo)
                    else "Valores vacíos"
                )
                trio.append(por_defecto)
            elif estado == "invalido":
                motivos.append("Valor no numérico")
                trio.append(por_defecto)
            elif numero < 0:
                motivos.append("Valor negativo")
                trio.append(por_defecto)
            elif simbolo == "r" and numero > 1:
                if numero <= 100:
                    motivos.append("r parece estar en % (se divide entre 100)")
                    trio.append(numero / 100)
                else:
                    motivos.append("r debe estar entre 0 y 1")
                    trio.append(por_defecto)
            else:
                trio.append(numero)
        if not trio[0] <= trio[1] <= trio[2]:
            motivos.append("Rango desordenado (se ordena mín ≤ esp ≤ máx)")
            trio = sorted(trio)

        origen = str(ws[f"G{fila}"].value or "").strip()
        ids = tuple(
            x.strip() for x in str(ws[f"H{fila}"].value or "").split(";") if x.strip()
        )
        justificacion = str(ws[f"I{fila}"].value or "").strip()
        nuevo_origen, nuevos_ids, nueva_just = origen, ids, justificacion

        relleno = any(
            m in ("Valores vacíos", "Fórmula sin calcular", "Valor no numérico", "Valor negativo")
            or m.startswith("r debe")
            for m in motivos
        )
        nuevo_origen, nuevos_ids, nueva_just = origen, ids, justificacion
        nota_relleno = f"Valores faltantes completados con el asistente: {fuente}."

        inexistentes = [i for i in ids if i not in ids_validos]
        if inexistentes:
            motivos.append("Estudios inexistentes: " + ", ".join(inexistentes))
            nuevos_ids = tuple(i for i in ids if i in ids_validos)
        if origen not in ORIGENES:
            motivos.append("Origen vacío o no reconocido")
            nuevo_origen = "Estudio" if (nuevos_ids and not relleno) else "Supuesto declarado"
        elif origen == "Estudio" and not nuevos_ids:
            motivos.append("Origen Estudio sin ids válidos")
            nuevo_origen = "Supuesto declarado"
        elif origen == "Estudio" and relleno:
            # Parte del rango ya no sale del estudio: se declara como supuesto.
            nuevo_origen = "Supuesto declarado"
        if nuevo_origen == "Supuesto declarado":
            if relleno:
                nueva_just = (justificacion + " " if justificacion else "") + nota_relleno
            elif not justificacion:
                if not motivos:
                    motivos.append("Supuesto sin justificación")
                nueva_just = (
                    f"Completado con el asistente: {fuente}."
                    if motivos != ["Supuesto sin justificación"]
                    else "Supuesto del equipo confirmado en el asistente (sin fuente publicada)."
                )

        if not motivos:
            continue
        if not relleno and tuple(trio) != tuple(defecto):
            # The numbers are the user's own (only re-ordered or converted).
            fuente = "son tus propios valores del Excel, solo corregidos"
        # Mensaje compacto: motivos únicos, en orden de aparición.
        unicos = list(dict.fromkeys(motivos))
        sugerencias.append(
            Sugerencia(
                clave=f"parametros_ia:{simbolo}",
                grupo="Agentes de IA",
                etiqueta=etiqueta,
                motivo="; ".join(unicos),
                tipo="trio",
                actual=tuple(crudos),
                recomendado=tuple(trio),
                fuente=fuente,
                extra={
                    "simbolo": simbolo,
                    "fila": fila,
                    "origen": nuevo_origen,
                    "ids": nuevos_ids,
                    "justificacion": nueva_just,
                },
            )
        )
    return sugerencias


def _detectar_estudios(wv) -> list[Sugerencia]:
    if "estudios" not in wv.sheetnames:
        return []
    ws = wv["estudios"]
    sugerencias = []
    usados = _ids_estudios(wv)
    for fila in range(6, 26):
        valores = [ws[f"{c}{fila}"].value for c in "BCDEFGHIJKLMNO"]
        if not any(not _vacio(v) for v in valores):
            continue
        if _vacio(ws[f"A{fila}"].value):
            nuevo = next(f"E{n:02d}" for n in range(fila, 999) if f"E{n:02d}" not in usados)
            usados.add(nuevo)
            sugerencias.append(
                Sugerencia(
                    f"estudios:A{fila}", "Estudios", f"Id del estudio (fila {fila})",
                    "Está vacío", "texto", None, nuevo, "Id único generado",
                    extra={"celda": f"A{fila}"},
                )
            )
        cumple = str(ws[f"M{fila}"].value or "").strip().casefold()
        if cumple not in ("si", "sí", "no", "por revisar"):
            sugerencias.append(
                Sugerencia(
                    f"estudios:M{fila}", "Estudios", f"¿Cumple criterios? (fila {fila})",
                    "Vacío o distinto de Si/No/Por revisar", "texto",
                    ws[f"M{fila}"].value, "Por revisar", "No se usa para r hasta revisarlo",
                    extra={"celda": f"M{fila}"},
                )
            )
        estado, r_eq = _numero(ws[f"L{fila}"].value)
        if estado == "invalido" or (estado == "ok" and not 0 <= r_eq <= 1):
            propuesto = r_eq / 100 if estado == "ok" and 1 < r_eq <= 100 else None
            sugerencias.append(
                Sugerencia(
                    f"estudios:L{fila}", "Estudios", f"r equivalente (fila {fila})",
                    "Debe estar entre 0 y 1", "numero", ws[f"L{fila}"].value, propuesto,
                    "Convertido de %" if propuesto is not None else "Vacío: el estudio no aporta a r",
                    extra={"celda": f"L{fila}", "opcional": True},
                )
            )
    return sugerencias


def _sugerencia_omitir_caso(n: int) -> Sugerencia:
    return Sugerencia(
        clave="caso:omitir",
        grupo="Datos reales",
        etiqueta="Presupuesto y sprints",
        motivo=f"{n} problema(s) en los datos reales",
        tipo="accion",
        actual=None,
        recomendado=True,
        fuente="Se calcula solo la estimación; la validación con datos reales queda fuera",
    )


# --------------------------------------------------------------------------------
# Aplicación
# --------------------------------------------------------------------------------

_CABECERAS = {
    "proyecto": ("A4", ("parametro", "simbolo", "valor", "unidad", "rango / nota")),
    "parametros_ia": (
        "A4",
        ("simbolo", "parametro", "unidad", "minimo", "esperado", "maximo", "origen",
         "ids de estudios", "justificacion del rango"),
    ),
}


def _crear_hoja(wb, nombre: str) -> None:
    ws = wb.create_sheet(nombre)
    ws["A1"] = f"Hoja {nombre} agregada por el asistente"
    if nombre in _CABECERAS:
        inicio, titulos = _CABECERAS[nombre]
        for indice, titulo in enumerate(titulos):
            ws.cell(row=4, column=1 + indice, value=titulo)
        if nombre == "parametros_ia":
            ws["A5"] = "ej. formato"
    if nombre == "presupuesto_inicial":
        ws["A4"], ws["B4"] = "Moneda", "USD"


def _aplicar(wb, sugerencias, valores: dict) -> None:
    """Escribe en ``wb`` los valores confirmados (``valores[clave]``)."""
    for s in sugerencias:
        if s.clave not in valores:
            continue
        valor = valores[s.clave]
        if s.clave == "estructura:hojas":
            for hoja in s.recomendado:
                if hoja not in wb.sheetnames:
                    _crear_hoja(wb, hoja)
            continue
        if s.clave == "caso:omitir":
            if valor:
                if "presupuesto_inicial" in wb.sheetnames:
                    ws = wb["presupuesto_inicial"]
                    for fila in range(13, 25):
                        for c in "ABCDEFG":
                            ws[f"{c}{fila}"] = None
                if "costo_real_sprint" in wb.sheetnames:
                    ws = wb["costo_real_sprint"]
                    for fila in range(6, 18):
                        for c in "BCDEFGHIJKLMNOP":
                            ws[f"{c}{fila}"] = None
            continue
        hoja = s.clave.split(":", 1)[0]
        if hoja not in wb.sheetnames:
            _crear_hoja(wb, hoja)
        ws = wb[hoja]
        if hoja == "proyecto":
            fila = s.extra["fila"] or _filas_simbolos(ws, "B", 5).get(s.extra["simbolo"])
            if fila is None:
                fila = _fila_libre(ws, "BC", 5)
                ws[f"A{fila}"] = s.etiqueta
                ws[f"B{fila}"] = s.extra["simbolo"]
            ws[f"C{fila}"] = valor
        elif hoja == "parametros_ia":
            fila = s.extra["fila"] or _filas_simbolos(ws, "A", 6).get(s.extra["simbolo"])
            if fila is None:
                fila = _fila_libre(ws, "ADEF", 6)
                ws[f"A{fila}"] = s.extra["simbolo"]
                ws[f"B{fila}"] = s.etiqueta
            minimo, esperado, maximo = (float(x) for x in valor)
            if not minimo <= esperado <= maximo:
                raise ValueError(f"{s.etiqueta}: se requiere mínimo ≤ esperado ≤ máximo")
            ws[f"D{fila}"], ws[f"E{fila}"], ws[f"F{fila}"] = minimo, esperado, maximo
            cambio_valores = tuple(float(x) for x in valor) != tuple(
                float(x) for x in s.recomendado
            )
            origen = s.extra["origen"]
            ids = s.extra["ids"]
            justificacion = s.extra["justificacion"]
            if cambio_valores:
                # Valores editados por el usuario: ya no son los del estudio
                # ni los de la recomendación.
                origen, ids = "Supuesto declarado", ()
                justificacion = "Valores ingresados por el usuario en el asistente."
            ws[f"G{fila}"] = origen
            ws[f"H{fila}"] = "; ".join(ids) if ids else None
            if justificacion:
                ws[f"I{fila}"] = justificacion
        elif hoja == "estudios":
            ws[s.extra["celda"]] = valor


def _detectar(wv, wf, ruta: Path) -> list[Sugerencia]:
    return (
        _detectar_estructura(wv)
        + _detectar_proyecto(wv, wf, ruta)
        + _detectar_agentes(wv, wf)
        + _detectar_estudios(wv)
    )


def _guardar_completado(wv, sugerencias, valores: dict, destino: Path) -> Path:
    _aplicar(wv, list(sugerencias) + [_sugerencia_omitir_caso(0)], valores)
    wv.save(destino)
    return destino


def completar(
    ruta: Path | str, valores: dict, destino: Path | str, sugerencias=None
) -> Path:
    """Copia ``ruta`` en ``destino`` con los valores confirmados aplicados.

    ``sugerencias`` (de un diagnóstico previo) evita volver a analizar el libro.
    """
    ruta, destino = Path(ruta), Path(destino)
    wv = _abrir(ruta)
    try:
        if sugerencias is None:
            wf = _Formulas(ruta)
            try:
                sugerencias = _detectar(wv, wf, ruta)
            finally:
                wf.cerrar()
        return _guardar_completado(wv, sugerencias, valores, destino)
    finally:
        wv.close()


def valores_recomendados(sugerencias) -> dict:
    """Valores por defecto para confirmar (los que requieren usuario quedan fuera)."""
    return {
        s.clave: s.recomendado
        for s in sugerencias
        if not s.requiere_usuario and s.clave != "caso:omitir"
    }


def _problemas(ruta: Path) -> tuple[Problema, ...]:
    try:
        cargar_entradas(ruta)
        return ()
    except ErrorDeEntrada as exc:
        return exc.problemas


def diagnosticar(ruta: Path | str, problemas=None) -> Diagnostico:
    """Detecta lo que falta y qué quedaría pendiente tras aceptar todo lo sugerido.

    Para ser rápido, el libro se abre una sola vez y se valida una sola copia
    simulada (con lo recomendado aceptado).
    """
    ruta = Path(ruta)

    def originales():
        return tuple(problemas) if problemas is not None else _problemas(ruta)

    if problemas is not None and any(p.codigo == "E12" for p in problemas):
        return Diagnostico((), tuple(problemas))
    try:
        wv = _abrir(ruta)
    except Exception:  # noqa: BLE001 -- archivo ilegible: M0 da el error exacto
        return Diagnostico((), originales())
    wf = _Formulas(ruta)
    try:
        sugerencias = _detectar(wv, wf, ruta)
        if not sugerencias:
            pendientes = originales()
            sugerencias = []
        else:
            pendientes = None
        prueba = valores_recomendados(sugerencias)
        for s in sugerencias:
            if s.requiere_usuario:
                prueba[s.clave] = 1.0  # marcador: el usuario dará el valor real
        if pendientes is None:
            with tempfile.TemporaryDirectory() as carpeta:
                simulado = Path(carpeta) / f"{ruta.stem}_simulado.xlsx"
                _guardar_completado(wv, sugerencias, prueba, simulado)
                pendientes = _problemas(simulado)
    except Exception:  # noqa: BLE001 -- el asistente nunca debe romper la carga
        return Diagnostico((), originales())
    finally:
        wv.close()
        wf.cerrar()
    caso = [p for p in pendientes if p.hoja in _HOJAS_CASO]
    if caso:
        # Omitir el caso elimina esos problemas y no puede crear otros.
        sugerencias.append(_sugerencia_omitir_caso(len(caso)))
        pendientes = tuple(p for p in pendientes if p.hoja not in _HOJAS_CASO)
    return Diagnostico(tuple(sugerencias), tuple(pendientes))
