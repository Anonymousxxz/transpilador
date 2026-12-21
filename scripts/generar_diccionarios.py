#!/usr/bin/env python3
"""Genera los diccionarios del transpilador en docs/.

    python3 scripts/generar_diccionarios.py              los regenera
    python3 scripts/generar_diccionarios.py --comprobar  falla si están desactualizados

docs/DICCIONARIO.md: qué se puede hacer y cómo se dice cada cosa, solo en
español. Empieza por las reglas para juntar órdenes (la coma, los bloques,
«ella» y «ahí»...) y unas recetas para automatizar; luego viene todo lo que
sabe hacer, por temas.

docs/DICCIONARIO_PYTHON.md: cada palabra de Python y cómo se dice en español
telegráfico (con todos sus sinónimos).

docs/HERRAMIENTAS.md: lo que se le puede pedir a la fábrica de herramientas
(cada pieza con sus ejemplos, cómo se dice cuándo y los programas completos).

Todo sale del propio programa (las formas y los ejemplos de cada entrada),
así que siempre coincide con lo que de verdad entiende; las pruebas
comprueban esos ejemplos, y también los de las reglas y las recetas de aquí
abajo (lo que enseñan y los archivos que dejan). El transpilador nunca
enseña el código mientras se usa: el diccionario de Python es solo una
referencia para quien tenga curiosidad por saber qué hay por dentro.
"""

from __future__ import annotations

import os
import re
import sys
import unicodedata
from typing import Callable, Dict, List, NamedTuple, Tuple

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

from transpilador.normalizar import normalizar  # noqa: E402
from transpilador.python_es.diccionario import cargar  # noqa: E402
from transpilador.python_es.formas import MACROS_PY  # noqa: E402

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
    aquí armónica armónico asegúrate así asíncrona asíncrono atrás añade añádele añádeme añadir
    bolígrafo bórrale cámara cámbiale capicúa capicúas carácter círculo código
    colócate común constrúyete conviértete cronómetro cuántas cuántos cúbica
    cuadrícula cuéntame decágono décima décimo déjalo demás desplázate después
    decórala decóralo detrás día días dígito dígitos dirígete disfrázate dodecágono elimínale
    eneágono enseña enséñame enseñar equilátero escóndete España español están
    estén estadístico estándar estática estático geométrica geométrico guárdalo heptágono hexágono
    índice iníciate lánzalo lápiz librería línea líneas llámala llámalo
    llamándola llamándolo mándale más máxima máximo mayúscula mayúsculas método
    mínimo minúscula minúsculas módulo muéstrame muéstrate muévete múltiplo nació
    ningún nonágono número números octágono octógono ocúltate oriéntate palíndroma
    palíndromo palíndromos parámetros pasándole patrón pentágono penúltima penúltimo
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
    categorias_py = _categorias(dic)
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
        "Se escribe tal cual en la consola del español telegráfico (`transpilador --consola`), o dentro"
        " de un programa `.es` que se ejecuta con «ejecuta programa.es».",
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
    partes += _sinonimos()
    return "\n".join(partes) + "\n"


