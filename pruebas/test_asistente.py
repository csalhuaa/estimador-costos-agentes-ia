"""Pruebas del asistente de datos faltantes (modelo/asistente.py)."""

import pytest
from openpyxl import load_workbook

from modelo.asistente import completar, diagnosticar, valores_recomendados
from modelo.constantes import NOMBRES_EM
from modelo.pipeline import ejecutar

from .fixtures_excel import guardar_sintetico

PARAMS = ("r", "rho_rev", "rho_retr", "c_api_h", "delta", "h_def", "p_lic", "h_cap", "h_int")


def _libro(tmp_path, editar=None, *, caso=True, nombre="entrada.xlsx"):
    ruta = guardar_sintetico(tmp_path / nombre, caso=caso)
    if editar is not None:
        wb = load_workbook(ruta)
        editar(wb)
        wb.save(ruta)
        wb.close()
    return ruta


def _fila(ws, col, simbolo, desde):
    for fila in range(desde, ws.max_row + 1):
        if ws[f"{col}{fila}"].value == simbolo:
            return fila
    raise AssertionError(simbolo)


def _proy(wb, simbolo, valor):
    ws = wb["proyecto"]
    ws[f"C{_fila(ws, 'B', simbolo, 5)}"] = valor


def _borrar_proy(wb, simbolo):
    ws = wb["proyecto"]
    ws.delete_rows(_fila(ws, "B", simbolo, 5))


def _por_clave(diag):
    return {s.clave: s for s in diag.sugerencias}


def _completar_y_ejecutar(tmp_path, ruta, valores=None, sugerencias=None):
    if valores is None:
        valores = valores_recomendados(sugerencias or diagnosticar(ruta).sugerencias)
    destino = tmp_path / "completado.xlsx"
    completar(ruta, valores, destino)
    return ejecutar(destino)


def test_libro_valido_es_completo(tmp_path):
    diag = diagnosticar(_libro(tmp_path))
    assert diag.completo
    assert diag.sugerencias == () and diag.pendientes == ()


def test_libro_valido_sin_caso_es_completo(tmp_path):
    assert diagnosticar(_libro(tmp_path, caso=False)).completo


def test_c_pm_vacio_se_recomienda_y_se_calcula(tmp_path):
    ruta = _libro(tmp_path, lambda wb: _proy(wb, "c_pm", None), caso=False)
    diag = diagnosticar(ruta)
    s = _por_clave(diag)["proyecto:c_pm"]
    assert s.recomendado == 1027.03
    assert not s.requiere_usuario
    assert diag.pendientes == ()
    res = _completar_y_ejecutar(tmp_path, ruta, sugerencias=diag.sugerencias)
    assert res.entradas.proyecto.c_pm == pytest.approx(1027.03)


def test_f_no_numerico_recomienda_059(tmp_path):
    ruta = _libro(tmp_path, lambda wb: _proy(wb, "f", "abc"))
    s = _por_clave(diagnosticar(ruta))["proyecto:f"]
    assert s.recomendado == 0.59
    res = _completar_y_ejecutar(tmp_path, ruta)
    assert res.entradas.proyecto.f == pytest.approx(0.59)


def test_n_u_no_entero_se_redondea_hacia_arriba(tmp_path):
    ruta = _libro(tmp_path, lambda wb: _proy(wb, "n_u", 2.5))
    s = _por_clave(diagnosticar(ruta))["proyecto:n_u"]
    assert s.recomendado == 3.0
    res = _completar_y_ejecutar(tmp_path, ruta)
    assert res.entradas.proyecto.n_u == 3


def test_fila_de_em_faltante(tmp_path):
    em = NOMBRES_EM[0]
    ruta = _libro(tmp_path, lambda wb: _borrar_proy(wb, em))
    diag = _por_clave(diagnosticar(ruta))
    s = diag[f"proyecto:{em}"]
    assert "Falta la fila" in s.motivo
    assert s.recomendado == 1.0
    res = _completar_y_ejecutar(tmp_path, ruta)
    assert res.entradas.proyecto is not None


def test_size_vacio_sin_presupuesto_requiere_usuario(tmp_path):
    ruta = _libro(tmp_path, lambda wb: _proy(wb, "Size", None), caso=False)
    diag = diagnosticar(ruta)
    s = _por_clave(diag)["proyecto:Size"]
    assert s.requiere_usuario is True
    assert s.recomendado is None
    assert "proyecto:Size" not in valores_recomendados(diag.sugerencias)
    valores = valores_recomendados(diag.sugerencias)
    valores["proyecto:Size"] = 12.5
    res = _completar_y_ejecutar(tmp_path, ruta, valores)
    assert res.entradas.proyecto.size_ksloc == 12.5


def test_size_vacio_usa_tamano_del_presupuesto(tmp_path):
    ruta = _libro(tmp_path, lambda wb: _proy(wb, "Size", None))
    s = _por_clave(diagnosticar(ruta))["proyecto:Size"]
    assert s.recomendado == 32
    assert not s.requiere_usuario


