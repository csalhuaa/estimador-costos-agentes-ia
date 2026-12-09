"""COCOMO II.2000 Post-Architecture rating levels, in plain Spanish.

Values from the COCOMO II Model Definition Manual (2000), tables for the five
scale factors and the seventeen effort multipliers (SCED included). Used by the
web form so the user picks a level in words instead of typing a multiplier.
Pure data: no I/O.
"""

NIVELES = ("Muy bajo", "Bajo", "Nominal", "Alto", "Muy alto", "Extra alto")

#: simbolo -> (grupo, nombre corto, qué mide, {nivel: valor})
FACTORES: dict[str, tuple[str, str, str, dict[str, float]]] = {
    # Escala (exponente): valores más altos = más esfuerzo
    "PREC": ("Proyecto", "Experiencia previa con este tipo de sistema",
             "¿El equipo ya hizo sistemas parecidos? Mucha experiencia = menos esfuerzo.",
             dict(zip(NIVELES, (6.20, 4.96, 3.72, 2.48, 1.24, 0.00)))),
    "FLEX": ("Proyecto", "Flexibilidad de los requisitos",
             "¿Hay libertad para cumplir los requisitos a tu manera? Más flexible = menos esfuerzo.",
             dict(zip(NIVELES, (5.07, 4.05, 3.04, 2.03, 1.01, 0.00)))),
    "RESL": ("Proyecto", "Arquitectura y riesgos resueltos",
             "¿Cuánto del diseño y los riesgos ya está resuelto al empezar? Más resuelto = menos esfuerzo.",
             dict(zip(NIVELES, (7.07, 5.65, 4.24, 2.83, 1.41, 0.00)))),
    "TEAM": ("Equipo", "Cohesión del equipo",
             "¿Qué tan bien trabajan juntos los involucrados? Más cohesión = menos esfuerzo.",
             dict(zip(NIVELES, (5.48, 4.38, 3.29, 2.19, 1.10, 0.00)))),
    "PMAT": ("Proyecto", "Madurez del proceso",
             "¿Qué tan ordenado es el proceso de desarrollo (nivel CMMI)? Más madurez = menos esfuerzo.",
             dict(zip(NIVELES, (7.80, 6.24, 4.68, 3.12, 1.56, 0.00)))),
    # Producto
    "RELY": ("Producto", "Confiabilidad requerida",
             "¿Qué tan grave es una falla? Si afecta vidas o dinero, el esfuerzo sube.",
             {"Muy bajo": 0.82, "Bajo": 0.92, "Nominal": 1.00, "Alto": 1.10, "Muy alto": 1.26}),
    "DATA": ("Producto", "Tamaño de la base de datos",
             "Base de datos grande respecto del programa = más esfuerzo de pruebas.",
             {"Bajo": 0.90, "Nominal": 1.00, "Alto": 1.14, "Muy alto": 1.28}),
    "CPLX": ("Producto", "Complejidad del producto",
             "Lógica, cálculos, interfaces o manejo de datos complejos = más esfuerzo.",
             {"Muy bajo": 0.73, "Bajo": 0.87, "Nominal": 1.00, "Alto": 1.17, "Muy alto": 1.34, "Extra alto": 1.74}),
    "RUSE": ("Producto", "Diseño para reutilizar",
             "¿Se construye para reutilizarlo en otros proyectos? Más reutilización = más esfuerzo.",
             {"Bajo": 0.95, "Nominal": 1.00, "Alto": 1.07, "Muy alto": 1.15, "Extra alto": 1.24}),
    "DOCU": ("Producto", "Documentación exigida",
             "Más documentación obligatoria = más esfuerzo.",
             {"Muy bajo": 0.81, "Bajo": 0.91, "Nominal": 1.00, "Alto": 1.11, "Muy alto": 1.23}),
    # Plataforma
    "TIME": ("Plataforma", "Exigencia de tiempo de ejecución",
             "¿El sistema usa casi todo el procesador disponible? Más exigencia = más esfuerzo.",
             {"Nominal": 1.00, "Alto": 1.11, "Muy alto": 1.29, "Extra alto": 1.63}),
    "STOR": ("Plataforma", "Exigencia de memoria",
             "¿El sistema usa casi toda la memoria disponible? Más exigencia = más esfuerzo.",
             {"Nominal": 1.00, "Alto": 1.05, "Muy alto": 1.17, "Extra alto": 1.46}),
    "PVOL": ("Plataforma", "Cambios en la plataforma",
             "¿Cambian seguido el sistema operativo, la nube o las herramientas base? Más cambios = más esfuerzo.",
             {"Bajo": 0.87, "Nominal": 1.00, "Alto": 1.15, "Muy alto": 1.30}),
    # Personal
    "ACAP": ("Equipo", "Capacidad de los analistas",
             "Analistas más capaces = menos esfuerzo.",
             {"Muy bajo": 1.42, "Bajo": 1.19, "Nominal": 1.00, "Alto": 0.85, "Muy alto": 0.71}),
    "PCAP": ("Equipo", "Capacidad de los programadores",
             "Programadores más capaces = menos esfuerzo.",
             {"Muy bajo": 1.34, "Bajo": 1.15, "Nominal": 1.00, "Alto": 0.88, "Muy alto": 0.76}),
    "PCON": ("Equipo", "Estabilidad del equipo",
             "Poca rotación de personal = menos esfuerzo.",
             {"Muy bajo": 1.29, "Bajo": 1.12, "Nominal": 1.00, "Alto": 0.90, "Muy alto": 0.81}),
    "APEX": ("Equipo", "Experiencia en este tipo de aplicación",
             "Más años con aplicaciones parecidas = menos esfuerzo.",
             {"Muy bajo": 1.22, "Bajo": 1.10, "Nominal": 1.00, "Alto": 0.88, "Muy alto": 0.81}),
    "PLEX": ("Equipo", "Experiencia con la plataforma",
             "Más experiencia con la nube, base de datos o sistema operativo usados = menos esfuerzo.",
             {"Muy bajo": 1.19, "Bajo": 1.09, "Nominal": 1.00, "Alto": 0.91, "Muy alto": 0.85}),
    "LTEX": ("Equipo", "Experiencia con el lenguaje y herramientas",
             "Más experiencia con el lenguaje y las herramientas = menos esfuerzo.",
             {"Muy bajo": 1.20, "Bajo": 1.09, "Nominal": 1.00, "Alto": 0.91, "Muy alto": 0.84}),
    # Proyecto
    "TOOL": ("Proyecto", "Herramientas de desarrollo",
             "Herramientas modernas e integradas (IDE, CI/CD, pruebas) = menos esfuerzo.",
             {"Muy bajo": 1.17, "Bajo": 1.09, "Nominal": 1.00, "Alto": 0.90, "Muy alto": 0.78}),
    "SITE": ("Equipo", "Equipo distribuido",
             "Equipo en un mismo lugar y bien comunicado = menos esfuerzo.",
             {"Muy bajo": 1.22, "Bajo": 1.09, "Nominal": 1.00, "Alto": 0.93, "Muy alto": 0.86, "Extra alto": 0.80}),
    "SCED": ("Proyecto", "Presión de plazo",
             "Acortar el plazo normal aumenta el esfuerzo; alargarlo no lo reduce.",
             {"Muy bajo": 1.43, "Bajo": 1.14, "Nominal": 1.00, "Alto": 1.00, "Muy alto": 1.00}),
}

