"""Pruebas de modelo.interpretacion: exactitud del texto frente al modelo."""

import re
from dataclasses import replace
from pathlib import Path

import openpyxl
import pytest

from modelo.adopcion import costo_adopcion
from modelo.economia import evaluar
from modelo.interpretacion import interpretar
from modelo.pipeline import ejecutar

CASO_REAL = Path(__file__).resolve().parent.parent / "datos" / "caso_real_entradas.xlsx"


def _crear(destino, **trios):
    wb = openpyxl.load_workbook(CASO_REAL)
    ws = wb["parametros_ia"]
    for fila in range(6, 15):
        simbolo = ws.cell(fila, 1).value
        if simbolo in trios:
            for col, valor in zip((4, 5, 6), trios[simbolo]):
                ws.cell(fila, col).value = valor
    wb.save(destino)
    return ejecutar(destino)


@pytest.fixture(scope="module")
def real():
    return ejecutar(CASO_REAL)


@pytest.fixture(scope="module")
def casos(tmp_path_factory):
    d = tmp_path_factory.mktemp("interp")
    return {
        "real": ejecutar(CASO_REAL),
        "robusto": _crear(d / "robusto.xlsx", r=(0.5, 0.6, 0.7)),
        "no_robusto": _crear(d / "no_robusto.xlsx", r=(0.03, 0.10, 0.30)),
        "no_conviene": _crear(d / "no_conviene.xlsx", r=(0.02, 0.04, 0.06)),
    }


@pytest.fixture(params=["real", "robusto", "no_robusto", "no_conviene"])
def res(request, casos):
    return casos[request.param]


def _esperado(res):
    return next(e for e in res.decision.escenarios if e.nombre == "esperado")


def _usd(x):
    return f"US$ {abs(x):,.0f}".replace(",", " ")


def _textos(i):
    out = [i.titular, i.resumen, *i.cambiaria, *i.recomendaciones]
    for p in i.pasos:
        out += [p.titulo, p.cifra, p.texto]
    out += [n for n, _ in i.componentes_costo]
    return out


def test_casos_cubren_las_tres_situaciones(casos):
    assert casos["real"].decision.veredicto == "conviene" and not casos["real"].decision.robusta
    assert casos["robusto"].decision.veredicto == "conviene" and casos["robusto"].decision.robusta
    assert casos["no_robusto"].decision.veredicto == "no conviene" and not casos["no_robusto"].decision.robusta
    assert casos["no_conviene"].decision.veredicto == "no conviene" and casos["no_conviene"].decision.robusta


def test_veredicto_y_titular(res):
    i = interpretar(res)
    assert i.conviene == (res.decision.veredicto == "conviene")
    assert i.titular.startswith("Sí conviene" if i.conviene else "No conviene")


def test_ganas_es_ahorro_bruto_y_horas_ahorradas(res):
    i = interpretar(res)
    e = _esperado(res)
    b = res.base
    assert i.ganas == pytest.approx(b.C_trad * res.entradas.proyecto.f * e.valores.r)
    assert i.ganas == pytest.approx(b.H_trad * e.valores.r * b.t_h)
    assert i.ganas == pytest.approx(e.resultado.ahorro_bruto)


def test_cuesta_y_componentes(res):
    i = interpretar(res)
    e = _esperado(res)
    b = res.base
    assert i.cuesta == pytest.approx(e.costos.C_fijo + e.costos.u * b.H_trad * (1 - e.valores.r))
    assert i.cuesta == pytest.approx(costo_adopcion(e.costos, b, e.valores.r))
    assert sum(v for _, v in i.componentes_costo) == pytest.approx(i.cuesta)
    comp = dict(i.componentes_costo)
    assert comp["Licencias"] == pytest.approx(e.costos.C_lic)
    assert comp["Capacitación"] == pytest.approx(e.costos.C_cap)
    assert comp["Integración"] == pytest.approx(e.costos.C_int)


def test_balance_es_ahorro_neto(res):
    i = interpretar(res)
    e = _esperado(res)
    assert i.ganas - i.cuesta == pytest.approx(e.resultado.ahorro_neto)
    paso = i.pasos[2]
    assert paso.cifra.endswith(_usd(e.resultado.ahorro_neto))
    assert paso.cifra[0] in "+−"
    assert (paso.cifra[0] == "+") == i.conviene
    assert paso.tono == ("pos" if i.conviene else "neg")


