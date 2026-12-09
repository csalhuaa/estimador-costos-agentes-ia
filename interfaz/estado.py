"""Session state and the single entry into the model (assistant + pipeline).

Flujo:
    subir libro ─► diagnosticar ─┬─► completo ─────────────► calcular
                                 ├─► faltan datos ─► usuario confirma ─► calcular
                                 └─► errores no corregibles ─► mostrar qué corregir
"""

from hashlib import sha256
import logging
from pathlib import Path
import tempfile
import time

import streamlit as st

from modelo import asistente, pipeline
from modelo.errores import ErrorDeEntrada
from modelo.reporte import escribir_reporte

logger = logging.getLogger(__name__)
if not logger.handlers:
    # Visible in the terminal that runs Streamlit (and in Streamlit Cloud logs).
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[estimador] %(asctime)s %(message)s", "%H:%M:%S"))
    logger.addHandler(_h)
    logger.setLevel(logging.INFO)
    # Keep propagating so test log capture and hosting log collectors still see it.

_CLAVES = (
    "resultado",
    "reportes",
    "file_hash",
    "last_x_pct",
    "problemas",
    "error_inesperado",
    "archivo_nombre",
    "diagnostico",
    "confirmados",
    "asistidos",
    "libro_completado",
    "error_detalle",
    "calculo_pendiente",
)

_ERROR_INESPERADO = (
    "Ocurrió un error inesperado al procesar el archivo. "
    "Verifique que sea un libro Excel .xlsx válido basado en la plantilla."
)


def inicializar() -> None:
    for clave in _CLAVES:
        st.session_state.setdefault(clave, None)
    result = st.session_state.resultado
    if result is not None:
        decision = getattr(result, "decision", None)
        if type(getattr(decision, "robusta", None)) is not bool or getattr(
            decision, "veredicto", None
        ) not in ("conviene", "no conviene"):
            # Old schemas must not retain downloads or suppress identical re-uploads.
            limpiar()


class ArchivoVirtual:
    """In-memory workbook with the same interface as Streamlit's UploadedFile.

    The sample example and the web form produce a workbook too, so every source
    goes through the very same path (diagnosis, assistant, calculation).
    """

    def __init__(self, nombre: str, datos: bytes, origen: str):
        self.name, self._datos, self.origen = nombre, datos, origen

    def getvalue(self) -> bytes:
        return self._datos


def usar_fuente(nombre: str, datos: bytes, origen: str) -> None:
    """Select a non-upload source (``ejemplo`` or ``formulario``)."""
    limpiar()
    st.session_state.fuente = ArchivoVirtual(nombre, datos, origen)
    st.session_state.modo = None


def fuente_activa():
    return st.session_state.get("fuente")


def volver_al_inicio() -> None:
    limpiar()
    st.session_state.fuente = None
    st.session_state.modo = None


def limpiar() -> None:
    """Invalidate outputs and their input identity as one state transition."""
    st.session_state.update(dict.fromkeys(_CLAVES))


def _calcular(ruta: Path, carpeta: Path, x_pct: float) -> None:
    # Module attribute lookup keeps the pipeline replaceable in tests.
    resultado = pipeline.ejecutar(ruta, x_pct=float(x_pct))
    archivos = escribir_reporte(resultado, carpeta / "salidas")
    st.session_state.resultado = resultado
    st.session_state.reportes = {p.name: p.read_bytes() for p in archivos}


def _fallo(exc: Exception | None = None) -> None:
    if exc is not None:
        logger.exception("Unexpected workbook processing failure")
    limpiar()
    st.session_state.error_inesperado = _ERROR_INESPERADO
    if exc is not None:
        # Short, non-sensitive summary so the user can report what failed.
        st.session_state.error_detalle = f"{type(exc).__name__}: {str(exc)[:300]}"


