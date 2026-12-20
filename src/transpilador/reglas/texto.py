"""Reglas de la categoría «Trabajar con texto».

Buscar dentro de archivos (grep), contar (wc), ver trozos (head, tail,
sed -n), ordenar (sort), comparar (diff) y escribir o cambiar texto
(echo, sed -i).
"""

from __future__ import annotations

import os
import re
import shlex
from typing import Any, Dict, List, Optional, Tuple

from ..citar import citar_ruta
from ..contexto import Contexto
from ..motor import Arg, ErrorTraduccion, Regla, definir_macros
from ..normalizar import normalizar

CATEGORIA = "texto"
TITULO = "Trabajar con texto"
DESCRIPCION = "Buscar palabras dentro de archivos, contar líneas, ordenar, comparar y escribir texto en archivos."

definir_macros(
    {
        "texto_contar": ["contar", "cuenta", "cuente", "cuentame", "contame", "calcular", "calcula"],
        "texto_linea": ["linea", "lineas"],
        "texto_palabra": ["palabra", "texto", "frase", "cadena"],
        "texto_veces": ["aparece", "sale", "esta", "se repite", "pone", "hay"],
        "texto_contiene": [
            "contiene", "contienen", "contenga", "contengan", "tiene", "tienen",
            "tenga", "tengan", "pone", "ponen", "ponga", "pongan", "lleva", "llevan",
            "aparece", "aparecen", "aparezca", "aparezcan", "sale", "salen",
        ],
        "texto_mayus": [
            "sin importar mayusculas", "sin importar mayusculas ni minusculas",
            "sin distinguir mayusculas", "sin distinguir mayusculas y minusculas",
            "sin distinguir mayusculas de minusculas", "sin diferenciar mayusculas",
            "sin diferenciar mayusculas y minusculas", "ignorando mayusculas",
            "ignorando mayusculas y minusculas", "da igual mayusculas",
            "da igual mayusculas o minusculas", "en mayusculas o minusculas",
            "con mayusculas o minusculas",
        ],
        "texto_ordenar": ["ordenar", "ordena", "ordene", "ordename", "ordenalo", "ordenala"],
        "texto_comparar": ["comparar", "compara", "compare", "comparame"],
        "texto_reemplazar": [
            "reemplazar", "reemplaza", "reemplace", "remplazar", "remplaza",
            "sustituir", "sustituye", "sustituya", "cambiar", "cambia", "cambie",
        ],
        "texto_escribir": ["escribir", "escribe", "escriba", "escribeme"],
        "texto_poner": ["poner", "pon", "ponme", "ponga", "guardar", "guarda", "guarde"],
        "texto_anotar": ["anotar", "anota", "anote", "apuntar", "apunta", "apunte"],
        "texto_contenido": [
            "linea con", "linea que diga", "linea que ponga", "linea que dice", "linea que pone",
            "frase con", "frase que diga", "texto que diga",
        ],
        "texto_imprimir": ["imprimir", "imprime", "imprima", "imprimeme"],
        "texto_seguir": [
            "seguir", "sigue", "siga", "vigilar", "vigila", "vigile",
            "monitorizar", "monitoriza", "monitorear", "monitorea",
        ],
        "texto_directo": ["en directo", "en tiempo real", "en vivo", "mientras cambia", "segun se escribe"],
        "texto_convertir": [
            "pasar", "pasa", "pase", "pasame", "convertir", "convierte", "convierta",
            "poner", "pon", "ponme", "transformar", "transforma", "cambiar", "cambia",
        ],
        "texto_mayusculas": ["mayusculas", "mayuscula"],
        "texto_minusculas": ["minusculas", "minuscula"],
    }
)

# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------

# Texto que no necesita comillas: letras (con tilde), números y . , : - _ @ % + = /
_TEXTO_SIMPLE = re.compile(r"[\w\-.,:@%+=/]+")
# Símbolos que grep entendería como expresión regular y no como texto normal.
_REGEX_GREP = re.compile(r"[.*\[\]^$\\]")
# Símbolos especiales de sed: en lo que se busca y en lo que se pone.
_ESPECIALES_BUSCAR = re.compile(r"([\\/.*\[\]^$])")
_ESPECIALES_REEMPLAZO = re.compile(r"([\\/&])")
# Una extensión suelta: ".txt", "*.txt" o "txt".
_EXTENSION = re.compile(r"\*?\.?([A-Za-z0-9]{1,6})")


def _citar_texto(valor: Any) -> str:
    """Cita un TEXTO (no una ruta): bash no debe expandir ni comodines ni variables."""
    texto = str(valor)
    if texto and _TEXTO_SIMPLE.fullmatch(texto):
        return texto
    return shlex.quote(texto)


def _comillas(expresion: str) -> str:
    """Siempre entre comillas simples (como se escribe a mano una orden de sed)."""
    return "'" + expresion.replace("'", "'\"'\"'") + "'"


def _ruta_real(ruta: Any, ctx: Contexto) -> str:
    texto = str(ruta)
    if texto == "~" or texto.startswith("~/"):
        texto = ctx.home + texto[1:]
    return os.path.join(ctx.cwd, texto)


def _es_carpeta(ruta: Any, ctx: Contexto) -> bool:
    try:
        return os.path.isdir(_ruta_real(ruta, ctx))
    except (OSError, ValueError):
        return False


def _tiene_contenido(ruta: Any, ctx: Contexto) -> bool:
    try:
        real = _ruta_real(ruta, ctx)
        return os.path.isfile(real) and os.path.getsize(real) > 0
    except (OSError, ValueError):
        return False


def _parece_archivo(valor: Any, ctx: Contexto) -> bool:
    """¿``valor`` es el nombre de un archivo (notas.txt) o un texto (hola mundo)?"""
    texto = str(valor)
    if not texto or getattr(valor, "citado", False) or re.search(r"\s", texto):
        return False
    if re.fullmatch(r"[\d.,]+", texto):
        return False
    try:
        if os.path.exists(_ruta_real(texto, ctx)):
            return True
    except (OSError, ValueError):
        pass
    return "/" in texto or bool(re.search(r"\.[A-Za-z][A-Za-z0-9]{0,5}$", texto))