def test_trio_vacio_se_llena_como_supuesto_declarado(tmp_path):
    def editar(wb):
        ws = wb["parametros_ia"]
        fila = _fila(ws, "A", "h_def", 6)
        for c in "DEF":
            ws[f"{c}{fila}"] = None
        ws[f"G{fila}"] = "Estudio"
        ws[f"I{fila}"] = None

    ruta = _libro(tmp_path, editar, caso=False)
    s = _por_clave(diagnosticar(ruta))["parametros_ia:h_def"]
    assert s.recomendado == (1.0, 2.0, 4.0)
    destino = tmp_path / "c.xlsx"
    completar(ruta, valores_recomendados(diagnosticar(ruta).sugerencias), destino)
    ws = load_workbook(destino)["parametros_ia"]
    fila = _fila(ws, "A", "h_def", 6)
    assert ws[f"G{fila}"].value == "Supuesto declarado"
    assert str(ws[f"I{fila}"].value).strip()
    assert [ws[f"{c}{fila}"].value for c in "DEF"] == [1.0, 2.0, 4.0]
    ejecutar(destino)


def test_trio_desordenado_se_ordena(tmp_path):
    def editar(wb):
        ws = wb["parametros_ia"]
        fila = _fila(ws, "A", "h_cap", 6)
        ws[f"D{fila}"], ws[f"E{fila}"], ws[f"F{fila}"] = 16, 8, 4

    ruta = _libro(tmp_path, editar, caso=False)
    s = _por_clave(diagnosticar(ruta))["parametros_ia:h_cap"]
    assert s.recomendado == (4, 8, 16)
    _completar_y_ejecutar(tmp_path, ruta)


def test_r_en_porcentaje_se_divide_entre_100(tmp_path):
    def editar(wb):
        ws = wb["parametros_ia"]
        fila = _fila(ws, "A", "r", 6)
        ws[f"D{fila}"], ws[f"E{fila}"], ws[f"F{fila}"] = 10, 30, 50

    ruta = _libro(tmp_path, editar, caso=False)
    s = _por_clave(diagnosticar(ruta))["parametros_ia:r"]
    assert s.recomendado == pytest.approx((0.1, 0.3, 0.5))
    res = _completar_y_ejecutar(tmp_path, ruta)
    assert res.entradas.parametros.r.esperado == pytest.approx(0.3)


def test_estudio_inexistente_se_quita_y_origen_vacio_se_recomienda(tmp_path):
    def editar(wb):
        ws = wb["parametros_ia"]
        f1 = _fila(ws, "A", "rho_rev", 6)
        ws[f"G{f1}"], ws[f"H{f1}"] = "Estudio", "E99"
        f2 = _fila(ws, "A", "rho_retr", 6)
        ws[f"G{f2}"] = None

    ruta = _libro(tmp_path, editar, caso=False)
    diag = _por_clave(diagnosticar(ruta))
    assert "E99" in diag["parametros_ia:rho_rev"].motivo
    assert diag["parametros_ia:rho_rev"].extra["ids"] == ()
    assert diag["parametros_ia:rho_rev"].extra["origen"] == "Supuesto declarado"
    assert diag["parametros_ia:rho_retr"].extra["origen"] == "Supuesto declarado"
    destino = tmp_path / "c.xlsx"
    completar(ruta, valores_recomendados(diagnosticar(ruta).sugerencias), destino)
    ws = load_workbook(destino)["parametros_ia"]
    assert not ws[f"H{_fila(ws, 'A', 'rho_rev', 6)}"].value
    assert ws[f"G{_fila(ws, 'A', 'rho_rev', 6)}"].value == "Supuesto declarado"
    assert ws[f"G{_fila(ws, 'A', 'rho_retr', 6)}"].value == "Supuesto declarado"
    ejecutar(destino)


def test_hoja_rangos_faltante(tmp_path):
    ruta = _libro(tmp_path, lambda wb: wb.remove(wb["rangos"]))
    diag = diagnosticar(ruta)
    s = _por_clave(diag)["estructura:hojas"]
    assert "rangos" in s.recomendado
    assert diag.pendientes == ()
    _completar_y_ejecutar(tmp_path, ruta, sugerencias=diag.sugerencias)


def test_hojas_proyecto_y_parametros_faltantes(tmp_path):
    def editar(wb):
        wb.remove(wb["proyecto"])
        wb.remove(wb["parametros_ia"])

    ruta = _libro(tmp_path, editar, caso=False)
    diag = diagnosticar(ruta)
    s = _por_clave(diag)["estructura:hojas"]
    assert {"proyecto", "parametros_ia"} <= set(s.recomendado)
    valores = valores_recomendados(diag.sugerencias)
    for sug in diag.sugerencias:
        if sug.requiere_usuario:
            valores[sug.clave] = 20.0
    res = _completar_y_ejecutar(tmp_path, ruta, valores)
    assert res.entradas.proyecto.size_ksloc == 20.0


