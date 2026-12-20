#!/usr/bin/env python3
"""Genera los diccionarios del transpilador en docs/.

    python3 scripts/generar_diccionarios.py              los regenera
    python3 scripts/generar_diccionarios.py --comprobar  falla si están desactualizados

- docs/DICCIONARIO_PYTHON.md: cada palabra de Python y cómo se dice en
  español telegráfico (con todos sus sinónimos).
- docs/DICCIONARIO_TERMINAL.md: cada orden de la terminal y la frase en
  español que la sustituye.

Todo sale del propio programa (las formas y los ejemplos de cada entrada),
así que siempre coincide con lo que de verdad entiende; las pruebas
comprueban esos ejemplos. El transpilador nunca enseña el código mientras
se usa: estos diccionarios son solo una referencia para quien tenga
curiosidad por saber qué hay por dentro.
"""

from __future__ import annotations

import os
import re
import sys
import unicodedata
from typing import Callable, Dict, List

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

from transpilador import motor  # noqa: E402
from transpilador.contexto import Contexto  # noqa: E402
from transpilador.python_es.diccionario import cargar  # noqa: E402
from transpilador.python_es.formas import MACROS_PY  # noqa: E402
from transpilador.reglas import categorias, todas_las_reglas  # noqa: E402

DOCS = os.path.join(RAIZ, "docs")
AVISO = "<!-- Archivo generado por scripts/generar_diccionarios.py: no lo edites a mano. -->"


def _celda(texto: str) -> str:
    """Texto para una celda de tabla Markdown."""
    return texto.replace("\n", " ⏎ ").replace("|", "\\|")


def _codigo(texto: str) -> str:
    """Código en una celda (con las barras | escapadas)."""
    texto = _celda(texto)
    return "`%s`" % texto if "`" not in texto else "<code>%s</code>" % texto


#: Las formas se escriben sin tildes (al comparar da igual), pero aquí se
#: enseñan con ellas. Solo palabras cuya tilde no cambia el sentido: nunca
#: si/sí, que/qué, como/cómo, el/él, tu/tú, mi/mí, de/dé, cual/cuál,
#: donde/dónde, cuanto/cuánto, quien/quién, esta/está, este/esté, aun/aún,
#: solo, termino/término, continua/continúa, llego/llegó...
_CON_TILDE = """
    además agrégale ahí algún allá allí alfabéticamente alfanumérica
    alfanuméricas alfanumérico alfanuméricos ángulo antepenúltima antepenúltimo
    aquí armónica armónico asegúrate así atrás añade añádele añádeme añadir
    bolígrafo bórrale cámara cámbiale capicúa capicúas carácter círculo código
    colócate común constrúyete conviértete cronómetro cuántas cuántos cúbica
    cuadrícula cuéntame decágono décima décimo déjalo demás desplázate después
    detrás día días dígito dígitos dirígete disfrázate dodecágono elimínale
    eneágono enseña enséñame enseñar equilátero escóndete España español están
    estén estadístico estándar geométrica geométrico guárdalo heptágono hexágono
    índice iníciate lánzalo lápiz librería línea líneas llámala llámalo
    llamándola llamándolo mándale más máxima máximo mayúscula mayúsculas método
    mínimo minúscula minúsculas módulo muéstrame muéstrate muévete múltiplo nació
    ningún nonágono número números octágono octógono ocúltate oriéntate palíndroma
    palíndromo palíndromos parámetros pasándole pentágono penúltima penúltimo
    pequeño pídele píxel píxeles polígono posiciónate pregúntale propágalo
    quédate quítale quitándole radián raíz rapidísimo rápido rápida recorrió
    rectángulo relánzalo rellénala rellénalo renglón réstale restándole revés
    rompió salió según semicírculo séptima séptimo será serán símbolo símbolos
    simétrica sitúate súmale sumándole también típica título todavía
    transfórmate triángulo última últimas último últimos vacía vacías vacío
    vacíos vuélvete
"""
#: Palabras que acaban en «ion» y no llevan tilde (son de una sílaba).
_ION_SIN_TILDE = {"ion", "guion", "pion", "prion"}