def _glob_de_tipo(tipo: Any) -> str:
    """".txt", "*.txt" o "txt" → ``*.txt``; un nombre normal se deja como está."""
    texto = str(tipo)
    m = _EXTENSION.fullmatch(texto)
    if m and not getattr(tipo, "citado", False) and (texto.startswith((".", "*")) or len(texto) <= 4):
        return "*." + m.group(1)
    return citar_ruta(tipo)


def _con_rutas(plantilla: str):
    """Como una plantilla normal, pero cita las rutas con citar_ruta ("-x" → "./-x")."""

    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        datos = {
            k: " ".join(citar_ruta(x) for x in valor) if isinstance(valor, list) else citar_ruta(valor)
            for k, valor in v.items()
        }
        return plantilla.format(**datos)

    return generar


def _grep(opciones: str, texto: Any, ruta: str) -> str:
    """``grep`` con sus opciones; añade -F si el texto tiene símbolos raros."""
    patron = str(texto)
    if not patron:
        raise ErrorTraduccion("Dime qué texto quieres buscar, por ejemplo: buscar hola en notas.txt")
    if _REGEX_GREP.search(patron):
        opciones += "F"  # -F: buscar el texto tal cual, sin expresiones regulares
    partes = ["grep"]
    if opciones:
        partes.append("-" + opciones)
    if patron.startswith("-"):
        partes.append("-e")  # para que "-x" no se tome como una opción
    partes.extend([_citar_texto(texto), ruta])
    return " ".join(partes)


def _echo(texto: Any) -> str:
    if str(texto).startswith("-"):
        return "printf '%%s\\n' %s" % _citar_texto(texto)  # echo se comería "-n", "-e"...
    return "echo " + _citar_texto(texto)


def _sed_i(ctx: Contexto) -> str:
    """En macOS ``sed -i`` necesita un argumento (vacío) para no hacer copia."""
    return "sed -i ''" if ctx.sistema == "mac" else "sed -i"


def _archivo_destino(v: Dict[str, Any], ctx: Contexto) -> Arg:
    """El archivo donde se escribe ("notas.txt:" → "notas.txt"); nunca una carpeta."""
    archivo = v["archivo"]
    if len(archivo) > 1 and archivo.endswith(":"):
        archivo = Arg(archivo[:-1], citado=archivo.citado)
    if _es_carpeta(archivo, ctx):
        raise ErrorTraduccion(
            "«%s» es una carpeta. Dime un archivo, por ejemplo: %s/notas.txt" % (archivo, str(archivo).rstrip("/"))
        )
    return archivo


# ---------------------------------------------------------------------------
# Generadores de comandos
# ---------------------------------------------------------------------------


def _parece_nombre(valor: Any) -> bool:
    """¿Parece el nombre de un archivo (notas.txt, foto.png, *.pdf) y no una palabra?"""
    texto = str(valor)
    if getattr(valor, "citado", False):
        return False
    return bool(re.fullmatch(r"[\w\-*?.]*\.[A-Za-z][A-Za-z0-9]{0,5}", texto))


def _destino_es_archivo(ruta: Any, ctx: Contexto) -> bool:
    try:
        real = _ruta_real(ruta, ctx)
        if os.path.exists(real):
            return os.path.isfile(real)
    except (OSError, ValueError):
        pass
    return bool(re.search(r"\.[A-Za-z0-9]{1,6}$", str(ruta)))


def _texto_a_buscar(v: Dict[str, Any], destino: Any, ctx: Contexto) -> Arg:
    """El texto buscado. "buscar notas.txt en documentos" es dudoso: ¿archivo o texto?"""
    if "texto" in v:
        return v["texto"]
    frase = v["frase"]
    if _parece_nombre(frase) and not _destino_es_archivo(destino, ctx):
        raise ErrorTraduccion(
            "¿Buscas el archivo «%s» o ese texto dentro de «%s»? Di «buscar el archivo %s en %s» "
            "o «buscar el texto %s en %s»." % (frase, destino, frase, destino, frase, destino)
        )
    return frase


def _buscar(opciones: str):
    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        if "tipo" in v:
            return _grep(opciones, v["texto"], _glob_de_tipo(v["tipo"]))
        archivo = v["archivo"]
        texto = _texto_a_buscar(v, archivo, ctx)
        extra = "r" if _es_carpeta(archivo, ctx) else ""  # una carpeta: buscar dentro de todo
        return _grep(extra + opciones, texto, citar_ruta(archivo))

    return generar


def _buscar_en_todo(opciones: str):
    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        carpeta = v.get("carpeta", Arg("."))
        return _grep(opciones, _texto_a_buscar(v, carpeta, ctx), citar_ruta(carpeta))

    return generar


def _contar_apariciones(v: Dict[str, Any], ctx: Contexto) -> str:
    return _grep("o", v["texto"], citar_ruta(v["archivo"])) + " | wc -l"


# "pon un alias en .bashrc", "imprime la ruta actual": eso describe algo, no es el texto a escribir.
_ARTICULO_INICIAL = re.compile(
    r"(?:el|la|los|las|lo|un|una|unos|unas|mi|mis|tu|tus|su|sus|"
    r"este|esta|estos|estas|ese|esa|esos|esas)\s",
    re.IGNORECASE,
)


def _texto_literal(v: Dict[str, Any]) -> Arg:
    """El texto a escribir. Con "pon/añade/imprime" y un artículo delante, se piden comillas."""
    if "texto" in v:
        return v["texto"]
    puesto = v["puesto"]
    if not puesto.citado and _ARTICULO_INICIAL.match(str(puesto)):
        para = "poner en %s" % v["archivo"] if "archivo" in v else "mostrar"
        raise ErrorTraduccion(
            "No sé si «%s» es el texto exacto que quieres %s. Si lo es, escríbelo entre comillas: \"%s\""
            % (puesto, para, puesto)
        )
    return puesto


def _escribir(v: Dict[str, Any], ctx: Contexto) -> str:
    return "%s > %s" % (_echo(_texto_literal(v)), citar_ruta(_archivo_destino(v, ctx)))


def _escribir_peligroso(v: Dict[str, Any], ctx: Contexto) -> bool:
    archivo = str(v.get("archivo", ""))
    if len(archivo) > 1 and archivo.endswith(":"):
        archivo = archivo[:-1]
    return _tiene_contenido(archivo, ctx)


