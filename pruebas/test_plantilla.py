from io import BytesIO

from openpyxl import load_workbook

from modelo import asistente, pipeline, plantilla
from modelo.carga import HOJAS, PARAMETROS, cargar_entradas
from modelo.errores import ErrorDeEntrada


def _guardar(datos: bytes, ruta):
    ruta.write_bytes(datos)
    return ruta


def test_plantilla_limpia_estructura_y_errores(tmp_path):
    datos = plantilla.generar_plantilla()
    wb = load_workbook(BytesIO(datos))
    assert set(HOJAS) <= set(wb.sheetnames)
    ruta = _guardar(datos, tmp_path / "plantilla.xlsx")
    try:
        cargar_entradas(ruta)
        raise AssertionError("debía fallar por campos vacíos")
    except ErrorDeEntrada as exc:
        assert exc.problemas
        assert {p.codigo for p in exc.problemas} == {"E01"}
        assert {p.hoja for p in exc.problemas} == {"proyecto"}
        celdas = {p.celda for p in exc.problemas}
        assert celdas == {"C5", "C7", "C31", "C34"}
    diag = asistente.diagnosticar(ruta)
    assert diag.sugerencias
    assert not diag.pendientes
    claves = {s.clave: s for s in diag.sugerencias}
    assert claves["proyecto:Size"].requiere_usuario
    assert not any(s.clave == "caso:omitir" for s in diag.sugerencias)
    assert "Llena las celdas amarillas" in wb["LEEME"]["A3"].value


def test_ejemplo_ejecuta(tmp_path):
    ruta = _guardar(plantilla.ejemplo(), tmp_path / "ejemplo.xlsx")
    resultado = pipeline.ejecutar(ruta)
    assert resultado.entradas.proyecto.size_ksloc == 32.5


def test_valores_por_defecto():
    v = plantilla.valores_por_defecto()
    for s in PARAMETROS:
        mn, esp, mx = v[f"parametros_ia:{s}"]
        assert mn <= esp <= mx
    for k in ("PREC", "RELY", "SCED_pct", "f", "moneda"):
        assert f"proyecto:{k}" in v
    assert v["proyecto:moneda"] == "USD"
    assert v["proyecto:nombre"] == ""
    assert v["proyecto:Size"] is None and v["proyecto:T"] is None
    assert v["proyecto:c_pm"] == 1027.03 and v["proyecto:n_u"] == 1.0


def test_construir_desde_formulario(tmp_path):
    v = plantilla.valores_por_defecto()
    v.update({"proyecto:Size": 10, "proyecto:c_pm": 1500, "proyecto:n_u": 3,
              "proyecto:nombre": "Demo"})
    v["parametros_ia:h_def"] = (1.0, 3.0, 5.0)
    destino = plantilla.construir_desde_formulario(v, tmp_path / "f.xlsx")
    assert destino.exists()
    res = pipeline.ejecutar(destino)
    p = res.entradas.proyecto
    assert (p.nombre, p.size_ksloc, p.c_pm, p.n_u) == ("Demo", 10, 1500, 3)
    assert res.entradas.caso is None
    trio = res.entradas.parametros.h_def
    assert trio.origen == "Supuesto declarado"
    assert "formulario web" in trio.justificacion
    assert (trio.minimo, trio.esperado, trio.maximo) == (1.0, 3.0, 5.0)
    # un trío sin cambios conserva su origen de literatura
    assert res.entradas.parametros.r.origen == "Estudio"


def test_relleno_amarillo_preservado():
    wb = load_workbook(BytesIO(plantilla.generar_plantilla()))
    assert wb["proyecto"]["C7"].fill.fgColor.rgb == "FFFFF2CC"