def _sin_tildes(palabra: str) -> str:
    descompuesta = unicodedata.normalize("NFD", palabra.lower())
    return "".join(c for c in descompuesta if not unicodedata.combining(c))


_TILDES = {_sin_tildes(p): p for p in _CON_TILDE.split()}


def _con_tildes(texto: str) -> str:
    """Pone las tildes que faltan en las palabras de una forma (solo al enseñarla)."""

    def cambiar(m: "re.Match[str]") -> str:
        palabra = m.group(0)
        clave = _sin_tildes(palabra)
        nueva = _TILDES.get(clave)
        if nueva is None and clave.endswith("ion") and clave not in _ION_SIN_TILDE and len(clave) > 4:
            nueva = palabra[:-3].lower() + "ión"  # función, posición, versión, unión...
        if nueva is None:
            return palabra
        return nueva[0].upper() + nueva[1:] if palabra[0].isupper() else nueva

    return re.sub(r"[^\W\d_]+", cambiar, texto)


def _forma_legible(forma: str) -> str:
    """``(cuanto es|calcula) {x:expr}`` → ``cuánto es / calcula ‹x›`` (con tildes)."""
    texto = re.sub(r"\{([A-Za-z_]\w*)(?::[a-z]+)?\}", r"‹\1›", forma)

    def macro(m: "re.Match[str]") -> str:
        alternativas = MACROS_PY.get(m.group(1))
        if not alternativas:
            return m.group(0)
        return " ".join(alternativas[0]) + "…"

    texto = re.sub(r"<([a-z_][a-z0-9_]*)>", macro, texto)
    texto = texto.replace("|", " / ")
    return _con_tildes(re.sub(r"\s+", " ", texto).strip())


def _formas(formas: List[str], cuantas: int = 4) -> str:
    vistas: List[str] = []
    for forma in formas:
        legible = _forma_legible(forma)
        if legible not in vistas:
            vistas.append(legible)
    resto = len(vistas) - cuantas
    texto = "<br>".join(_celda(f) for f in vistas[:cuantas])
    if resto > 0:
        texto += "<br>(y %d forma%s más)" % (resto, "s" if resto > 1 else "")
    return texto


def diccionario_python() -> str:
    dic = cargar()
    categorias_py: List[str] = []
    for entrada in dic.entradas:
        if entrada.categoria not in categorias_py:
            categorias_py.append(entrada.categoria)
    visibles = [e for e in dic.entradas if e.descripcion and e.ejemplos]
    partes = [
        "# Diccionario de Python en español telegráfico",
        "",
        AVISO,
        "",
        "Cada palabra de Python tiene su forma en español, y casi siempre varias:"
        " `range` puede ser «rango», «entre», «de 1 a 10» o «desde 1 hasta 10»."
        " Se escribe como un telegrama: frases cortas, sin adornos.",
        "",
        "Hay %d entradas. Para leer las tablas:" % len(visibles),
        "",
        "- **‹x›** es el sitio de lo tuyo: un número, un texto, una variable...",
        "- **[palabra]** se puede poner o quitar: «muestra [el] total».",
        "- **a / b** son sinónimos: vale cualquiera.",
        "- **palabra…** admite todos los sinónimos de la [tabla de sinónimos](#sinonimos).",
        "- Da igual escribir con tildes o sin ellas, en mayúsculas o en minúsculas.",
        "",
        "En la terminal se escribe con `python_` delante (`python_muestra hola`), o"
        " dentro de un programa `.es` que se ejecuta con «ejecuta programa.es».",
        "",
        "## Índice",
        "",
    ]
    for categoria in categorias_py:
        partes.append("- [%s](#%s)" % (categoria, _ancla(categoria)))
    partes.append("- [Sinónimos](#sinonimos)")
    for categoria in categorias_py:
        entradas = [e for e in visibles if e.categoria == categoria]
        if not entradas:
            continue
        partes += ["", '<a id="%s"></a>' % _ancla(categoria), "", "## %s" % categoria, ""]
        partes += ["| Python | Cómo se dice | Ejemplo | Qué hace |", "|---|---|---|---|"]
        for entrada in entradas:
            ejemplo = " · ".join("«%s»" % _celda(f) for f, _ in entrada.ejemplos[:2])
            partes.append(
                "| %s | %s | %s | %s |"
                % (_codigo(entrada.python), _formas(entrada.formas), ejemplo, _celda(entrada.descripcion))
            )
    partes += [
        "",
        '<a id="sinonimos"></a>',
        "",
        "## Sinónimos",
        "",
        "Donde una forma pone «palabra…», vale cualquiera de estas:",
        "",
        "| Grupo | Palabras que valen |",
        "|---|---|",
    ]
    for nombre in sorted(MACROS_PY):
        palabras: List[str] = []
        for alternativa in MACROS_PY[nombre]:
            legible = _con_tildes(" ".join(alternativa))
            if legible not in palabras:
                palabras.append(legible)
        partes.append("| %s… | %s |" % (palabras[0], _celda(", ".join(palabras))))
    return "\n".join(partes) + "\n"