def _anadir(v: Dict[str, Any], ctx: Contexto) -> str:
    return "%s >> %s" % (_echo(_texto_literal(v)), citar_ruta(_archivo_destino(v, ctx)))


def _mostrar(v: Dict[str, Any], ctx: Contexto) -> str:
    texto = v.get("texto", v.get("puesto"))
    m = re.fullmatch(r"(?:el\s+|la\s+)?(?:archivo|fichero)\s+(\S+)", str(texto), re.IGNORECASE)
    if m and not texto.citado:
        return "cat " + citar_ruta(m.group(1))  # "imprime el archivo notas.txt"
    return _echo(_texto_literal(v))


def _separar_cambio(buscar: Arg, reemplazo: Arg, union: str):
    """Arregla 'cambia "uno por uno" por dos': el motor corta en el primer "por"."""
    a, b = str(buscar), str(reemplazo)
    if a[:1] in "\"'" and not buscar.citado:
        comilla = re.escape(a[0])
        junto = "%s %s %s" % (a, union, b)
        m = re.match(r"%s(.*?)%s\s+%s\s+(.+)$" % (comilla, comilla, union), junto, re.DOTALL | re.IGNORECASE)
        if m:
            resto = m.group(2).strip()
            if len(resto) >= 2 and resto[0] == resto[-1] and resto[0] in "\"'":
                return Arg(m.group(1), citado=True), Arg(resto[1:-1], citado=True)
            return Arg(m.group(1), citado=True), Arg(resto)
    return buscar, reemplazo


# "cambia las comas por puntos": nombres de símbolos que se pueden decir con palabras.
_SIMBOLOS = {
    "coma": ",", "comas": ",", "punto": ".", "puntos": ".",
    "punto y coma": ";", "puntos y comas": ";", "dos puntos": ":",
    "espacio": " ", "espacios": " ", "espacio en blanco": " ", "espacios en blanco": " ",
    "guion": "-", "guiones": "-", "guion bajo": "_", "guiones bajos": "_",
    "barra": "/", "barras": "/",
}
_ARTICULO = re.compile(r"(?:el|la|los|las|un|una|unos|unas)\s+")


def _simbolo(valor: Any) -> Optional[str]:
    if getattr(valor, "citado", False):
        return None
    clave = " ".join(normalizar(str(valor)).split())
    m = _ARTICULO.match(clave)
    if m:
        clave = clave[m.end():]
    return _SIMBOLOS.get(clave)


def _es_simbolo_suelto(valor: Any) -> bool:
    texto = str(valor)
    return len(texto) == 1 and not texto.isalnum()


def _simbolos(buscar: Arg, reemplazo: Arg) -> Tuple[Arg, Arg]:
    """"las comas por puntos" → "," y "." (solo si el otro lado también es un símbolo)."""
    a, b = _simbolo(buscar), _simbolo(reemplazo)
    if a is not None and (b is not None or _es_simbolo_suelto(reemplazo)):
        buscar = Arg(a, citado=True)
    if b is not None and (a is not None or _es_simbolo_suelto(buscar)):
        reemplazo = Arg(b, citado=True)
    return buscar, reemplazo


def _reemplazar(v: Dict[str, Any], ctx: Contexto) -> str:
    if "buscar_con" in v:
        buscar, reemplazo = _separar_cambio(v["buscar_con"], v["reemplazo"], "con")
    else:
        buscar, reemplazo = _separar_cambio(v["buscar"], v["reemplazo"], "por")
    buscar, reemplazo = _simbolos(buscar, reemplazo)
    if not str(buscar):
        raise ErrorTraduccion("Dime qué texto quieres cambiar, por ejemplo: reemplazar hola por adiós en notas.txt")
    expresion = "s/%s/%s/g" % (
        _ESPECIALES_BUSCAR.sub(r"\\\1", str(buscar)),
        _ESPECIALES_REEMPLAZO.sub(r"\\\1", str(reemplazo)),
    )
    return "%s %s %s" % (_sed_i(ctx), _comillas(expresion), citar_ruta(v["archivo"]))


def _borrar_lineas(v: Dict[str, Any], ctx: Contexto) -> str:
    texto = str(v["texto"])
    if not texto:
        raise ErrorTraduccion(
            "Dime qué texto tienen las líneas que quieres borrar, por ejemplo: "
            "borra las líneas que contienen error de registro.log"
        )
    expresion = "/%s/d" % _ESPECIALES_BUSCAR.sub(r"\\\1", texto)
    return "%s %s %s" % (_sed_i(ctx), _comillas(expresion), citar_ruta(v["archivo"]))


def _cabeza_o_cola(programa: str):
    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        archivo = citar_ruta(v["archivo"])
        if "n" not in v:
            return "%s %s" % (programa, archivo)  # sin número: 10 líneas
        if v["n"] < 1:
            raise ErrorTraduccion("Dime cuántas líneas quieres ver (1 o más).")
        return "%s -n %d %s" % (programa, v["n"], archivo)

    return generar


def _linea_n(v: Dict[str, Any], ctx: Contexto) -> str:
    if v["n"] < 1:
        raise ErrorTraduccion("Las líneas se cuentan desde la 1.")
    return "sed -n '%dp' %s" % (v["n"], citar_ruta(v["archivo"]))


def _lineas_rango(v: Dict[str, Any], ctx: Contexto) -> str:
    desde, hasta = v["desde"], v["hasta"]
    if desde < 1 or hasta < 1:
        raise ErrorTraduccion("Las líneas se cuentan desde la 1.")
    if desde > hasta:
        desde, hasta = hasta, desde
    return "sed -n '%d,%dp' %s" % (desde, hasta, citar_ruta(v["archivo"]))


def _tr(origen: str, destino: str):
    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        orden = "tr '[:%s:]' '[:%s:]'" % (origen, destino)
        cosa = v["cosa"]
        if _parece_archivo(cosa, ctx):
            return "%s < %s" % (orden, citar_ruta(cosa))
        return "%s | %s" % (_echo(cosa), orden)

    return generar


_SEPARADORES = {
    ",": ",", "coma": ",", "comas": ",",
    ";": ";", "punto y coma": ";", "puntos y comas": ";",
    ":": ":", "dos puntos": ":",
    "|": "|", "barra": "|", "barras": "|", "barra vertical": "|", "barras verticales": "|",
    "tab": "\t", "tabs": "\t", "tabulador": "\t", "tabuladores": "\t", "tabulaciones": "\t",
    "espacio": " ", "espacios": " ",
}