def _sinonimos() -> List[str]:
    """La tabla de sinónimos: lo que vale donde una forma pone «palabra…»."""
    partes = [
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
    return partes


def _categorias(dic) -> List[str]:
    """Los temas, en el orden en que salen las entradas."""
    categorias: List[str] = []
    for entrada in dic.entradas:
        if entrada.categoria not in categorias:
            categorias.append(entrada.categoria)
    return categorias


def _ancla(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalizar(texto)).strip("-")


# ---------------------------------------------------------------------------
# docs/DICCIONARIO.md: qué puedo hacer y cómo se dice (sin nada de Python)
# ---------------------------------------------------------------------------


class Ejemplo(NamedTuple):
    """Un ejemplo de cómo se escribe. Las pruebas lo hacen en una carpeta vacía."""

    #: Lo que se escribe en la consola. Si son varias órdenes, una en cada línea.
    frase: str
    #: Qué pasa, contado en español.
    hace: str
    #: Lo que sale en la pantalla, tal cual ("" si no sale nada). Cuando pregunta algo,
    #: sale la pregunta con lo que se contesta detrás, como en la terminal.
    ensena: str = ""
    #: Todo lo que queda en la carpeta al acabar (las carpetas, con «/» al final).
    quedan: Tuple[str, ...] = ()
    #: Lo que se contesta cuando pregunta algo.
    respuestas: Tuple[str, ...] = ()


class Regla(NamedTuple):
    titulo: str
    texto: str
    ejemplos: Tuple[Ejemplo, ...]


class Receta(NamedTuple):
    """Un programa de varias líneas. Las pruebas lo ejecutan entero en una carpeta vacía."""

    titulo: str
    texto: str
    programa: str
    #: Lo que sale en la pantalla, tal cual (con las preguntas y lo que se contesta).
    ensena: str = ""
    #: Todo lo que queda en la carpeta al acabar (las carpetas, con «/» al final).
    quedan: Tuple[str, ...] = ()
    #: Los archivos (vacíos) que hay en la carpeta antes de empezar.
    hay: Tuple[str, ...] = ()
    #: Lo que contesta la persona cuando el programa le pregunta.
    respuestas: Tuple[str, ...] = ()


REGLAS: Tuple[Regla, ...] = (
    Regla(
        "Uno detrás de otro: la coma",
        "La coma separa los pasos y dice el orden: primero se hace lo primero y, cuando ha terminado,"
        " lo siguiente. El punto y coma, el punto, «luego», «después» y «y luego» hacen lo mismo."
        " En un programa, cada línea es también un paso.",
        (
            Ejemplo(
                "crea carpeta prueba, crea 1.txt",
                "Crea la carpeta «prueba» y, cuando ya está, el archivo «1.txt» en la carpeta en la que estás.",
                quedan=("1.txt", "prueba/"),
            ),
            Ejemplo("muestra hola, muestra adiós", "Enseña «hola» y después «adiós».", "hola\nadiós"),
            Ejemplo(
                "muestra hola; muestra adiós. muestra fin",
                "El punto y coma y el punto también separan pasos.",
                "hola\nadiós\nfin",
            ),
            Ejemplo(
                "muestra hola y luego muestra adiós",
                "Con «luego», «después» o «y luego» se escribe como se habla.",
                "hola\nadiós",
            ),
        ),
    ),
    Regla(
        "Lo de antes: ella, ahí, él",
        "No hace falta repetir los nombres. «ella», «esa», «ahí», «allí» y «dentro» son la última carpeta"
        " que has nombrado; «él» y «ese», el último archivo. Vale en la misma frase y en las líneas"
        " siguientes de un programa. En la consola cada frase empieza de cero: lo nombrado en otra frase no"
        " cuenta.",
        (
            Ejemplo(
                "crea la carpeta prueba, entra en ella, crea 1.txt",
                "Crea «prueba», entra en ella y crea «1.txt» dentro.",
                quedan=("prueba/", "prueba/1.txt"),
            ),
            Ejemplo(
                "crea la carpeta prueba y entra, crea 1.txt",
                "«entra» a secas entra en la última carpeta.",
                quedan=("prueba/", "prueba/1.txt"),
            ),
            Ejemplo(
                "crea la carpeta fotos, crea a.jpg ahí",
                "Crea «a.jpg» dentro de «fotos».",
                quedan=("fotos/", "fotos/a.jpg"),
            ),
            Ejemplo(
                "crea notas.txt, escribe hola en él, muestra el contenido de él",
                "Escribe «hola» en «notas.txt» y enseña lo que tiene.",
                "hola",
                ("notas.txt",),
            ),
            Ejemplo(
                "crea la carpeta prueba\ncrea 1.txt ahí",
                "En dos frases de la consola, «ahí» no se acuerda de «prueba»: cada frase empieza de cero.",
                "No sé qué carpeta es «ahí»: no se ha nombrado ninguna antes en la misma orden (cada línea empieza de"
                " cero). Di su nombre, por ejemplo: «crea 1.txt en prueba».\n"
                "Escribe «ayuda» para ver lo que sé hacer, o pregúntame: cómo ordeno una lista",
                ("prueba/",),
            ),
        ),
    ),
    Regla(
        "Varios a la vez",
        "Si después de una coma no viene una orden nueva, la coma no separa pasos: junta cosas, y la"
        " orden se hace con cada una, en orden. Con «y» pasa lo mismo.",
        (
            Ejemplo("crea 1.txt, 2.txt y 3.txt", "Crea los tres archivos.", quedan=("1.txt", "2.txt", "3.txt")),
            Ejemplo("crea las carpetas a, b y c", "Crea las tres carpetas.", quedan=("a/", "b/", "c/")),
            Ejemplo(
                "crea la carpeta fotos, crea a.jpg y b.jpg en ella",
                "Crea los dos archivos dentro de «fotos».",
                quedan=("fotos/", "fotos/a.jpg", "fotos/b.jpg"),
            ),
        ),
    ),
    Regla(
        "Dónde se hace",
        "Lo que creas va a la carpeta en la que estás. Para que vaya a otra, dilo con «en» o «dentro de»."
        " «entra en …» cambia de carpeta y «vuelve atrás» (o «sal de la carpeta») sale a la de arriba.",
        (
            Ejemplo(
                "crea la carpeta prueba, crea 1.txt en prueba",
                "Crea «1.txt» dentro de «prueba».",
                quedan=("prueba/", "prueba/1.txt"),
            ),
            Ejemplo(
                "crea la carpeta fotos en prueba",
                "Crea «prueba», si no está, y dentro la carpeta «fotos».",
                quedan=("prueba/", "prueba/fotos/"),
            ),
            Ejemplo(
                "crea la carpeta prueba, entra en ella, crea 1.txt, vuelve atrás, crea 2.txt",
                "«1.txt» queda dentro de «prueba», y «2.txt», fuera.",
                quedan=("2.txt", "prueba/", "prueba/1.txt"),
            ),
            Ejemplo(
                "crea a.txt, crea b.txt, muestra los archivos",
                "Enseña lo que hay en la carpeta, un nombre en cada línea.",
                "a.txt\nb.txt",
                ("a.txt", "b.txt"),
            ),
        ),
    ),
    Regla(
        "Nombres que cambian: {n}",
        "En un nombre, «{n}» se cambia por lo que vale «n» en ese momento (vale con cualquier variable)."
        " Así, con un «para cada», se crean muchos archivos o carpetas de una vez.",
        (
            Ejemplo(
                "para cada n de 1 a 3, crea el archivo {n}.txt",
                "Crea «1.txt», «2.txt» y «3.txt».",
                quedan=("1.txt", "2.txt", "3.txt"),
            ),
            Ejemplo(
                "para cada n de 1 a 3, crea la carpeta dia{n}",
                "Crea «dia1», «dia2» y «dia3».",
                quedan=("dia1/", "dia2/", "dia3/"),
            ),
        ),
    ),
    Regla(
        "Hasta dónde llega un bloque",
        "«si», «repite», «para cada», «mientras» y «bucle» abren un bloque: pasos que se hacen solo si"
        " se cumple algo, o una y otra vez. Sin paréntesis, el bloque llega hasta el final de la línea"
        " y todos los pasos que siguen están dentro. Con paréntesis, el bloque acaba en el paréntesis"
        " y lo de después se hace una sola vez, al acabar.",
        (
            Ejemplo(
                "para cada n de 1 a 2, muestra n, muestra fin",
                "Sin paréntesis: «muestra fin» está dentro del bloque y se repite.",
                "1\nfin\n2\nfin",
            ),
            Ejemplo(
                "para cada n de 1 a 2 (muestra n), muestra fin",
                "Con paréntesis: «muestra fin» va después, una sola vez.",
                "1\n2\nfin",
            ),
            Ejemplo(
                "x vale 1, si x mayor que 3 (muestra grande), muestra fin",
                "«x» no es mayor que 3: no enseña «grande», pero «muestra fin» se hace igual.",
                "fin",
            ),
            Ejemplo(
                "x vale 1, si x mayor que 3, muestra grande, si no, muestra pequeño",
                "«si no» dice lo que se hace cuando no se cumple.",
                "pequeño",
            ),
        ),
    ),
    Regla(
        "Repetir",
        "«repite N veces» hace lo mismo varias veces; «para cada» va uno por uno (números, las cosas"
        " de una lista o los archivos de una carpeta), y «mientras» sigue mientras se cumpla algo.",
        (
            Ejemplo("repite 3 veces: muestra hola", "Tres veces lo mismo.", "hola\nhola\nhola"),
            Ejemplo("para cada n de 1 a 3 (muestra n)", "«n» vale 1, luego 2 y luego 3.", "1\n2\n3"),
            Ejemplo(
                "x vale 0, mientras x menor que 3 (suma 1 a x), muestra x",
                "Suma mientras «x» sea menor que 3.",
                "3",
            ),
            Ejemplo(
                "crea la carpeta fotos, crea a.jpg y b.jpg en ella,"
                " para cada archivo de la carpeta fotos, muestra archivo",
                "Uno a uno, con su carpeta delante: así se pueden copiar o mover desde donde estás.",
                "fotos/a.jpg\nfotos/b.jpg",
                ("fotos/", "fotos/a.jpg", "fotos/b.jpg"),
            ),
            Ejemplo(
                "crea a.jpg, crea b.txt, crea la carpeta fotos, para cada archivo .jpg, mueve archivo a fotos",
                "Mueve a «fotos» solo los «.jpg» de aquí.",
                quedan=("b.txt", "fotos/", "fotos/a.jpg"),
            ),
        ),
    ),
    Regla(
        "Repetir hasta conseguirlo: bucle",
        "«bucle (…)» repite lo de dentro sin parar. Dentro, «para si …», «para cuando …» o «parar …» lo"
        " cortan en cuanto se cumple, y se sigue con lo que hay después del paréntesis."
        " «repite (…) hasta que …» lo mira al final de cada vuelta, y «bucle (…) N veces» da N vueltas.",
        (
            Ejemplo(
                "x vale 0, bucle (suma 1 a x, para si x vale 3), muestra x",
                "Suma 1 hasta que «x» vale 3 y después lo enseña.",
                "3",
            ),
            Ejemplo(
                "x vale 0, bucle (suma 1 a x, para cuando x valga 5), muestra x",
                "Lo mismo, dicho de otra forma.",
                "5",
            ),
            Ejemplo(
                "x vale 0, bucle (suma 1 a x, parar x mayor que 10), muestra x",
                "Para en cuanto «x» pasa de 10.",
                "11",
            ),
            Ejemplo(
                "x vale 0, repite (suma 1 a x) hasta que x valga 10, muestra x",
                "Repite hasta que se cumple.",
                "10",
            ),
            Ejemplo("bucle (muestra hola) 2 veces", "Da dos vueltas.", "hola\nhola"),
            Ejemplo(
                "secreto vale 7, bucle (n vale pide un número entero, para si n vale secreto,"
                " muestra otra vez), muestra acertaste",
                "Pide números hasta que aciertas (aquí se contesta 3, 5 y 7).",
                "Número: 3\notra vez\nNúmero: 5\notra vez\nNúmero: 7\nacertaste",
                respuestas=("3", "5", "7"),
            ),
        ),
    ),
    Regla(
        "Si algo falla",
        "Si un paso falla, los de después no se hacen: te dice qué paso ha fallado y cuáles ya estaban"
        " hechos. Si una palabra está mal escrita pero suena igual o solo le sobra o le falta una letra («mustra»,"
        " «archibo», «ora»), la corrige, te dice cómo lo ha entendido y lo hace. Si no está seguro, te propone la"
        " frase corregida: escríbela así y la hace.",
        (
            Ejemplo(
                "crea carpeta prueba, entra en noexiste, crea 1.txt",
                "Falla el paso 2: «prueba» ya está creada, pero «1.txt» no se crea.",
                "Error en el paso 2 de 3: No existe el archivo o carpeta «noexiste».\n"
                "  » entra en noexiste\n"
                "  (El paso 1 ya está hecho; los de después, no.)",
                ("prueba/",),
            ),
            Ejemplo(
                "crea carpeta prueba, mustra hola",
                "«mustra» está a una letra de «muestra»: lo corrige (en la consola dice «Entiendo: …» con la frase"
                " corregida) y hace los dos pasos.",
                "hola",
                ("prueba/",),
            ),
            Ejemplo(
                "crea carpeta prueba, mstra hola",
                "«mstra» está más lejos: propone la frase con «muestra» y no hace nada hasta que se escriba bien.",
                "No entiendo «mstra» (en el paso 2).\n¿Querías decir «crea carpeta prueba, muestra hola»?",
            ),
        ),
    ),
    Regla(
        "Crear programas: «créame un programa que…»",
        "Pide un programa como se lo pedirías a una persona y lo crea en un archivo de Python, en la carpeta"
        " en la que estás o en la que digas. No lo pone en marcha: te dice cómo se usa («ejecuta saludo.py» lo"
        " prueba aquí mismo). Lo que describes con pasos sencillos se convierte en órdenes; si es algo que ya"
        " sabe hacer entero (una calculadora, un temporizador, un escáner de puertos, una lista de tareas, una"
        " agenda, un juego...), lo hace con lo que le pidas además. El programa funciona solo, con Python, sin"
        " el transpilador. Nunca enseña el código.",
        (
            Ejemplo(
                "créame un programa que cuente del 1 al 3",
                "Crea «contar.py», que cuenta del 1 al 3.",
                "He creado contar.py, un programa que cuente del 1 al 3.\n"
                "Para usarlo: ejecuta contar.py   (o en la terminal: python3 contar.py)\n"
                "Ejecútalo y verás el resultado.",
                ("contar.py",),
            ),
            Ejemplo(
                "crea un programa que pida el nombre y salude\nejecuta saludo.py",
                "Lo crea y, con «ejecuta saludo.py», lo pone en marcha aquí mismo (aquí se contesta «Ana»).",
                "He creado saludo.py, un programa que pida el nombre y salude.\n"
                "Para usarlo: ejecuta saludo.py   (o en la terminal: python3 saludo.py)\n"
                "Ejecútalo y contesta a lo que te pregunte.\n"
                "Nombre: Ana\n"
                "¡Hola, Ana!",
                ("saludo.py",),
                ("Ana",),
            ),
            Ejemplo(
                "hazme un programa que calcule el área de un círculo\nejecuta area.py",
                "Sabe fórmulas: áreas, perímetros, volúmenes, el IMC, el IVA, descuentos, propinas, grados y millas."
                " Pide lo que falta y da el resultado redondeado.",
                "He creado area.py, un programa que calcule el área de un círculo.\n"
                "Para usarlo: ejecuta area.py   (o en la terminal: python3 area.py)\n"
                "Ejecútalo y contesta a lo que te pregunte.\n"
                "Radio: 5\n"
                "El área del círculo es 78,54",
                ("area.py",),
                ("5",),
            ),
            Ejemplo(
                "hazme un temporizador de 10 minutos",
                "Lo que pides además («de 10 minutos», «del 1 al 50», «en el puerto 8080») va dentro del programa.",
                "He creado temporizador.py, un temporizador: cuenta atrás y avisa con un pitido al acabar.\n"
                "(de 10 minutos)\n"
                "Para usarlo: ejecuta temporizador.py   (o en la terminal: python3 temporizador.py)\n"
                "Ejecútalo y espera; también se le puede dar otro tiempo: python3 temporizador.py 90",
                ("temporizador.py",),
            ),
            Ejemplo(
                "crea en la carpeta juegos un juego de adivinar el número del 1 al 50",
                "Si la carpeta no está, la crea.",
                "He creado la carpeta juegos.\n"
                "He creado juegos/adivina_el_numero.py, un juego en el que el ordenador piensa un número y tú lo"
                " adivinas.\n"
                "(del 1 al 50, con 7 intentos)\n"
                "Para usarlo: ejecuta juegos/adivina_el_numero.py   (o en la terminal: python3"
                " juegos/adivina_el_numero.py)\n"
                "Escribe un número en cada intento; te dice si es más grande o más pequeño.",
                ("juegos/", "juegos/adivina_el_numero.py"),
            ),
            Ejemplo(
                "hazme un juego",
                "Si falta saber algo, te dice cómo pedirlo entero (no se queda esperando la respuesta).",
                "No me has dicho qué juego quieres. Sé hacer estos: adivina el número, dados, piedra, papel o tijera,"
                " el ahorcado, tres en raya, preguntas de cultura general, la serpiente.\n"
                "Pídemelo entero, por ejemplo: hazme el juego del ahorcado",
            ),
            Ejemplo(
                "hazme el juego del ahorcado",
                "Dicho entero, lo crea.",
                "He creado ahorcado.py, el juego del ahorcado.\n"
                "Para usarlo: ejecuta ahorcado.py   (o en la terminal: python3 ahorcado.py)\n"
                "Escribe una letra (o la palabra entera) en cada turno.",
                ("ahorcado.py",),
            ),
        ),
    ),
    Regla(
        "Cada frase empieza de cero",
        "No es una conversación: cada frase se entiende sola, sin acordarse de las anteriores. Tú le pides algo"
        " entero y lo hace. De una frase a otra solo queda lo que creas a propósito: los archivos, la carpeta en"
        " la que estás y lo que guardas con nombre. «empieza de cero» borra lo guardado con nombre.",
        (
            Ejemplo("total vale 5\nmuestra total más 1", "Lo guardado con nombre se queda para las frases siguientes.", "6"),
            Ejemplo(
                "crea la carpeta fotos\nentra en fotos\ncrea 1.txt",
                "La carpeta en la que estás también se queda, como en una terminal.",
                quedan=("fotos/", "fotos/1.txt"),
            ),
            Ejemplo(
                "5 más 3\nmuestra eso por 2",
                "«eso» no es lo de la frase anterior: hay que decirlo entero.",
                "8\n"
                "Cada frase empieza de cero: no me acuerdo de lo anterior, así que no sé qué es «eso».\n"
                "Dime entero lo que quieres que haga, por ejemplo: crea la carpeta fotos",
            ),
        ),
    ),
    Regla(
        "Dilo con tus palabras",
        "No hace falta decirlo como una orden: «quiero que…», «¿me creas…?», «necesito…», «quiero ver…» también"
        " valen. Si dicho de otra manera se entiende entero, lo hace.",
        (
            Ejemplo("quiero que crees la carpeta fotos", "Crea la carpeta «fotos».", quedan=("fotos/",)),
            Ejemplo("¿me creas la carpeta música?", "Crea la carpeta «música».", quedan=("música/",)),
        ),
    ),
)


RECETAS: Tuple[Receta, ...] = (
    Receta(
        "Ordenar las fotos",
        "Mueve las fotos sueltas a su carpeta.",
        "crea la carpeta fotos\n"
        "para cada archivo .jpg, mueve archivo a fotos\n"
        "para cada archivo .png, mueve archivo a fotos\n"
        "muestra los archivos de la carpeta fotos\n",
        "a.jpg\nb.png",
        ("fotos/", "fotos/a.jpg", "fotos/b.png", "notas.txt"),
        hay=("a.jpg", "b.png", "notas.txt"),
    ),
    Receta(
        "Un archivo para cada día",
        "Prepara una carpeta con un archivo por cada día de la semana.",
        "crea la carpeta semana, entra en ella\n"
        "para cada n de 1 a 7, crea el archivo dia{n}.txt\n"
        "muestra los archivos\n",
        "\n".join("dia%d.txt" % n for n in range(1, 8)),
        ("semana/",) + tuple("semana/dia%d.txt" % n for n in range(1, 8)),
    ),
    Receta(
        "Copia de seguridad",
        "Copia los textos a otra carpeta.",
        "crea la carpeta respaldo\n"
        "para cada archivo .txt, copia archivo a respaldo\n"
        "muestra los archivos de la carpeta respaldo\n",
        "a.txt\nb.txt",
        ("a.txt", "b.txt", "respaldo/", "respaldo/a.txt", "respaldo/b.txt"),
        hay=("a.txt", "b.txt"),
    ),
    Receta(
        "Cambiar una palabra en un archivo",
        "Escribe un saludo y le cambia una palabra.",
        'escribe "hola mundo" en saludo.txt\n'
        "reemplaza hola por adiós en saludo.txt\n"
        "muestra el contenido de saludo.txt\n",
        "adiós mundo",
        ("saludo.txt",),
    ),
    Receta(
        "Esperar a que pase algo",
        "Mira una y otra vez si ya está el archivo «listo.txt», con un segundo de espera entre vuelta"
        " y vuelta. Cuando está, sale del bucle y sigue con lo siguiente.",
        "bucle (para si existe el archivo listo.txt, espera 1 segundo)\n" "muestra ya está\n",
        "ya está",
        ("listo.txt",),
        hay=("listo.txt",),
    ),
    Receta(
        "Adivina el número",
        "Pregunta hasta que aciertas.",
        "secreto vale 7\n"
        "bucle (n vale pide un número entero, para si n vale secreto, muestra frío)\n"
        "muestra acertaste\n",
        "Número: 3\nfrío\nNúmero: 7\nacertaste",
        respuestas=("3", "7"),
    ),
)


def _escribes(frase: str) -> str:
    """Cada orden entre comillas españolas, una debajo de otra."""
    return "<br>".join("«%s»" % _celda(orden) for orden in frase.splitlines())


def _y(nombres: Tuple[str, ...]) -> str:
    """«a», «b» y «c»."""
    citados = ["«%s»" % n for n in nombres]
    return citados[0] if len(citados) == 1 else ", ".join(citados[:-1]) + " y " + citados[-1]


def diccionario() -> str:
    dic = cargar()
    visibles = [e for e in dic.entradas if e.descripcion and e.ejemplos]
    temas = [c for c in _categorias(dic) if any(e.categoria == c for e in visibles)]
    partes = [
        "# Qué puedo hacer y cómo se dice",
        "",
        AVISO,
        "",
        "Este es el diccionario del transpilador: lo que puedes hacer y cómo se dice cada cosa en"
        " español telegráfico. Cada frase significa siempre lo mismo y hace siempre lo mismo: no se"
        " inventa nada ni se adivina.",
        "",
        "Se escribe en la consola del español telegráfico (`transpilador --consola`), o en un programa"
        " `.es`, que se ejecuta con «ejecuta programa.es». Primero vienen las reglas para juntar órdenes y"
        " unas recetas; después, todo lo que sé hacer, por temas. Lo que se le puede pedir a la fábrica de"
        " herramientas está en [HERRAMIENTAS.md](HERRAMIENTAS.md).",
        "",
        "## Índice",
        "",
        "- [Cómo se escribe](#como-se-escribe)",
    ]
    for regla in REGLAS:
        partes.append("  - [%s](#%s)" % (regla.titulo, _ancla(regla.titulo)))
    partes.append("- [Recetas para automatizar](#recetas-para-automatizar)")
    for receta in RECETAS:
        partes.append("  - [%s](#%s)" % (receta.titulo, _ancla(receta.titulo)))
    partes.append("- [Todo lo que sé hacer](#todo-lo-que-se-hacer)")
    for tema in temas:
        partes.append("  - [%s](#%s)" % (tema, _ancla(tema)))
    partes.append("- [Sinónimos](#sinonimos)")

    partes += ["", '<a id="como-se-escribe"></a>', "", "## Cómo se escribe"]
    for regla in REGLAS:
        partes += ["", '<a id="%s"></a>' % _ancla(regla.titulo), "", "### %s" % regla.titulo, "", regla.texto, ""]
        partes += ["| Escribes | Qué pasa | Sale en pantalla |", "|---|---|---|"]
        for ejemplo in regla.ejemplos:
            sale = "<br>".join(_celda(linea.strip()) for linea in ejemplo.ensena.splitlines()) or "(nada)"
            partes.append("| %s | %s | %s |" % (_escribes(ejemplo.frase), _celda(ejemplo.hace), sale))

    partes += [
        "",
        '<a id="recetas-para-automatizar"></a>',
        "",
        "## Recetas para automatizar",
        "",
        "Un programa es una lista de pasos, uno en cada línea. Guárdalo en un archivo que acabe en"
        " «.es» (por ejemplo «fotos.es») y ejecútalo con «ejecuta fotos.es», o escribe las líneas"
        " una a una en la consola.",
    ]
    for receta in RECETAS:
        partes += ["", '<a id="%s"></a>' % _ancla(receta.titulo), "", "### %s" % receta.titulo, ""]
        texto = receta.texto
        if receta.hay:
            texto += " Si en la carpeta hay %s:" % _y(receta.hay)
        if receta.respuestas:
            texto += " Si contestas %s:" % _y(receta.respuestas)
        partes += [texto, "", "```text", receta.programa.rstrip("\n"), "```", ""]
        partes += ["Sale en pantalla:", "", "```text", receta.ensena, "```"]

    partes += [
        "",
        '<a id="todo-lo-que-se-hacer"></a>',
        "",
        "## Todo lo que sé hacer",
        "",
        "Son %d cosas, por temas. Para leer las tablas:" % len(visibles),
        "",
        "- **‹x›** es el sitio de lo tuyo: un número, un texto, una variable, un archivo...",
        "- **[palabra]** se puede poner o quitar: «muestra [el] total».",
        "- **a / b** son sinónimos: vale cualquiera.",
        "- **palabra…** admite todos los sinónimos de la [tabla de sinónimos](#sinonimos).",
        "- Da igual escribir con tildes o sin ellas, en mayúsculas o en minúsculas.",
        "",
        "En la consola, «ayuda ordenar» enseña las frases que tienen que ver con una palabra, y"
        " «cómo ordeno una lista» te dice cómo se dice algo sin hacerlo.",
    ]
    for tema in temas:
        partes += ["", '<a id="%s"></a>' % _ancla(tema), "", "### %s" % tema, ""]
        partes += ["| Qué hace | Cómo se dice | Ejemplos |", "|---|---|---|"]
        for entrada in (e for e in visibles if e.categoria == tema):
            hace = _celda(entrada.descripcion)
            if entrada.nota:
                hace += "<br><em>%s</em>" % _celda(entrada.nota)
            ejemplos = "<br>".join("«%s»" % _celda(f) for f, _ in entrada.ejemplos[:3])
            partes.append("| %s | %s | %s |" % (hace, _formas(entrada.formas, 6), ejemplos))
    partes += _sinonimos()
    return "\n".join(partes) + "\n"


# ---------------------------------------------------------------------------
# docs/HERRAMIENTAS.md: lo que se le puede pedir a la fábrica de herramientas
# ---------------------------------------------------------------------------
#: Cómo se dice cuándo lo hace, con un pedido de ejemplo de cada forma (las pruebas los comprueban).
CUANDO = [
    ("cada 5 minutos", "cada 5 minutos apunta la memoria usada en memoria.csv"),
    ("cada día a las 22:00", "haz una copia de seguridad de documentos cada día a las 22:00 en /media/usb/copias"),
    ("de lunes a viernes a las 7:30", 'una alarma a las 7:30 de lunes a viernes que diga "levántate"'),
    ("cada lunes a las 9", "cada lunes a las 9 vacía la papelera"),
    ("cada vez que llegue un archivo a…", "cada vez que llegue un pdf a descargas, muévelo a documentos"),
    ("dentro de 10 minutos", "dentro de 10 minutos recuérdame sacar la pizza"),
    ("a las 23:30", "apaga el ordenador a las 23:30"),
    ("hasta que…", "comprueba cada minuto si https://mi-web.es funciona hasta que funcione"),
    ("avísame si… / avísame cuando…", "avísame cuando la batería pase del 80%"),
    ("sin preguntar", "organiza mis descargas por tipo cada hora sin preguntar"),
]

#: Programas que se describen con tus palabras (se escriben en español telegráfico por dentro).
DESCRITOS = [
    "un programa que pida dos números y muestre la suma",
    "un programa que pida un número y muestre su doble",
]


def _titulo(seccion: str) -> List[str]:
    return ['<a id="%s"></a>' % _ancla(seccion), "", "## %s" % seccion, ""]


def lo_que_puedes_pedir() -> str:
    from transpilador.fabrica import _SUSTITUIDAS, proponer
    from transpilador.fabrica.acciones import ACCIONES
    from transpilador.fabrica.consola import _CATEGORIAS
    from transpilador.mente.catalogo import PLANTILLAS

    secciones = [nombre for _, nombre in _CATEGORIAS] + ["Cuándo lo hace", "Programas completos"]
    partes = [
        AVISO,
        "",
        "# Lo que puedes pedir",
        "",
        "Esto es lo que sabe hacer la fábrica de herramientas. Cada pedido es una herramienta nueva: un"
        " archivo `.py` que funciona solo, con su menú, sus ajustes y su modo automático. Junta estas"
        " piezas en el orden que digas (con comas, «y», «luego»...) y dile cuándo. Si algo no lo entiende,"
        " te dice qué parte y cómo pedirlo.",
        "",
        "Los ejemplos se pueden decir de muchas maneras: con otras palabras, con faltas de ortografía o"
        " sin tildes.",
        "",
        "## Índice",
        "",
    ]
    partes += ["- [%s](#%s)" % (seccion, _ancla(seccion)) for seccion in secciones]
    for clave, nombre in _CATEGORIAS:
        partes += [""] + _titulo(nombre) + ["| Qué hace | Cómo se pide (por ejemplo) |", "|---|---|"]
        for accion in ACCIONES:
            if accion.categoria == clave and accion.reglas:
                ejemplos = "<br>".join("«%s»" % _celda(e) for e in accion.ejemplos) or "—"
                partes.append("| %s | %s |" % (_celda(accion.titulo), ejemplos))
    partes += [""] + _titulo("Cuándo lo hace") + ["| Dices | Por ejemplo | Cuándo lo hace |", "|---|---|---|"]
    for dices, ejemplo in CUANDO:
        partes.append("| «%s» | «%s» | %s |" % (_celda(dices), _celda(ejemplo), _celda(proponer(ejemplo).cuando)))
    partes += [
        "",
        "Antes de lo que no se puede deshacer (borrar para siempre, cerrar programas, apagar...) pregunta; cuando"
        " va sola, no lo hace sin permiso. Con «sin preguntar» en el pedido (o `--si` al usarla), lo hace sin"
        " preguntar.",
        "",
    ]
    partes += _titulo("Programas completos") + [
        "También crea programas enteros, que te preguntan lo que necesitan mientras los usas:",
        "",
        "| Pides | Qué es |",
        "|---|---|",
    ]
    for plantilla in PLANTILLAS:
        if plantilla.clave not in _SUSTITUIDAS:
            pedido = plantilla.titulo[:1].lower() + plantilla.titulo[1:]
            descripcion = plantilla.descripcion[:1].upper() + plantilla.descripcion[1:]
            partes.append("| «%s» | %s |" % (_celda(pedido), _celda(descripcion.rstrip(".") + ".")))
    partes += ["", "Y los que describes con tus palabras: %s." % ", ".join("«%s»" % d for d in DESCRITOS)]
    return "\n".join(partes) + "\n"


ARCHIVOS: Dict[str, Callable[[], str]] = {
    "DICCIONARIO.md": diccionario,
    "DICCIONARIO_PYTHON.md": diccionario_python,
    "HERRAMIENTAS.md": lo_que_puedes_pedir,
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
        print("El diccionario de docs/ está al día.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
