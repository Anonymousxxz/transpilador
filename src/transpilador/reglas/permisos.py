"""Reglas de la categoría «Permisos y dueños».

Cada archivo tiene permisos para tres grupos de gente: el dueño (u), su
grupo (g) y los demás (o). Cada uno puede tener r (leer), w (escribir) y
x (ejecutar; en una carpeta, poder entrar). En números: r=4, w=2, x=1, y se
suman: 7 = rwx, 6 = rw-, 5 = r-x, 4 = r--. Así 755 = rwx r-x r-x.
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List

from ..citar import citar_ruta
from ..contexto import Contexto
from ..motor import ErrorTraduccion, Regla, definir_macros
from ..normalizar import normalizar

CATEGORIA = "permisos"
TITULO = "Permisos y dueños"
DESCRIPCION = "Ver y cambiar quién puede leer, escribir o ejecutar un archivo."

definir_macros(
    {
        "permisos_dar": [
            "dar", "da", "dale", "darle", "dele", "poner", "pon", "ponle", "ponerle",
            "anadir", "anade", "anadele", "agregar", "agrega", "agregale",
            "asignar", "asigna", "asignale", "conceder", "concede",
        ],
        "permisos_quitar": [
            "quitar", "quita", "quitale", "quite", "quitarle", "eliminar", "elimina",
            "eliminale", "borrar", "borra", "retirar", "retira", "sacar", "saca",
            "revocar", "revoca",
        ],
        "permisos_permiso": ["permiso", "permisos"],
        "permisos_ejecucion": ["ejecucion", "ejecutar", "ejecutarlo", "ejecutarla", "ejecutarse"],
        "permisos_hacer": [
            "hacer", "haz", "hazlo", "hazla", "haga", "hazme", "volver", "vuelve", "vuelva",
            "convertir", "convierte", "convierta", "convertir en", "convierte en",
            "dejar", "deja", "poner", "pon",
        ],
        "permisos_cambiar": [
            "cambiar", "cambia", "cambie", "cambiale", "modificar", "modifica", "modifique",
            "establecer", "establece", "fijar", "fija", "poner", "pon", "ponle",
        ],
        "permisos_ejecutable": ["ejecutable", "ejecutables"],
        "permisos_privado": ["privado", "privada", "privados", "privadas"],
        "permisos_solo_yo": ["solo yo", "solamente yo", "unicamente yo", "nada mas yo"],
        "permisos_dueno": ["dueno", "duena", "propietario", "propietaria", "owner"],
        "permisos_cosa": ["script", "scripts", "programa", "programas", "archivo", "archivos", "fichero", "ficheros"],
        "permisos_recursivo": [
            # Sin artículos: entre palabras ya se saltan (lo, su, sus, las...).
            "y todo que tiene dentro", "y todo que hay dentro", "y a todo que tiene dentro",
            "y que tiene dentro", "y que hay dentro", "y todo contenido", "y a todo contenido",
            "y contenido", "con todo que tiene dentro", "con todo que hay dentro",
            "con todo contenido", "con contenido", "y todo de dentro", "y subcarpetas",
            "y todas subcarpetas", "con subcarpetas", "con todas subcarpetas",
            "incluidas subcarpetas", "incluyendo subcarpetas", "recursivamente",
            "de forma recursiva", "de manera recursiva", "en recursivo", "recursivo",
        ],
    }
)

_MODO_NUMERO = re.compile(r"[0-7]{3,4}")
_MODO_LETRAS = re.compile(r"[ugoa]*[-+=][rwxXst]*(?:,[ugoa]*[-+=][rwxXst]*)*")
_NOMBRE_USUARIO = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\$?")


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


def _rutas(valores: List[Any]) -> str:
    return " ".join(citar_ruta(v) for v in valores)


def _con_rutas(plantilla: str):
    """Como una plantilla normal, pero cita las rutas con citar_ruta ("-x" → "./-x")."""

    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        datos = {
            k: " ".join(citar_ruta(x) for x in valor) if isinstance(valor, list) else citar_ruta(valor)
            for k, valor in v.items()
        }
        return plantilla.format(**datos)

    return generar


def _modo(valor: Any) -> str:
    texto = str(valor)
    if _MODO_NUMERO.fullmatch(texto) or _MODO_LETRAS.fullmatch(texto):
        return texto
    raise ErrorTraduccion(
        "«%s» no es un permiso válido. Dímelo con tres cifras del 0 al 7 (como 755 o 644) "
        "o con palabras, por ejemplo: hacer ejecutable script.sh" % texto
    )


def _todos_pueden_escribir(modo: str) -> bool:
    """True si ``modo`` deja escribir a cualquier usuario del equipo (o+w)."""
    if _MODO_NUMERO.fullmatch(modo):
        return bool(int(modo[-1]) & 2)
    return any(re.match(r"[ugoa]*[ao][ugoa]*[+=][rwxXst]*w", parte) for parte in modo.split(","))


def _usuario(valor: Any) -> str:
    texto = str(valor)
    if normalizar(texto) in ("mi", "yo", "mismo"):
        return "$USER"
    if re.fullmatch(r"\$\{?[A-Za-z_]\w*\}?", texto):
        return texto  # $USER, ${USER}
    partes = texto.split(":")
    if len(partes) <= 2 and any(partes) and all(_NOMBRE_USUARIO.fullmatch(p) for p in partes if p):
        return texto
    raise ErrorTraduccion("«%s» no parece un nombre de usuario ni de grupo (por ejemplo: pepe o staff)." % texto)


# ---------------------------------------------------------------------------
# Generadores de comandos
# ---------------------------------------------------------------------------


def _ver(v: Dict[str, Any], ctx: Contexto) -> str:
    if "carpeta" in v:
        return "ls -ld " + citar_ruta(v["carpeta"])  # -d: la carpeta en sí, no lo que tiene dentro
    archivos = v.get("archivos")
    if not archivos:
        return "ls -l"
    opcion = "-ld" if any(_es_carpeta(a, ctx) for a in archivos) else "-l"
    return "ls %s %s" % (opcion, _rutas(archivos))


def _privado(v: Dict[str, Any], ctx: Contexto) -> str:
    if "carpeta" in v:
        return "chmod 700 " + citar_ruta(v["carpeta"])
    archivos = v["archivos"]
    carpetas = sum(1 for a in archivos if _es_carpeta(a, ctx))
    if carpetas == 0:
        modo = "600"
    elif carpetas == len(archivos):
        modo = "700"
    else:
        modo = "go-rwx"  # mezcla de archivos y carpetas: quitar todo al grupo y a los demás
    return "chmod %s %s" % (modo, _rutas(archivos))


def _numerico(v: Dict[str, Any], ctx: Contexto) -> str:
    return "chmod %s %s" % (_modo(v["modo"]), _rutas(v["archivos"]))


def _numerico_peligroso(v: Dict[str, Any], ctx: Contexto) -> bool:
    modo = str(v.get("modo", ""))
    return bool(_MODO_NUMERO.fullmatch(modo) or _MODO_LETRAS.fullmatch(modo)) and _todos_pueden_escribir(modo)


def _recursivo(v: Dict[str, Any], ctx: Contexto) -> str:
    modo = _modo(v["modo"])
    if _MODO_NUMERO.fullmatch(modo) and not int(modo[-3]) & 1:
        raise ErrorTraduccion(
            "Con %s ya no se podría entrar en la carpeta ni en las de dentro (les faltaría el permiso "
            "de ejecutar, que en una carpeta es el que deja entrar). Usa 755 o 700." % modo
        )
    return "chmod -R %s %s" % (modo, citar_ruta(v["carpeta"]))


def _chown(recursivo: bool):
    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        dueno = _usuario(v["usuario"]) if "usuario" in v else "$USER"
        if "grupo" in v:
            dueno += ":" + _usuario(v["grupo"])
        objetivos = v["archivos"] if "archivos" in v else [v["carpeta"]]
        opcion = "-R " if recursivo else ""
        return "%schown %s%s %s" % (ctx.sudo, opcion, dueno, _rutas(objetivos))

    return generar


def _chgrp(v: Dict[str, Any], ctx: Contexto) -> str:
    return "%schgrp %s %s" % (ctx.sudo, _usuario(v["grupo"]), _rutas(v["archivos"]))


_A = "(a|en|para)"
_DE_QUE = "[<archivo>|<carpeta>]"

REGLAS: List[Regla] = [
    Regla(
        id="permisos.ver",
        patrones=[
            "<ver> [los] <permisos_permiso> de [<todo>] <archivo> [<aqui>]",
            "<ver> [los] <permisos_permiso> [<aqui>]",
            "<ver> [los] <permisos_permiso> de [<archivo>] {archivos...}",
            "<ver> [los] <permisos_permiso> de <carpeta> {carpeta}",
            "[<dime>] que <permisos_permiso> (tiene|tienen) [<archivo>] {archivos...}",
            "[<dime>] que <permisos_permiso> tiene <carpeta> {carpeta}",
            "[<dime>] quien puede (leer|escribir en|escribir|ejecutar|abrir|modificar|usar|tocar|borrar) [<archivo>] {archivos...}",
            "[<dime>] quien puede (entrar en|abrir|ver|usar) <carpeta> {carpeta}",
            "[<dime>] (quien es|de quien es) <permisos_dueno> de [<archivo>] {archivos...}",
            "[<dime>] (quien es|de quien es) <permisos_dueno> de <carpeta> {carpeta}",
            "[<dime>] de quien (es|son) [<archivo>] {archivos...}",
            "[<dime>] de quien es <carpeta> {carpeta}",
        ],
        comando=_ver,
        descripcion="Muestra el dueño y los permisos: quién puede leer, cambiar o ejecutar cada archivo",
        ejemplos=[
            ("ver los permisos de notas.txt", "ls -l notas.txt"),
            ("qué permisos tiene script.sh", "ls -l script.sh"),
            ("ver los permisos de la carpeta fotos", "ls -ld fotos"),
            ("ver los permisos de los archivos", "ls -l"),
        ],
    ),
    Regla(
        id="permisos.ejecutable",
        patrones=[
            "<permisos_hacer> <permisos_ejecutable> [<permisos_cosa>] {archivos...}",
            "<permisos_hacer> [<permisos_cosa>] {archivos...} <permisos_ejecutable>",
            "<permisos_hacer> que [<permisos_cosa>] {archivos...} (sea|sean) <permisos_ejecutable>",
            "<permisos_hacer> que [<permisos_cosa>] {archivos...} se (pueda|puedan) ejecutar",
            "<permisos_dar> [el] <permisos_permiso> (de|para) <permisos_ejecucion> %s [<permisos_cosa>] {archivos...}" % _A,
            "(que|para que) se (pueda|puedan) ejecutar [<permisos_cosa>] {archivos...}",
        ],
        comando=_con_rutas("chmod +x {archivos}"),
        descripcion="Hace que el archivo se pueda ejecutar como un programa",
        ejemplos=[
            ("hacer ejecutable script.sh", "chmod +x script.sh"),
            ("dar permisos de ejecución a instalar.sh", "chmod +x instalar.sh"),
            ("haz que programa.py se pueda ejecutar", "chmod +x programa.py"),
        ],
    ),
    Regla(
        id="permisos.quitar_ejecucion",
        patrones=[
            "<permisos_quitar> [el] <permisos_permiso> (de|para) <permisos_ejecucion> (a|de|en) [<permisos_cosa>] {archivos...}",
            "<permisos_hacer> que [<permisos_cosa>] {archivos...} no (sea|sean) <permisos_ejecutable>",
            "<permisos_hacer> que [<permisos_cosa>] {archivos...} no se (pueda|puedan) ejecutar",
            "<permisos_hacer> [<permisos_cosa>] {archivos...} no <permisos_ejecutable>",
            "(que|para que) no se (pueda|puedan) ejecutar [<permisos_cosa>] {archivos...}",
        ],
        comando=_con_rutas("chmod -x {archivos}"),
        descripcion="Quita el permiso de ejecutar un archivo",
        ejemplos=[
            ("quitar el permiso de ejecución a script.sh", "chmod -x script.sh"),
            ("haz que notas.txt no sea ejecutable", "chmod -x notas.txt"),
        ],
    ),
    Regla(
        id="permisos.privado",
        patrones=[
            "<permisos_hacer> <permisos_privado> [<archivo>] {archivos...}",
            "<permisos_hacer> [<archivo>] {archivos...} <permisos_privado>",
            "<permisos_hacer> <permisos_privado> <carpeta> {carpeta}",
            "<permisos_hacer> <carpeta> {carpeta} <permisos_privado>",
            "(que|para que) <permisos_solo_yo> (pueda|puedo) (leer|ver|abrir|usar|tocar|modificar|editar|acceder a) [<archivo>] {archivos...}",
            "(que|para que) <permisos_solo_yo> (pueda|puedo) (entrar en|acceder a|ver|usar|abrir) <carpeta> {carpeta}",
            "(que|para que) nadie (mas|salvo yo|excepto yo|menos yo) pueda (leer|ver|abrir|usar|tocar) [<archivo>] {archivos...}",
        ],
        comando=_privado,
        descripcion="Solo tú podrás leerlo y cambiarlo (y entrar, si es una carpeta); los demás, nada",
        ejemplos=[
            ("hacer privado notas.txt", "chmod 600 notas.txt"),
            ("que solo yo pueda leer claves.txt", "chmod 600 claves.txt"),
            ("haz privada la carpeta diario", "chmod 700 diario"),
        ],
    ),
    Regla(
        id="permisos.solo_lectura",
        patrones=[
            "<permisos_hacer> [<archivo>] {archivos...} [de|en|como|a] solo (lectura|de lectura|para leer)",
            "<permisos_hacer> [de|en] solo (lectura|de lectura) [<archivo>] {archivos...}",
            "(que|para que) no se (pueda|puedan) (modificar|cambiar|escribir en|editar|tocar|sobrescribir) [<archivo>] {archivos...}",
            "(proteger|protege|proteja) [<archivo>] {archivos...} (contra escritura|contra cambios|de cambios)",
            "<permisos_quitar> [el] <permisos_permiso> (de|para) (escritura|escribir) (a|de|en) [<archivo>] {archivos...}",
        ],
        comando=_con_rutas("chmod a-w {archivos}"),
        descripcion="Lo deja de solo lectura: nadie podrá modificarlo, ni siquiera tú",
        ejemplos=[
            ("hacer notas.txt de solo lectura", "chmod a-w notas.txt"),
            ("que no se pueda modificar contrato.pdf", "chmod a-w contrato.pdf"),
        ],
    ),
    Regla(
        id="permisos.escritura",
        patrones=[
            "<permisos_dar> [el] <permisos_permiso> (de|para) (escritura|escribir|modificar|modificarlo|editar|editarlo) %s [<archivo>] {archivos...}" % _A,
            "<permisos_quitar> [el] [modo] solo lectura (a|de) [<archivo>] {archivos...}",
            "(que|para que) (pueda|puedo|se pueda) (modificar|escribir en|editar|cambiar) [<archivo>] {archivos...}",
        ],
        comando=_con_rutas("chmod u+w {archivos}"),
        descripcion="Te deja modificar el archivo otra vez, si eres su dueño",
        ejemplos=[
            ("dar permiso de escritura a notas.txt", "chmod u+w notas.txt"),
            ("quitar el solo lectura a notas.txt", "chmod u+w notas.txt"),
        ],
    ),
    Regla(
        id="permisos.todos_leer",
        patrones=[
            "(que|para que) (todos|todo el mundo|cualquiera|los demas|cualquier usuario) (pueda|puedan) (leer|ver|abrir) [<archivo>] {archivos...}",
            "<permisos_dar> [el] <permisos_permiso> (de|para) (lectura|leer) a (todos|todo el mundo|los demas) (en|para|de) [<archivo>] {archivos...}",
        ],
        comando=_con_rutas("chmod a+r {archivos}"),
        descripcion="Deja que cualquier usuario del equipo pueda leer el archivo",
        ejemplos=[
            ("que todos puedan leer manual.txt", "chmod a+r manual.txt"),
            ("dar permiso de lectura a todo el mundo en web.html", "chmod a+r web.html"),
        ],
    ),
    Regla(
        id="permisos.numerico",
        patrones=[
            "<permisos_dar> [los] <permisos_permiso> {modo} %s %s {archivos...}" % (_A, _DE_QUE),
            "<permisos_cambiar> [los] <permisos_permiso> de %s {archivos...} (a|por) {modo}" % _DE_QUE,
        ],
        comando=_numerico,
        descripcion="Pone permisos con cifras, como 755 (7 todo, 6 leer y escribir, 5 leer y ejecutar, 4 leer)",
        ejemplos=[
            ("dar permisos 755 a script.sh", "chmod 755 script.sh"),
            ("cambiar los permisos de notas.txt a 644", "chmod 644 notas.txt"),
            ("pon permisos 700 a programa", "chmod 700 programa"),
        ],
        peligroso=_numerico_peligroso,
        aviso="Con {modo}, cualquier usuario del equipo podrá modificar {archivos}",
    ),
    Regla(
        id="permisos.recursivo",
        patrones=[
            "<permisos_dar> [los] <permisos_permiso> {modo} %s [<carpeta>] {carpeta} <permisos_recursivo>" % _A,
            "<permisos_cambiar> [los] <permisos_permiso> de [<carpeta>] {carpeta} <permisos_recursivo> (a|por) {modo}",
            "<permisos_cambiar> [los] <permisos_permiso> de [<carpeta>] {carpeta} (a|por) {modo} <permisos_recursivo>",
            "<permisos_cambiar> <permisos_recursivo> [los] <permisos_permiso> de [<carpeta>] {carpeta} (a|por) {modo}",
        ],
        comando=_recursivo,
        descripcion="Cambia los permisos de una carpeta y de todo lo que tiene dentro",
        ejemplos=[
            ("dar permisos 755 a la carpeta web y todo su contenido", "chmod -R 755 web"),
            ("cambiar los permisos de proyecto recursivamente a 700", "chmod -R 700 proyecto"),
        ],
        peligroso=True,
        aviso="Vas a cambiar a {modo} los permisos de {carpeta} y de todo lo que hay dentro",
    ),
    Regla(
        id="permisos.dueno",
        patrones=[
            "<permisos_cambiar> [el] <permisos_dueno> de %s {archivos...} (a|por|para) {usuario}" % _DE_QUE,
            "<permisos_cambiar> [el] <permisos_dueno> de %s {archivos...} (a|para) (mi mismo|mi misma)" % _DE_QUE,
            "<permisos_cambiar> [el] <permisos_dueno> de %s {archivos...} (a|por|para) {usuario} y [el] grupo (a|por) {grupo}" % _DE_QUE,
            "<permisos_hacer> [a] {usuario} <permisos_dueno> de %s {archivos...}" % _DE_QUE,
            "(que|para que) {usuario} sea [el] <permisos_dueno> de %s {archivos...}" % _DE_QUE,
            "(hacerme|hazme|haceme) <permisos_dueno> de %s {archivos...}" % _DE_QUE,
            "(que|para que) (yo sea|sea yo) [el] <permisos_dueno> de %s {archivos...}" % _DE_QUE,
        ],
        comando=_chown(recursivo=False),
        descripcion="Cambia el dueño de un archivo (y, si quieres, su grupo); puede pedirte tu contraseña",
        ejemplos=[
            ("cambiar el dueño de notas.txt a pepe", "sudo chown pepe notas.txt"),
            ("hazme dueño de web.html", "sudo chown $USER web.html"),
            ("cambia el dueño de datos.db a ana y el grupo a staff", "sudo chown ana:staff datos.db"),
        ],
        peligroso=True,
        aviso="Vas a cambiar el dueño de {archivos} (se hace como administrador)",
    ),
    Regla(
        id="permisos.dueno_recursivo",
        patrones=[
            "<permisos_cambiar> [el] <permisos_dueno> de [<carpeta>] {carpeta} <permisos_recursivo> (a|por|para) {usuario}",
            "<permisos_cambiar> [el] <permisos_dueno> de [<carpeta>] {carpeta} (a|por|para) {usuario} <permisos_recursivo>",
            "(hacerme|hazme|haceme) <permisos_dueno> de [<carpeta>] {carpeta} <permisos_recursivo>",
        ],
        comando=_chown(recursivo=True),
        descripcion="Cambia el dueño de una carpeta y de todo lo que hay dentro; puede pedirte tu contraseña",
        ejemplos=[
            ("cambiar el dueño de la carpeta web y todo su contenido a pepe", "sudo chown -R pepe web"),
            ("hazme dueño de proyecto y todo lo que tiene dentro", "sudo chown -R $USER proyecto"),
        ],
        peligroso=True,
        aviso="Vas a cambiar el dueño de {carpeta} y de todo lo que hay dentro",
    ),
    Regla(
        id="permisos.grupo",
        patrones=[
            "<permisos_cambiar> [el] grupo de %s {archivos...} (a|por|para) {grupo}" % _DE_QUE,
        ],
        comando=_chgrp,
        descripcion="Cambia el grupo al que pertenece un archivo; puede pedirte tu contraseña",
        ejemplos=[
            ("cambiar el grupo de informe.pdf a contabilidad", "sudo chgrp contabilidad informe.pdf"),
            ("cambia el grupo de la carpeta web a www-data", "sudo chgrp www-data web"),
        ],
        peligroso=True,
        aviso="Vas a cambiar el grupo de {archivos} a {grupo}",
    ),
]