def test_resumen_contiene_importes_formateados(res):
    i = interpretar(res)
    e = _esperado(res).resultado
    assert _usd(e.ahorro_bruto) in i.resumen
    assert _usd(e.C_adop) in i.resumen
    assert _usd(e.ahorro_neto) in i.resumen
    pct = f"{abs(e.ahorro_neto) / res.base.C_trad * 100:.1f} %".replace(".", ",")
    assert pct in i.resumen
    assert _usd(e.ahorro_bruto) in i.pasos[0].texto
    assert i.pasos[1].cifra == _usd(e.C_adop)
    assert _usd(e.ahorro_bruto) == i.pasos[0].cifra


def test_hay_cinco_pasos_en_orden(res):
    i = interpretar(res)
    assert len(i.pasos) == 5
    assert [p.titulo.split(" · ")[-1] for p in i.pasos[:4]] == [
        "Lo que ganas", "Lo que cuesta usarlos", "El balance", "El punto de equilibrio"]
    assert i.pasos[4].titulo == "5 · ¿Qué tan seguro es?"


def test_paso1_horas(res):
    e = _esperado(res)
    b = res.base
    txt = interpretar(res).pasos[0].texto
    assert f"{b.H_trad:,.0f}".replace(",", " ") + " h" in txt
    assert f"{b.H_trad * e.valores.r:,.0f}".replace(",", " ") + " h" in txt
    assert f"{res.entradas.proyecto.f * 100:.0f} %" in txt


def test_paso2_fijo_mas_uso(res):
    e = _esperado(res)
    txt = interpretar(res).pasos[1].texto
    assert _usd(e.costos.C_fijo) in txt
    assert _usd(e.resultado.C_adop - e.costos.C_fijo) in txt
    restantes = res.base.H_trad * (1 - e.valores.r)
    assert f"{restantes:,.0f}".replace(",", " ") + " h" in txt


def test_r_estrella_umbral_neto_cero(res):
    """Con r = r* el balance neto es ~0 (usando las funciones del modelo)."""
    e = _esperado(res)
    r_star = e.resultado.r_estrella
    v = replace(e.valores, r=r_star)
    neto = evaluar(res.base, res.entradas.proyecto.f, v, e.costos).ahorro_neto
    assert neto == pytest.approx(0, abs=1e-6)
    i = interpretar(res)
    assert f"{r_star * 100:.0f} %" in i.pasos[3].texto
    assert i.pasos[3].cifra == f"{r_star * 100:.0f} % mínimo"


def test_paso4_direccion_margen(res):
    i = interpretar(res)
    e = _esperado(res).resultado
    assert ("por encima" in i.pasos[3].texto) == (e.margen >= 0)
    assert ("por debajo" in i.pasos[3].texto) == (e.margen < 0)
    assert (i.pasos[3].tono == "pos") == (e.margen >= 0)
    assert e.margen >= 0 if i.conviene else e.margen < 0


def test_cambiaria_coherente_con_decision(res):
    i = interpretar(res)
    e = _esperado(res)
    r_star = e.resultado.r_estrella
    assert i.cambiaria[0].startswith("Dejaría de convenir" if i.conviene else "Convendría")
    assert f"{r_star * 100:.0f} %" in i.cambiaria[0]
    # Comprobacion logica: por encima/debajo de r* el signo coincide con la frase.
    f = res.entradas.proyecto.f
    for r_test, espera_positivo in ((r_star + 0.01, True), (r_star - 0.01, False)):
        v = replace(e.valores, r=min(max(r_test, 0), 1))
        if 0 <= r_test <= 1:
            neto = evaluar(res.base, f, v, e.costos).ahorro_neto
            assert (neto > 0) == espera_positivo
    assert _usd(e.resultado.ahorro_bruto) in i.cambiaria[1]
    assert _usd(e.resultado.C_adop) in i.cambiaria[1]


def test_sensibilidad_rango_y_giro(res):
    i = interpretar(res)
    d = res.decision
    top = d.sensibilidad[0]
    neto = _esperado(res).resultado.ahorro_neto
    linea = i.cambiaria[-1]
    lo, hi = sorted((neto + top.efecto_bajo, neto + top.efecto_alto))
    assert _usd(lo) in linea and _usd(hi) in linea
    assert f"±{d.x_pct:.0f} %" in linea
    cambia = (lo > 0) != (hi > 0) or (neto > 0) != (lo > 0)
    assert ("basta eso para cambiar la decisión" in linea) == cambia


def test_sensibilidad_giro_real_se_marca(casos):
    # Caso real: r +/-20 % cruza el cero (de -4 914 a +10 106 en neto), y el neto actual es > 0.
    linea = interpretar(casos["real"]).cambiaria[-1]
    assert "basta eso para cambiar la decisión" in linea
    # Caso robusto: el mismo rango queda siempre positivo.
    assert "basta eso" not in interpretar(casos["robusto"]).cambiaria[-1]