def procesar(archivo, x_pct: float, forzar: bool = False) -> None:
    """Diagnose a new upload, or recalculate when the sensitivity changes."""
    try:
        datos = archivo.getvalue()
        huella = sha256(datos).hexdigest()
        s = st.session_state
        mismo = s.file_hash == huella
        if mismo and not forzar:
            if s.last_x_pct == x_pct:
                return
            if s.resultado is None:
                # Waiting for the user in the assistant: keep the new slider value.
                s.last_x_pct = x_pct
                return
            # Same workbook, new sensitivity: recalculate with confirmed values.
            confirmados, asistidos = s.confirmados, s.asistidos
            _ejecutar(archivo.name, datos, huella, x_pct, confirmados)
            s.asistidos = asistidos
            return
        _ejecutar(archivo.name, datos, huella, x_pct, None, diagnosticar=True)
    except ErrorDeEntrada as exc:
        limpiar()
        st.session_state.problemas = exc.problemas
    except Exception as exc:  # noqa: BLE001
        _fallo(exc)


def _ejecutar(
    nombre, datos, huella, x_pct, confirmados, diagnosticar=False, sugerencias=None
):
    limpiar()
    s = st.session_state
    s.file_hash, s.last_x_pct, s.archivo_nombre = huella, x_pct, nombre
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = Path(tmp)
        ruta = carpeta / Path(nombre).name
        ruta.write_bytes(datos)
        if confirmados:
            ruta = asistente.completar(
                ruta,
                confirmados,
                carpeta / f"{Path(nombre).stem}_completado.xlsx",
                sugerencias=sugerencias,
            )
            s.confirmados = confirmados
            s.libro_completado = (ruta.name, ruta.read_bytes())
        elif diagnosticar:
            # Complete workbooks go straight to the calculation; only a failed
            # validation pays for the assistant's diagnosis.
            try:
                _calcular(ruta, carpeta, x_pct)
                return
            except ErrorDeEntrada as exc:
                originales = exc.problemas
            diagnostico = asistente.diagnosticar(ruta, originales)
            if diagnostico.sugerencias:
                s.diagnostico = diagnostico
            else:
                s.problemas = diagnostico.pendientes or originales
            return
        _calcular(ruta, carpeta, x_pct)


def pedir_calculo(valores: dict) -> None:
    """Record the confirmed values; ``ejecutar_pendiente`` calculates them."""
    st.session_state.calculo_pendiente = dict(valores)


def ejecutar_pendiente(archivo, x_pct: float) -> bool:
    """Run a pending confirmation with visible progress. True if one ran."""
    valores = st.session_state.get("calculo_pendiente")
    if valores is None or archivo is None:
        return False
    st.session_state.calculo_pendiente = None
    aviso = st.empty()
    with aviso.container():
        with st.status("Calculando con tus datos…", expanded=True) as progreso:
            st.write("1 · Aplicando los valores que confirmaste a una copia de tu Excel")
            st.write("2 · Validando y calculando los tres escenarios")
            st.write("3 · Preparando el resumen y los reportes")
            confirmar(archivo, valores, x_pct)
            progreso.update(label="Listo", state="complete")
    aviso.empty()
    return True


def confirmar(archivo, valores: dict, x_pct: float) -> None:
    """Apply the user-confirmed values to a copy of the workbook and calculate."""
    s = st.session_state
    diagnostico = s.diagnostico
    inicio = time.perf_counter()
    logger.info("Confirmación recibida: %d valores para %s", len(valores), archivo.name)
    try:
        datos = archivo.getvalue()
        huella = sha256(datos).hexdigest()
        _ejecutar(
            archivo.name,
            datos,
            huella,
            x_pct,
            valores,
            sugerencias=diagnostico.sugerencias if diagnostico is not None else None,
        )
        logger.info(
            "Cálculo terminado en %.1f s (resultado=%s)",
            time.perf_counter() - inicio,
            s.resultado is not None,
        )
        if diagnostico is not None:
            s.asistidos = tuple(
                (sug.etiqueta, valores[sug.clave])
                for sug in diagnostico.sugerencias
                if sug.clave in valores and sug.tipo != "accion"
            )
    except ErrorDeEntrada as exc:
        # Keep the assistant open so the user can adjust the values.
        logger.info("El cálculo rechazó %d valor(es)", len(exc.problemas))
        limpiar()
        s.diagnostico, s.problemas = diagnostico, exc.problemas
        s.file_hash, s.archivo_nombre = huella, archivo.name
        s.last_x_pct = x_pct
    except Exception as exc:  # noqa: BLE001
        _fallo(exc)
