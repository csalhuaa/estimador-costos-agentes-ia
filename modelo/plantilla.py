"""Plantilla de entradas: libro limpio para usuarios nuevos y valores por defecto de formulario."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from .asistente import PROYECTO
from .carga import PARAMETROS

PLANTILLA = Path(__file__).parents[1] / "datos" / "caso_real_entradas.xlsx"

_ESPECIFICOS = ("nombre", "Size", "c_pm", "n_u", "T")
_NOTA = (
    "Llena las celdas amarillas de la hoja proyecto (nombre, tamaño, costo "
    "persona-mes, usuarios). Si dejas algo vacío, el sistema te recomendará un "
    "valor al subir el archivo."
)


def _filas(ws, columna: str, desde: int) -> dict[str, int]:
    filas: dict[str, int] = {}
    for fila in range(desde, ws.max_row + 1):
        valor = ws[f"{columna}{fila}"].value
        if valor is not None and str(valor).strip() != "":
            filas.setdefault(str(valor).strip(), fila)
    return filas


def _a_bytes(wb) -> bytes:
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _cargar_bytes(datos: bytes):
    return load_workbook(BytesIO(datos), keep_links=False)


def generar_plantilla() -> bytes:
    """Libro limpio: sin datos propios del proyecto ni caso real."""
    wb = load_workbook(PLANTILLA, keep_links=False)
    ws = wb["proyecto"]
    filas = _filas(ws, "B", 5)
    for simbolo in _ESPECIFICOS:
        if simbolo in filas:
            ws[f"C{filas[simbolo]}"] = None
    pi = wb["presupuesto_inicial"]
    for fila in range(13, 25):
        for col in "ABCDEFG":
            pi[f"{col}{fila}"] = None
    for fila in range(5, 9):
        pi[f"B{fila}"] = None
    cr = wb["costo_real_sprint"]
    for fila in range(6, 18):
        for col in "BCDEFGHIJKLMNOP":
            cr[f"{col}{fila}"] = None
    leeme = wb["LEEME"]
    leeme["A3"] = _NOTA
    return _a_bytes(wb)


def ejemplo() -> bytes:
    """Bytes de la plantilla oficial tal cual (caso de ejemplo lleno)."""
    return PLANTILLA.read_bytes()


def valores_por_defecto() -> dict:
    """Valores para prellenar un formulario web."""
    wb = load_workbook(PLANTILLA, data_only=True, keep_links=False)
    try:
        ws = wb["proyecto"]
        valores: dict = {}
        for simbolo, fila in _filas(ws, "B", 5).items():
            if simbolo in _ESPECIFICOS:
                continue
            valor = ws[f"C{fila}"].value
            if isinstance(valor, (int, float)) and not isinstance(valor, bool):
                valor = float(valor)
            valores[f"proyecto:{simbolo}"] = valor
        for simbolo in _ESPECIFICOS:
            valores[f"proyecto:{simbolo}"] = (
                "" if simbolo == "nombre" else PROYECTO[simbolo][1]
            )
        pa = wb["parametros_ia"]
        filas = _filas(pa, "A", 6)
        for simbolo in PARAMETROS:
            fila = filas[simbolo]
            valores[f"parametros_ia:{simbolo}"] = tuple(
                float(pa[f"{c}{fila}"].value) for c in "DEF"
            )
        return valores
    finally:
        wb.close()


def construir_desde_formulario(valores: dict, destino: Path) -> Path:
    """Escribe los valores del formulario sobre una plantilla limpia."""
    destino = Path(destino)
    wb = _cargar_bytes(generar_plantilla())
    try:
        proyecto = wb["proyecto"]
        filas_p = _filas(proyecto, "B", 5)
        parametros = wb["parametros_ia"]
        filas_a = _filas(parametros, "A", 6)
        for clave, valor in valores.items():
            hoja, _, simbolo = clave.partition(":")
            if hoja == "proyecto" and simbolo in filas_p:
                if isinstance(valor, str) and valor.strip() == "":
                    valor = None
                proyecto[f"C{filas_p[simbolo]}"] = valor
            elif hoja == "parametros_ia" and simbolo in filas_a:
                fila = filas_a[simbolo]
                nuevo = tuple(float(x) for x in valor)
                actual = tuple(
                    float(parametros[f"{c}{fila}"].value) for c in "DEF"
                )
                for col, x in zip("DEF", nuevo):
                    parametros[f"{col}{fila}"] = x
                if nuevo != actual:
                    parametros[f"G{fila}"] = "Supuesto declarado"
                    parametros[f"H{fila}"] = None
                    parametros[f"I{fila}"] = (
                        "Valor ingresado por el usuario en el formulario web."
                    )
        wb.save(destino)
    finally:
        wb.close()
    return destino