def test_caso_roto_se_puede_omitir(tmp_path):
    def editar(wb):
        wb["costo_real_sprint"]["D6"] = None

    ruta = _libro(tmp_path, editar)
    diag = diagnosticar(ruta)
    assert "caso:omitir" in _por_clave(diag)
    assert diag.pendientes == ()
    assert "caso:omitir" not in valores_recomendados(diag.sugerencias)
    valores = valores_recomendados(diag.sugerencias)
    valores["caso:omitir"] = True
    res = _completar_y_ejecutar(tmp_path, ruta, valores)
    assert res.costo_real is None


def test_moneda_proyecto_eur_se_propone_usd_con_confirmacion(tmp_path):
    ruta = _libro(tmp_path, lambda wb: _proy(wb, "moneda", "EUR"))
    diag = diagnosticar(ruta)
    sug = _por_clave(diag)["proyecto:moneda"]
    assert sug.recomendado == "USD" and "EUR" in sug.motivo
    assert diag.pendientes == ()


def test_id_de_estudio_duplicado_queda_pendiente(tmp_path):
    def editar(wb):
        ws = wb["estudios"]
        ws["A7"] = ws["A6"].value
        ws["B6"], ws["B7"] = "Autor A", "Autor B"
        ws["M6"], ws["M7"] = "Si", "Si"

    diag = diagnosticar(_libro(tmp_path, editar))
    assert any(p.codigo == "E05" for p in diag.pendientes)
    assert not diag.completo


def test_moneda_presupuesto_eur_se_resuelve_omitiendo_caso(tmp_path):
    ruta = _libro(tmp_path, lambda wb: wb["presupuesto_inicial"].__setitem__("B4", "EUR"))
    diag = diagnosticar(ruta)
    assert "caso:omitir" in _por_clave(diag)
    assert diag.pendientes == ()


def test_original_no_se_modifica(tmp_path):
    ruta = _libro(tmp_path, lambda wb: _proy(wb, "c_pm", None))
    antes = ruta.read_bytes()
    diag = diagnosticar(ruta)
    destino = tmp_path / "copia.xlsx"
    completar(ruta, valores_recomendados(diag.sugerencias), destino)
    assert ruta.read_bytes() == antes
    assert destino.exists() and destino.read_bytes() != antes


def test_archivo_no_xlsx_da_e12(tmp_path):
    ruta = tmp_path / "roto.xlsx"
    ruta.write_bytes(b"esto no es un zip")
    diag = diagnosticar(ruta)
    assert any(p.codigo == "E12" for p in diag.pendientes)
    txt = tmp_path / "datos.txt"
    txt.write_text("hola")
    assert any(p.codigo == "E12" for p in diagnosticar(txt).pendientes)


def test_valor_editado_por_usuario_prevalece(tmp_path):
    ruta = _libro(tmp_path, lambda wb: _proy(wb, "c_pm", None), caso=False)
    valores = valores_recomendados(diagnosticar(ruta).sugerencias)
    valores["proyecto:c_pm"] = 1500.0
    res = _completar_y_ejecutar(tmp_path, ruta, valores)
    assert res.entradas.proyecto.c_pm == pytest.approx(1500.0)


# --- Regresiones de la revisión independiente --------------------------------------


def _trio(wb, simbolo, d, e, f, origen=None, ids=None):
    ws = wb["parametros_ia"]
    fila = _fila(ws, "A", simbolo, 6)
    ws[f"D{fila}"], ws[f"E{fila}"], ws[f"F{fila}"] = d, e, f
    if origen is not None:
        ws[f"G{fila}"] = origen
    if ids is not None:
        ws[f"H{fila}"] = ids


def test_relleno_con_origen_vacio_no_se_etiqueta_como_estudio(tmp_path):
    def editar(wb):
        _trio(wb, "rho_rev", 0.05, None, 0.2, origen="", ids=None)

    ruta = _libro(tmp_path, editar)
    diag = diagnosticar(ruta)
    sug = _por_clave(diag)["parametros_ia:rho_rev"]
    assert sug.extra["origen"] == "Supuesto declarado"
    assert sug.extra["justificacion"]


def test_valores_editados_por_el_usuario_quedan_como_supuesto(tmp_path):
    def editar(wb):
        _trio(wb, "r", None, None, None)

    ruta = _libro(tmp_path, editar)
    diag = diagnosticar(ruta)
    valores = valores_recomendados(diag.sugerencias)
    valores["parametros_ia:r"] = (0.1, 0.2, 0.3)
    res = _completar_y_ejecutar(tmp_path, ruta, valores, diag.sugerencias)
    r = res.entradas.parametros.r
    assert (r.minimo, r.esperado, r.maximo) == (0.1, 0.2, 0.3)
    assert r.origen == "Supuesto declarado" and r.ids_estudios == ()


def test_trio_desordenado_del_usuario_no_se_reordena_en_silencio(tmp_path):
    def editar(wb):
        _trio(wb, "r", None, None, None)

    ruta = _libro(tmp_path, editar)
    diag = diagnosticar(ruta)
    valores = valores_recomendados(diag.sugerencias)
    valores["parametros_ia:r"] = (0.5, 0.3, 0.1)
    with pytest.raises(ValueError):
        completar(ruta, valores, tmp_path / "salida.xlsx", diag.sugerencias)