def _columna(v: Dict[str, Any], ctx: Contexto) -> str:
    n = v["n"]
    if n < 1:
        raise ErrorTraduccion("Las columnas se cuentan desde la 1.")
    archivo = citar_ruta(v["archivo"])
    if "sep" in v:
        clave = " ".join(str(v["sep"]).lower().split())
        if clave not in _SEPARADORES and len(clave) != 1:
            raise ErrorTraduccion(
                "No entiendo el separador «%s». Prueba con: comas, punto y coma, dos puntos, tabuladores o espacios."
                % v["sep"]
            )
        separador = _SEPARADORES.get(clave, clave)
    else:
        extension = os.path.splitext(str(v["archivo"]))[1].lower()
        separador = {".csv": ",", ".tsv": "\t"}.get(extension, " ")
    if separador == " ":
        return "awk '{print $%d}' %s" % (n, archivo)  # awk separa por espacios (uno o varios)
    if separador == "\t":
        return "cut -f%d %s" % (n, archivo)  # cut separa por tabuladores si no se le dice otra cosa
    return "cut -d%s -f%d %s" % (shlex.quote(separador), n, archivo)


_EN = "(en|dentro de)"

REGLAS: List[Regla] = [
    # --- buscar (grep) ---------------------------------------------------
    Regla(
        id="texto.buscar",
        patrones=[
            "<buscar> [<texto_palabra>] {texto*} %s [<todo>] <archivo> {tipo}" % _EN,
            "<buscar> <texto_palabra> {texto*} %s [<archivo>] {archivo}" % _EN,
            "<buscar> {frase*} %s [<archivo>] {archivo}" % _EN,
            "(donde|en que linea|en que lineas) (aparece|sale|pone|esta) {texto*} en [<archivo>] {archivo}",
            "<ver> [las] lineas de [<archivo>] {archivo} (que|donde) <texto_contiene> {texto*}",
            "<ver> [las] lineas (que|donde) <texto_contiene> {texto*} en [<archivo>] {archivo}",
        ],
        comando=_buscar("n"),
        descripcion="Busca un texto dentro de un archivo y enseña las líneas donde sale, con su número",
        ejemplos=[
            ("buscar hola en notas.txt", "grep -n hola notas.txt"),
            ("busca la palabra error dentro de registro.log", "grep -n error registro.log"),
            ('buscar "hola mundo" en notas.txt', "grep -n 'hola mundo' notas.txt"),
            ("buscar 1.5 en precios.txt", "grep -nF 1.5 precios.txt"),
            ("buscar hola en los archivos .txt", "grep -n hola *.txt"),
        ],
    ),
    Regla(
        id="texto.buscar_mayusculas",
        patrones=[
            "<buscar> [<texto_palabra>] {texto*} %s [<archivo>] {archivo} <texto_mayus>" % _EN,
            "<buscar> [<texto_palabra>] {texto*} <texto_mayus> %s [<archivo>] {archivo}" % _EN,
        ],
        comando=_buscar("in"),
        descripcion="Busca un texto en un archivo, sin distinguir mayúsculas de minúsculas, y enseña dónde sale",
        ejemplos=[
            ("buscar hola en notas.txt sin importar mayúsculas", "grep -in hola notas.txt"),
            ("busca error ignorando mayúsculas en registro.log", "grep -in error registro.log"),
        ],
    ),
    Regla(
        id="texto.buscar_en_todo",
        patrones=[
            "<buscar> [<texto_palabra>] {texto*} %s <todo> <archivo> [<aqui>]" % _EN,
            "<buscar> [<texto_palabra>] {texto*} (en|por) <todo> (partes|sitios|lados)",
            "<buscar> [<texto_palabra>] {texto*} dentro de <archivo> [<aqui>]",
            "<buscar> [<texto_palabra>] {texto*} %s <todo> <archivo> de [<carpeta>] {carpeta}" % _EN,
            "<buscar> [<texto_palabra>] {texto*} dentro de <archivo> de [<carpeta>] {carpeta}",
            "<buscar> <texto_palabra> {texto*} %s <carpeta> {carpeta}" % _EN,
            "<buscar> {frase*} %s <carpeta> {carpeta}" % _EN,
        ],
        comando=_buscar_en_todo("rn"),
        descripcion="Busca un texto en todos los archivos de una carpeta y sus subcarpetas, y dice dónde sale",
        ejemplos=[
            ("buscar hola en todos los archivos", "grep -rn hola ."),
            ("busca la palabra TODO en todos los archivos de la carpeta src", "grep -rn TODO src"),
            ("buscar error dentro de los archivos de aquí", "grep -rn error ."),
            ("buscar el texto clave en la carpeta config", "grep -rn clave config"),
        ],
    ),
    Regla(
        id="texto.buscar_en_todo_mayusculas",
        patrones=[
            "<buscar> [<texto_palabra>] {texto*} %s <todo> <archivo> [<aqui>] <texto_mayus>" % _EN,
            "<buscar> [<texto_palabra>] {texto*} <texto_mayus> %s <todo> <archivo> [<aqui>]" % _EN,
            "<buscar> [<texto_palabra>] {texto*} %s <todo> <archivo> de [<carpeta>] {carpeta} <texto_mayus>" % _EN,
        ],
        comando=_buscar_en_todo("rin"),
        descripcion="Busca un texto en los archivos de una carpeta y sus subcarpetas, sin distinguir mayúsculas",
        ejemplos=[
            ("buscar hola en todos los archivos sin importar mayúsculas", "grep -rin hola ."),
            ("busca error en todos los archivos de logs ignorando mayúsculas", "grep -rin error logs"),
        ],
    ),
    Regla(
        id="texto.lineas_sin",
        patrones=[
            "<ver> [las] lineas de [<archivo>] {archivo} (que|donde) no <texto_contiene> [<texto_palabra>] {texto*}",
            "<ver> [las] lineas (que|donde) no <texto_contiene> {texto*} en [<archivo>] {archivo}",
            "<ver> [<archivo>] {archivo} sin [las] lineas (que|donde) <texto_contiene> {texto*}",
            "<ver> [<archivo>] {archivo} sin [las] lineas con {texto*}",
        ],
        comando=lambda v, ctx: _grep("v", v["texto"], citar_ruta(v["archivo"])),
        descripcion="Muestra las líneas de un archivo que NO contienen un texto",
        ejemplos=[
            ("ver las líneas de notas.txt que no contienen hola", "grep -v hola notas.txt"),
            ("muestra registro.log sin las líneas que contienen debug", "grep -v debug registro.log"),
        ],
    ),
    Regla(
        id="texto.contar_apariciones",
        patrones=[
            "[<texto_contar>|<dime>] cuantas veces <texto_veces> [<texto_palabra>] {texto*} en [<archivo>] {archivo}",
            "<texto_contar> [las] (veces|apariciones) de {texto*} en [<archivo>] {archivo}",
        ],
        comando=_contar_apariciones,
        descripcion="Cuenta cuántas veces sale un texto en un archivo, aunque se repita en la misma línea",
        ejemplos=[
            ("cuántas veces aparece hola en notas.txt", "grep -o hola notas.txt | wc -l"),
            ("cuenta cuántas veces sale error en registro.log", "grep -o error registro.log | wc -l"),
        ],
    ),
    Regla(
        id="texto.contar_lineas_con",
        patrones=[
            "[<dime>] en cuantas lineas <texto_veces> [<texto_palabra>] {texto*} en [<archivo>] {archivo}",
            "<texto_contar> [las] lineas (que|donde) <texto_contiene> [<texto_palabra>] {texto*} en [<archivo>] {archivo}",
            "cuantas lineas <texto_contiene> {texto*} en [<archivo>] {archivo}",
        ],
        comando=lambda v, ctx: _grep("c", v["texto"], citar_ruta(v["archivo"])),
        descripcion="Cuenta en cuántas líneas de un archivo aparece un texto",
        ejemplos=[
            ("en cuántas líneas aparece hola en notas.txt", "grep -c hola notas.txt"),
            ("contar las líneas que contienen error en registro.log", "grep -c error registro.log"),
        ],
    ),
    # --- contar (wc) -----------------------------------------------------
    Regla(
        id="texto.contar_lineas",
        patrones=[
            "<texto_contar> [las] lineas (de|en|que tiene|que hay en) [<archivo>] {archivos...}",
            "[<dime>] cuantas lineas (tiene|tienen|hay en) [<archivo>] {archivos...}",
            "[<dime>|<ver>] [el] (numero|total) de lineas (de|en) [<archivo>] {archivos...}",
        ],
        comando=_con_rutas("wc -l {archivos}"),
        descripcion="Cuenta las líneas de uno o varios archivos",
        ejemplos=[
            ("contar las líneas de notas.txt", "wc -l notas.txt"),
            ("cuántas líneas tiene notas.txt", "wc -l notas.txt"),
            ("cuenta las líneas de a.txt y b.txt", "wc -l a.txt b.txt"),
        ],
    ),
    Regla(
        id="texto.contar_palabras",
        patrones=[
            "<texto_contar> [las] palabras (de|en|que tiene|que hay en) [<archivo>] {archivos...}",
            "[<dime>] cuantas palabras (tiene|tienen|hay en) [<archivo>] {archivos...}",
            "[<dime>|<ver>] [el] (numero|total) de palabras (de|en) [<archivo>] {archivos...}",
        ],
        comando=_con_rutas("wc -w {archivos}"),
        descripcion="Cuenta las palabras de uno o varios archivos",
        ejemplos=[
            ("contar las palabras de notas.txt", "wc -w notas.txt"),
            ("cuántas palabras tiene carta.txt", "wc -w carta.txt"),
        ],
    ),
    Regla(
        id="texto.contar_caracteres",
        patrones=[
            "<texto_contar> [los|las] (caracteres|letras) (de|en|que tiene|que hay en) [<archivo>] {archivos...}",
            "[<dime>] (cuantos caracteres|cuantas letras) (tiene|tienen|hay en) [<archivo>] {archivos...}",
            "[<dime>|<ver>] [el] (numero|total) de (caracteres|letras) (de|en) [<archivo>] {archivos...}",
        ],
        comando=_con_rutas("wc -m {archivos}"),
        descripcion="Cuenta los caracteres de uno o varios archivos; cada letra con tilde cuenta como una",
        ejemplos=[
            ("contar los caracteres de notas.txt", "wc -m notas.txt"),
            ("cuántas letras tiene nombre.txt", "wc -m nombre.txt"),
        ],
    ),
    # --- trozos de un archivo (head, tail, sed -n) --------------------------
    Regla(
        id="texto.primeras_lineas",
        patrones=[
            "[<ver>|<leer>|<dime>] [las] primeras {n:num} <texto_linea> de [<archivo>] {archivo}",
            "[<ver>|<leer>|<dime>] [las] {n:num} primeras <texto_linea> de [<archivo>] {archivo}",
            "[<ver>|<leer>|<dime>] [las] primeras <texto_linea> de [<archivo>] {archivo}",
            "[<ver>|<leer>] [el] (principio|comienzo|inicio) de [<archivo>] {archivo}",
        ],
        comando=_cabeza_o_cola("head"),
        descripcion="Muestra las primeras líneas de un archivo: las que digas o, si no dices cuántas, 10",
        ejemplos=[
            ("ver las primeras 5 líneas de notas.txt", "head -n 5 notas.txt"),
            ("muestra las diez primeras líneas de datos.csv", "head -n 10 datos.csv"),
            ("ver el principio de notas.txt", "head notas.txt"),
        ],
    ),
    Regla(
        id="texto.primera_linea",
        patrones=["[<ver>|<leer>|<dime>] [la] primera linea de [<archivo>] {archivo}"],
        comando=_con_rutas("head -n 1 {archivo}"),
        descripcion="Muestra solo la primera línea de un archivo",
        ejemplos=[
            ("ver la primera línea de notas.txt", "head -n 1 notas.txt"),
            ("dime la primera línea de datos.csv", "head -n 1 datos.csv"),
        ],
    ),
    Regla(
        id="texto.ultimas_lineas",
        patrones=[
            "[<ver>|<leer>|<dime>] [las] ultimas {n:num} <texto_linea> de [<archivo>] {archivo}",
            "[<ver>|<leer>|<dime>] [las] {n:num} ultimas <texto_linea> de [<archivo>] {archivo}",
            "[<ver>|<leer>|<dime>] [las] ultimas <texto_linea> de [<archivo>] {archivo}",
            "[<ver>|<leer>] [el] final de [<archivo>] {archivo}",
        ],
        comando=_cabeza_o_cola("tail"),
        descripcion="Muestra las últimas líneas de un archivo: las que digas o, si no dices cuántas, 10",
        ejemplos=[
            ("ver las últimas 20 líneas de registro.log", "tail -n 20 registro.log"),
            ("muestra el final de notas.txt", "tail notas.txt"),
        ],
    ),
    Regla(
        id="texto.ultima_linea",
        patrones=["[<ver>|<leer>|<dime>] [la] ultima linea de [<archivo>] {archivo}"],
        comando=_con_rutas("tail -n 1 {archivo}"),
        descripcion="Muestra solo la última línea de un archivo",
        ejemplos=[
            ("ver la última línea de notas.txt", "tail -n 1 notas.txt"),
            ("dime la última línea de registro.log", "tail -n 1 registro.log"),
        ],
    ),
    Regla(
        id="texto.seguir",
        patrones=[
            "<texto_seguir> [<archivo>|log|registro] {archivo} [<texto_directo>]",
            "<ver> [<archivo>|log|registro] {archivo} <texto_directo>",
            "<ver> [lo] que se (escribe|anade|va escribiendo|va anadiendo) (en|a) [<archivo>] {archivo}",
        ],
        comando=_con_rutas("tail -f {archivo}"),
        descripcion="Muestra el final de un archivo y, en directo, lo que se le va añadiendo; sal con Ctrl+C",
        ejemplos=[
            ("ver registro.log en directo", "tail -f registro.log"),
            ("sigue el archivo app.log en tiempo real", "tail -f app.log"),
        ],
    ),
    Regla(
        id="texto.linea_n",
        patrones=[
            "[<ver>|<leer>|<dime>] [la] linea [numero] {n:num} de [<archivo>] {archivo}",
            "[<dime>] que (pone|hay|dice) en [la] linea [numero] {n:num} de [<archivo>] {archivo}",
        ],
        comando=_linea_n,
        descripcion="Muestra una línea concreta de un archivo, por su número",
        ejemplos=[
            ("ver la línea 5 de notas.txt", "sed -n '5p' notas.txt"),
            ("muestra la línea número tres de poema.txt", "sed -n '3p' poema.txt"),
        ],
    ),
    Regla(
        id="texto.lineas_rango",
        patrones=[
            "[<ver>|<leer>|<dime>] [las] lineas [de|desde] {desde:num} (a|hasta) {hasta:num} de [<archivo>] {archivo}",
            "[<ver>|<leer>|<dime>] (de|desde) [la] linea {desde:num} (a|hasta) [la] [linea] {hasta:num} de [<archivo>] {archivo}",
        ],
        comando=_lineas_rango,
        descripcion="Muestra un trozo de un archivo, de una línea a otra",
        ejemplos=[
            ("ver de la línea 5 a la 10 de notas.txt", "sed -n '5,10p' notas.txt"),
            ("muestra las líneas 20 a 30 de datos.csv", "sed -n '20,30p' datos.csv"),
        ],
    ),
    Regla(
        id="texto.numerar",
        patrones=[
            "<ver> [<archivo>] {archivo} con [los] (numeros|numero|numeracion) de (linea|lineas)",
            "<ver> [<archivo>] {archivo} con [las] lineas numeradas",
            "<ver> [las] lineas de [<archivo>] {archivo} numeradas",
            "(numerar|numera|numere) [las] lineas de [<archivo>] {archivo}",
        ],
        comando=_con_rutas("cat -n {archivo}"),
        descripcion="Muestra un archivo con el número de cada línea delante; el archivo no cambia",
        ejemplos=[
            ("ver notas.txt con números de línea", "cat -n notas.txt"),
            ("numera las líneas de poema.txt", "cat -n poema.txt"),
        ],
    ),
    # --- ordenar, quitar repetidas y comparar ------------------------------
    Regla(
        id="texto.ordenar",
        patrones=[
            "<texto_ordenar> [lineas de|contenido de] [<archivo>] {archivo} [alfabeticamente|por orden alfabetico|en orden alfabetico|de la a a la z]",
            "<ver> [<archivo>] {archivo} (ordenado|ordenada) [alfabeticamente|por orden alfabetico|de la a a la z]",
        ],
        comando=_con_rutas("sort {archivo}"),
        descripcion="Muestra las líneas de un archivo en orden alfabético; el archivo no cambia",
        ejemplos=[
            ("ordenar nombres.txt", "sort nombres.txt"),
            ("ordena las líneas de lista.txt alfabéticamente", "sort lista.txt"),
            ("ver notas.txt ordenado", "sort notas.txt"),
        ],
    ),
    Regla(
        id="texto.ordenar_inverso",
        patrones=[
            "<texto_ordenar> [lineas de] [<archivo>] {archivo} (al reves|a la inversa|en orden inverso|de forma inversa|de la z a la a|en orden descendente|descendente)",
            "<ver> [<archivo>] {archivo} (ordenado|ordenada) (al reves|a la inversa|de la z a la a)",
        ],
        comando=_con_rutas("sort -r {archivo}"),
        descripcion="Muestra las líneas de un archivo ordenadas al revés, de la Z a la A; el archivo no cambia",
        ejemplos=[
            ("ordenar nombres.txt al revés", "sort -r nombres.txt"),
            ("ordena lista.txt de la z a la a", "sort -r lista.txt"),
        ],
    ),
    Regla(
        id="texto.ordenar_numeros",
        patrones=[
            "<texto_ordenar> [lineas de] [<archivo>] {archivo} (por numero|por numeros|numericamente|como numeros|de menor a mayor)",
        ],
        comando=_con_rutas("sort -n {archivo}"),
        descripcion="Muestra las líneas ordenadas por su valor numérico, de menor a mayor; el archivo no cambia",
        ejemplos=[
            ("ordenar numeros.txt por número", "sort -n numeros.txt"),
            ("ordena precios.txt de menor a mayor", "sort -n precios.txt"),
        ],
    ),
    Regla(
        id="texto.ordenar_numeros_inverso",
        patrones=[
            "<texto_ordenar> [lineas de] [<archivo>] {archivo} (de mayor a menor|por numero al reves|por numero de mayor a menor|numericamente al reves)",
        ],
        comando=_con_rutas("sort -nr {archivo}"),
        descripcion="Muestra las líneas ordenadas por su valor numérico, de mayor a menor; el archivo no cambia",
        ejemplos=[
            ("ordenar puntos.txt de mayor a menor", "sort -nr puntos.txt"),
            ("ordena ventas.txt por número al revés", "sort -nr ventas.txt"),
        ],
    ),
    Regla(
        id="texto.quitar_repetidas",
        patrones=[
            "<borrar> [las] (lineas|filas) (repetidas|duplicadas) (de|en) [<archivo>] {archivo}",
            "<borrar> [los] (duplicados|repetidos|repetidas|duplicadas|repeticiones) (de|en) [<archivo>] {archivo}",
            "<ver> [<archivo>] {archivo} sin (lineas repetidas|lineas duplicadas|repetidas|duplicados|repetidos|repeticiones)",
            "<ver> [las] lineas (unicas|distintas|diferentes|sin repetir) de [<archivo>] {archivo}",
        ],
        comando=_con_rutas("sort -u {archivo}"),
        descripcion="Muestra las líneas de un archivo ordenadas y sin repetir; el archivo no cambia",
        ejemplos=[
            ("quitar las líneas repetidas de lista.txt", "sort -u lista.txt"),
            ("ver lista.txt sin duplicados", "sort -u lista.txt"),
        ],
    ),
    Regla(
        id="texto.contar_repetidas",
        patrones=[
            "<texto_contar> [las] (lineas repetidas|lineas duplicadas|repeticiones|repetidas) (de|en) [<archivo>] {archivo}",
            "[<texto_contar>|<dime>] cuantas veces (se repite|aparece|sale|esta) cada linea (de|en) [<archivo>] {archivo}",
        ],
        comando=_con_rutas("sort {archivo} | uniq -c | sort -rn"),
        descripcion="Cuenta cuántas veces sale cada línea de un archivo, con las más repetidas primero",
        ejemplos=[
            ("contar las líneas repetidas de lista.txt", "sort lista.txt | uniq -c | sort -rn"),
            ("cuántas veces se repite cada línea de visitas.log", "sort visitas.log | uniq -c | sort -rn"),
        ],
    ),
    Regla(
        id="texto.comparar",
        patrones=[
            "<texto_comparar> [dos] [<archivo>] {a} (con|y|e) [<archivo>] {b}",
            "[<ver>|<dime>] [las] (diferencias|diferencia) (entre|de) [<archivo>] {a} (y|e|con) [<archivo>] {b}",
            "[<ver>|<dime>] (en que|que) se diferencian {a} (y|e) {b}",
            "[<dime>] que (diferencias|diferencia) hay entre [<archivo>] {a} (y|e) [<archivo>] {b}",
            "[<ver>|<dime>] que (cambia|ha cambiado) entre {a} y {b}",
        ],
        comando=_con_rutas("diff {a} {b}"),
        descripcion="Compara dos archivos y enseña las líneas distintas, marcando de cuál es cada una",
        ejemplos=[
            ("comparar viejo.txt con nuevo.txt", "diff viejo.txt nuevo.txt"),
            ("ver las diferencias entre a.txt y b.txt", "diff a.txt b.txt"),
        ],
    ),
    Regla(
        id="texto.comparar_lado",
        patrones=[
            "<texto_comparar> [dos] [<archivo>] {a} (con|y|e) [<archivo>] {b} (lado a lado|en dos columnas|en columnas|uno al lado del otro)",
        ],
        comando=_con_rutas("diff -y {a} {b}"),
        descripcion="Compara dos archivos poniéndolos uno al lado del otro, en dos columnas",
        ejemplos=[
            ("comparar viejo.txt y nuevo.txt lado a lado", "diff -y viejo.txt nuevo.txt"),
            ("compara a.txt con b.txt en dos columnas", "diff -y a.txt b.txt"),
        ],
    ),
    # --- escribir y cambiar texto ------------------------------------------
    Regla(
        id="texto.escribir",
        patrones=[
            "<texto_escribir> [<texto_palabra>|linea|mensaje] {texto*} %s [<archivo>] {archivo}" % _EN,
            "<texto_poner> (<texto_palabra>|linea|mensaje) {texto*} %s [<archivo>] {archivo}" % _EN,
            "<texto_poner> {puesto*} %s [<archivo>] {archivo}" % _EN,
            "(<texto_escribir>|<texto_poner>) %s <archivo> {archivo} [<texto_palabra>|linea|mensaje] {texto*}" % _EN,
            "(<texto_escribir>|<texto_poner>) %s [<archivo>] {archivo} (<texto_palabra>|linea|mensaje|siguiente) {texto*}" % _EN,
            "<texto_escribir> %s {archivo} {texto*}" % _EN,
        ],
        comando=_escribir,
        descripcion="Escribe un texto en un archivo (lo crea si no existe); si ya tenía algo, lo sustituye",
        ejemplos=[
            ("escribir hola mundo en notas.txt", "echo 'hola mundo' > notas.txt"),
            ('escribe "Lista de la compra" en lista.txt', "echo 'Lista de la compra' > lista.txt"),
            ("escribe en el archivo notas.txt la frase hola", "echo hola > notas.txt"),
        ],
        peligroso=_escribir_peligroso,
        aviso="Vas a sustituir todo lo que hay en {archivo} por el texto nuevo (lo anterior se pierde)",
    ),
    Regla(
        id="texto.anadir",
        patrones=[
            "<anadir> (<texto_palabra>|linea|<texto_contenido>) {texto*} (a|en|al final de) [<archivo>] {archivo}",
            "<anadir> {puesto*} (a|en|al final de) [<archivo>] {archivo}",
            "<texto_escribir> [<texto_palabra>|linea|<texto_contenido>] {texto*} al final de [<archivo>] {archivo}",
            "<texto_poner> (<texto_palabra>|linea|<texto_contenido>) {texto*} al final de [<archivo>] {archivo}",
            "<texto_poner> {puesto*} al final de [<archivo>] {archivo}",
            "<anadir> (a|en|al final de) <archivo> {archivo} [<texto_palabra>|linea] {texto*}",
            "<texto_anotar> (<texto_palabra>|linea|<texto_contenido>) {texto*} %s [<archivo>] {archivo}" % _EN,
            "<texto_anotar> {puesto*} %s [<archivo>] {archivo}" % _EN,
            "<texto_anotar> %s [<archivo>] {archivo} [<texto_palabra>|linea] {texto*}" % _EN,
        ],
        comando=_anadir,
        descripcion="Añade una línea al final de un archivo sin borrar lo que ya tiene (lo crea si no existe)",
        ejemplos=[
            ("añadir leche al final de lista.txt", "echo leche >> lista.txt"),
            ("añade la línea pan y huevos a lista.txt", "echo 'pan y huevos' >> lista.txt"),
            ("anota comprar pan en lista.txt", "echo 'comprar pan' >> lista.txt"),
        ],
    ),
    Regla(
        id="texto.reemplazar",
        patrones=[
            "<texto_reemplazar> [todos los|todas las|todo el|toda la|<texto_palabra>] {buscar*} por {reemplazo*} en [<archivo>] {archivo}",
            "<texto_reemplazar> [todos los|todas las|todo el|toda la|<texto_palabra>] {buscar_con*} con {reemplazo*} en [<archivo>] {archivo}",
            "en [<archivo>] {archivo} <texto_reemplazar> [todos los|todas las|<texto_palabra>] {buscar*} por {reemplazo*}",
        ],
        comando=_reemplazar,
        descripcion="Cambia un texto por otro dentro de un archivo, todas las veces que salga",
        ejemplos=[
            ("reemplazar hola por adiós en notas.txt", "sed -i 's/hola/adiós/g' notas.txt"),
            ("cambia http por https en enlaces.txt", "sed -i 's/http/https/g' enlaces.txt"),
            ('sustituye "1.0" por "2.0" en version.txt', "sed -i 's/1\\.0/2.0/g' version.txt"),
        ],
        peligroso=True,
        aviso="Vas a cambiar el texto dentro de {archivo} directamente (no se guarda copia)",
    ),
    Regla(
        id="texto.borrar_lineas",
        patrones=[
            "<borrar> [las] lineas (que|donde) <texto_contiene> [<texto_palabra>] {texto*} (de|en) [<archivo>] {archivo}",
            "<borrar> [las] lineas con {texto*} (de|en) [<archivo>] {archivo}",
            "<borrar> (de|en) [<archivo>] {archivo} [las] lineas (que|donde) <texto_contiene> {texto*}",
        ],
        comando=_borrar_lineas,
        descripcion="Borra de un archivo las líneas que contienen un texto",
        ejemplos=[
            ("borrar las líneas que contienen error de registro.log", "sed -i '/error/d' registro.log"),
            ("elimina de notas.txt las líneas que tengan borrador", "sed -i '/borrador/d' notas.txt"),
        ],
        peligroso=True,
        aviso="Vas a borrar de {archivo} las líneas que contienen «{texto}» (no se guarda copia)",
    ),
    Regla(
        id="texto.mostrar",
        patrones=[
            "<texto_imprimir> [en pantalla|por pantalla] {puesto*}",
            "<texto_escribir> {texto*} (en|por) [la] (pantalla|terminal|consola)",
            "<texto_escribir> (en|por) [la] (pantalla|terminal|consola) {texto*}",
            "<texto_poner> {puesto*} (en|por) [la] (pantalla|terminal|consola)",
        ],
        comando=_mostrar,
        descripcion="Escribe un texto en la pantalla",
        ejemplos=[
            ("imprime hola mundo", "echo 'hola mundo'"),
            ("escribe hola en pantalla", "echo hola"),
        ],
    ),
    Regla(
        id="texto.mayusculas",
        patrones=[
            "<texto_convertir> {cosa*} (a|en) <texto_mayusculas>",
            "<ver> {cosa*} en <texto_mayusculas>",
            "(<texto_escribir>|guardar|guarda) {cosa*} en <texto_mayusculas>",
        ],
        comando=_tr("lower", "upper"),
        descripcion="Enseña un texto, o lo que tiene un archivo, en MAYÚSCULAS; el archivo no cambia",
        ejemplos=[
            ("pasar notas.txt a mayúsculas", "tr '[:lower:]' '[:upper:]' < notas.txt"),
            ("convierte hola mundo a mayúsculas", "echo 'hola mundo' | tr '[:lower:]' '[:upper:]'"),
        ],
    ),
    Regla(
        id="texto.minusculas",
        patrones=[
            "<texto_convertir> {cosa*} (a|en) <texto_minusculas>",
            "<ver> {cosa*} en <texto_minusculas>",
            "(<texto_escribir>|guardar|guarda) {cosa*} en <texto_minusculas>",
        ],
        comando=_tr("upper", "lower"),
        descripcion="Enseña un texto, o lo que tiene un archivo, en minúsculas; el archivo no cambia",
        ejemplos=[
            ("pasar NOTAS.TXT a minúsculas", "tr '[:upper:]' '[:lower:]' < NOTAS.TXT"),
            ("convierte HOLA a minúsculas", "echo HOLA | tr '[:upper:]' '[:lower:]'"),
        ],
    ),
    Regla(
        id="texto.columna",
        patrones=[
            "(<ver>|<leer>|<dime>|sacar|saca|extraer|extrae|cortar|corta) [la] columna [numero] {n:num} de [<archivo>] {archivo}",
            "(<ver>|<leer>|<dime>|sacar|saca|extraer|extrae|cortar|corta) [la] columna [numero] {n:num} de [<archivo>] {archivo} (separada|separadas|separado|separados) por {sep*}",
        ],
        comando=_columna,
        descripcion="Muestra una columna de un archivo; el separador sale de la extensión o lo dices tú",
        ejemplos=[
            ("ver la columna 2 de datos.csv", "cut -d, -f2 datos.csv"),
            ("muestra la columna 1 de lista.txt", "awk '{print $1}' lista.txt"),
            ("saca la columna 3 de datos.txt separada por punto y coma", "cut -d';' -f3 datos.txt"),
        ],
    ),
]