#: Plazo relativo (SCED%) que corresponde a cada nivel de SCED.
SCED_PCT = {"Muy bajo": 75.0, "Bajo": 85.0, "Nominal": 100.0, "Alto": 130.0, "Muy alto": 160.0}

GRUPOS = ("Equipo", "Producto", "Plataforma", "Proyecto")
ESCALA = ("PREC", "FLEX", "RESL", "TEAM", "PMAT")


def nivel_de(simbolo: str, valor: float) -> str:
    """Closest level name for a numeric value (Nominal when unknown)."""
    tabla = FACTORES[simbolo][3]
    return min(tabla, key=lambda n: (abs(tabla[n] - float(valor)), n != "Nominal"))


def efecto_relativo(valores: dict[str, float], size_ksloc: float | None, B: float = 0.91) -> float:
    """Effort relative to an all-nominal project (1.0 = typical).

    effort ∝ Size^(B + 0.01·ΣSF) · ΠEM, so the ratio to nominal is
    Size^(0.01·(ΣSF − ΣSF_nominal)) · ΠEM. Without a size we use 10 KSLOC.
    """
    size = size_ksloc if size_ksloc and size_ksloc > 0 else 10.0
    delta_sf = sum(valores[s] - FACTORES[s][3]["Nominal"] for s in ESCALA)
    producto = 1.0
    for simbolo, (_, _, _, tabla) in FACTORES.items():
        if simbolo not in ESCALA:
            producto *= valores.get(simbolo, tabla["Nominal"])
    return size ** (0.01 * delta_sf) * producto