def test_seguridad_coincide_con_robusta(res):
    i = interpretar(res)
    p = i.pasos[4]
    pes, opt = (
        next(e for e in res.decision.escenarios if e.nombre == n).resultado.ahorro_neto
        for n in ("pesimista", "optimista")
    )
    assert _usd(pes) in p.texto and _usd(opt) in p.texto
    if res.decision.robusta:
        assert p.cifra == "3 de 3 escenarios"
        assert p.texto.startswith("Los tres escenarios coinciden")
        assert p.tono == "pos"
    else:
        assert p.cifra in ("1 de 3 escenarios", "2 de 3 escenarios")
        assert p.texto.startswith("Solo ")
        assert p.tono == "neutro"
    n_ok = sum((e.resultado.ahorro_neto > 0) == i.conviene for e in res.decision.escenarios)
    assert p.cifra.startswith(str(n_ok))


def test_recomendaciones_piloto_si_no_robusto(res):
    i = interpretar(res)
    union = " ".join(i.recomendaciones).lower()
    if res.decision.robusta:
        assert "piloto" not in union
    else:
        assert "piloto" in union


def test_recomendacion_robusta(casos):
    assert "Adelante" in interpretar(casos["robusto"]).recomendaciones[0]
    assert "no conviene" in interpretar(casos["no_conviene"]).recomendaciones[0]
    assert "No lo descartes" in interpretar(casos["no_robusto"]).recomendaciones[0]


def test_mayor_costo_recomendacion_coincide(res):
    i = interpretar(res)
    mayor = max(i.componentes_costo, key=lambda x: x[1])[0]
    clave = {"Licencias": "licencias", "Capacitación": "capacitación"}.get(mayor, "revisar y corregir")
    assert any(clave in r for r in i.recomendaciones)


def test_asistidos_agrega_recomendacion(res):
    sin = interpretar(res)
    con = interpretar(res, asistidos=3)
    assert len(con.recomendaciones) == len(sin.recomendaciones) + 1
    assert "valor(es) recomendados" in con.recomendaciones[-1]
    assert "3" in con.recomendaciones[-1]
    assert not any("recomendados" in r for r in sin.recomendaciones)


@pytest.mark.parametrize("asistidos", [0, 2])
def test_textos_limpios(res, asistidos):
    for t in _textos(interpretar(res, asistidos)):
        assert "{" not in t and "}" not in t, t
        assert "None" not in t, t
        assert not re.search(r",\s*\.", t), t
        assert not re.search(r" {2,}", t), t
        assert t == t.strip() and t
        assert not t.rstrip().endswith(","), t


def test_sin_nan_ni_inf(res):
    for t in _textos(interpretar(res)):
        assert not re.search(r"\b(nan|inf)\b", t, re.IGNORECASE), t


def test_coma_decimal_espanola(res):
    i = interpretar(res)
    textos = " ".join(_textos(i))
    # Porcentajes y cantidades: nunca punto decimal junto a % o a US$.
    assert not re.search(r"\d\.\d+ %", textos)
    assert not re.search(r"US\$ [\d ]*\.\d", textos)
    assert re.search(r"\d,\d %", i.resumen)  # porcentaje con coma
    assert re.search(r"US\$ \d,\d\d por cada", i.pasos[1].texto)  # costo por hora con coma
    assert re.search(r"US\$ \d+,\d\d la hora", i.pasos[0].texto)


def test_miles_con_espacio(res):
    # Ningun importe usa coma de miles.
    for t in _textos(interpretar(res)):
        assert not re.search(r"US\$ \d{1,3},\d{3}\b", t), t


def test_balance_rbc(res):
    e = _esperado(res).resultado
    txt = interpretar(res).pasos[2].texto
    assert f"US$ {e.rbc:.2f}".replace(".", ",") in txt
    if res.decision.veredicto == "conviene":
        assert e.rbc > 1
        assert "Ganas más de lo que gastas" in txt
    else:
        assert e.rbc < 1
        assert "Gastas más de lo que ganas" in txt


def test_interpretacion_es_inmutable_y_determinista(real):
    a, b = interpretar(real), interpretar(real)
    assert a == b
    with pytest.raises(Exception):
        a.titular = "x"



def test_r_estrella_imposible_no_se_presenta_como_porcentaje_mayor_a_100(tmp_path):
    res = _crear(tmp_path / "lic.xlsx", p_lic=(5000, 6000, 7000))
    assert _esperado(res).resultado.r_estrella > 1
    i = interpretar(res)
    assert "580 %" not in i.pasos[3].texto and "580 %" not in i.cambiaria[0]