def diccionario_terminal() -> str:
    reglas = [r for r in todas_las_reglas() if r.en_ayuda and r.ejemplos]
    ctx = Contexto.para_pruebas()
    todas = todas_las_reglas()

    def comando_de(frase: str) -> str:
        coincidencia = motor.traducir(frase, todas, ctx)
        return coincidencia.comando if coincidencia else "?"

    partes = [
        "# Diccionario de la terminal en español",
        "",
        AVISO,
        "",
        "Cada orden de la terminal tiene su frase en español. Basta con escribir"
        " la frase: el transpilador la entiende y la hace, sin enseñar la orden.",
        "Esta tabla es solo para curiosos: dice qué orden hay detrás de cada frase.",
        "",
        "Hay %d tipos de frase. Cada una se puede decir de muchas formas: da igual"
        " usar mayúsculas o tildes, poner artículos (el, la, los...) o añadir «por favor»."
        % len(reglas),
        "Las órdenes son las de Linux con `apt`; en macOS, Termux y otros sistemas"
        " algunas cambian solas.",
        "",
        "## Índice",
        "",
    ]
    for categoria, titulo, _ in categorias():
        partes.append("- [%s](#%s)" % (titulo, categoria))
    for categoria, titulo, descripcion in categorias():
        de_aqui = [r for r in reglas if r.categoria == categoria]
        if not de_aqui:
            continue
        partes += ["", '<a id="%s"></a>' % categoria, "", "## %s" % titulo, "", descripcion, ""]
        partes += ["| En español | Otras formas de decirlo | Qué hace | Orden de la terminal |", "|---|---|---|---|"]
        for regla in de_aqui:
            frase, esperado = regla.ejemplos[0]
            comando = esperado if esperado is not None else comando_de(frase)
            otras = "<br>".join("«%s»" % _celda(f) for f, _ in regla.ejemplos[1:3])
            partes.append(
                "| «%s» | %s | %s | %s |" % (_celda(frase), otras, _celda(regla.descripcion), _codigo(comando))
            )
    return "\n".join(partes) + "\n"


def _ancla(texto: str) -> str:
    from transpilador.normalizar import normalizar

    return re.sub(r"[^a-z0-9]+", "-", normalizar(texto)).strip("-")


ARCHIVOS: Dict[str, Callable[[], str]] = {
    "DICCIONARIO_PYTHON.md": diccionario_python,
    "DICCIONARIO_TERMINAL.md": diccionario_terminal,
}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    comprobar = "--comprobar" in argv
    desactualizados = []
    for nombre, generar in ARCHIVOS.items():
        ruta = os.path.join(DOCS, nombre)
        contenido = generar()
        if comprobar:
            try:
                with open(ruta, encoding="utf-8") as archivo:
                    actual = archivo.read()
            except OSError:
                actual = ""
            if actual != contenido:
                desactualizados.append(nombre)
            continue
        os.makedirs(DOCS, exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(contenido)
        print("Generado docs/%s" % nombre)
    if comprobar:
        if desactualizados:
            print(
                "Desactualizado: %s. Ejecuta: python3 scripts/generar_diccionarios.py"
                % ", ".join("docs/" + n for n in desactualizados)
            )
            return 1
        print("Los diccionarios de docs/ están al día.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
