"""Reglas de la categoría «Git (control de versiones)».

Git guarda «fotos» de tu proyecto (commits) para poder ver qué ha cambiado,
volver atrás y compartirlo en GitHub, GitLab... Lo que puede hacerte perder
trabajo (deshacer cambios, borrar ramas, ``reset --hard``) pide confirmación.

Se usan las órdenes modernas y fáciles de recordar: ``git switch`` para las
ramas y ``git restore`` para deshacer cambios.
"""

from __future__ import annotations

import os
import re
import shlex
from typing import Any, Dict, List

from ..citar import citar_bash, citar_lista
from ..contexto import Contexto
from ..motor import MACROS, Regla, definir_macros
from ..normalizar import normalizar

CATEGORIA = "git"
TITULO = "Git (control de versiones)"
DESCRIPCION = "Guardar versiones de tu proyecto, ver cambios y subirlos a GitHub."


def _mas(macro: str, *formas: str) -> List[str]:
    """Una macro del motor más formas en primera persona ("cómo creo una rama")."""
    return list(MACROS[macro]) + list(formas)


definir_macros(
    {
        "git_rama": ["rama", "ramas", "branch", "branches"],
        "git_repo": ["repositorio", "repo"],
        "git_remoto": [
            "github", "gitlab", "bitbucket", "codeberg", "remoto", "repositorio remoto",
            "servidor remoto", "origin", "nube",
        ],
        "git_guardar": ["guardar", "guarda", "guarde", "guardame", "guardo", "salvar", "salva"],
        "git_subir": [
            "subir", "sube", "suba", "subeme", "subelo", "subelos", "enviar", "envia",
            "envie", "mandar", "manda", "empujar", "empuja", "pushear", "pushea", "subo", "envio",
        ],
        "git_traer": ["traer", "trae", "traiga", "traeme", "traigo", "recibir", "recibe", "bajo"],
        "git_deshacer": [
            "deshacer", "deshaz", "deshaga", "deshazme", "descartar", "descarta",
            "descarte", "deshago", "descarto", "tirar", "tira",
        ],
        "git_fusionar": [
            "fusionar", "fusiona", "fusione", "unir", "une", "mezclar", "mezcla",
            "juntar", "junta", "integrar", "integra", "combinar", "combina",
            "fusiono", "mezclo", "junto", "integro", "combino",
        ],
        "git_volver": ["volver", "vuelve", "vuelva", "regresar", "regresa", "regrese", "vuelvo", "regreso"],
        "git_configurar": [
            "configurar", "configura", "configure", "poner", "pon", "ponme", "establecer",
            "establece", "cambiar", "cambia", "fijar", "fija", "definir", "define", "configuro", "pongo",
        ],
        # Las del motor (<crear>, <borrar>...) más la primera persona.
        "git_crear": _mas("crear", "creo", "hago", "genero"),
        "git_anadir": _mas("anadir", "anado", "agrego", "incluyo"),
        "git_borrar": _mas("borrar", "borro", "elimino", "quito"),
        "git_renombrar": _mas("renombrar", "renombro", "cambio nombre de"),
        "git_actualizar": _mas("actualizar", "actualizo"),
        "git_comprobar": _mas("comprobar", "compruebo", "reviso", "verifico"),
        "git_cambiar": _mas("entrar", "cambio", "me cambio", "paso", "me paso"),
    }
)


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------


def _citar_texto(texto: Any) -> str:
    """Mensajes y nombres entre comillas dobles, como en los tutoriales.

    ``git commit -m "primera versión"``. Si el texto tiene símbolos que bash
    interpretaría dentro de comillas dobles ($, `, \\, "), se usan simples.
    """
    t = str(texto)
    if t and not re.search(r'["$`\\]', t):
        return '"%s"' % t
    return shlex.quote(t)


def _citar_patron(valor: Any) -> str:
    """Para .gitignore: comillas si hace falta para que bash no expanda *.log."""
    return shlex.quote(str(valor))


_RE_ESQUEMA = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")
_RE_DOMINIO = re.compile(r"^(?:[A-Za-z0-9-]+\.)+(?:com|org|net|io|dev|es|co|me|xyz|ht)/", re.IGNORECASE)


def _url_repositorio(url: Any) -> str:
    """``github.com/ana/web`` → ``https://github.com/ana/web`` (git necesita el https://)."""
    texto = str(url)
    if _RE_ESQUEMA.match(texto) or texto.startswith("git@") or not _RE_DOMINIO.match(texto):
        return citar_bash(url)
    return citar_bash("https://" + texto)


# "el commit anterior" es el de antes del último (HEAD~1); "el último", HEAD.
REFERENCIAS = {
    "anterior": "HEAD~1", "previo": "HEAD~1", "penultimo": "HEAD~1",
    "ultimo": "HEAD", "actual": "HEAD",
}


def _referencia(commit: Any) -> str:
    """Un commit: su código (a1b2c3d) o una palabra como «anterior» → HEAD~1."""
    if not getattr(commit, "citado", False):
        referencia = REFERENCIAS.get(normalizar(str(commit)))
        if referencia:
            return referencia
    return citar_bash(commit)


def _recursivo(rutas: List[Any], ctx: Contexto) -> str:
    """``-r `` si alguna ruta es una carpeta (git rm lo necesita para carpetas)."""
    for ruta in rutas:
        destino = os.path.join(ctx.cwd, os.path.expanduser(str(ruta)))
        if os.path.isdir(destino):
            return "-r "
    return ""


# ---------------------------------------------------------------------------
# Funciones de las reglas
# ---------------------------------------------------------------------------


def _clonar(v: Dict[str, Any], ctx: Contexto) -> str:
    comando = "git clone " + _url_repositorio(v["url"])
    if "carpeta" in v:
        comando += " " + citar_bash(v["carpeta"])
    return comando


def _historial(v: Dict[str, Any], ctx: Contexto) -> str:
    comando = "git log --oneline --graph -n %d" % v.get("n", 20)
    if "rama" in v:
        comando += " " + citar_bash(v["rama"])
    return comando


def _commit(v: Dict[str, Any], ctx: Contexto) -> str:
    if "mensaje" in v:
        return "git commit -m " + _citar_texto(v["mensaje"])
    return "git commit"


def _guardar_cambios(v: Dict[str, Any], ctx: Contexto) -> str:
    return "git add -A && " + _commit(v, ctx)


def _publicar_rama(v: Dict[str, Any], ctx: Contexto) -> str:
    rama = citar_bash(v["rama"]) if "rama" in v else "HEAD"
    return "git push -u origin " + rama


def _fusionar(v: Dict[str, Any], ctx: Contexto) -> str:
    comando = "git merge " + citar_bash(v["rama"])
    if "destino" in v:
        # "fusionar dev en main": primero hay que estar en main.
        comando = "git switch %s && %s" % (citar_bash(v["destino"]), comando)
    return comando


def _quitar_preparado(v: Dict[str, Any], ctx: Contexto) -> str:
    archivos = citar_lista(v["archivos"]) if v.get("archivos") else "."
    return "git restore --staged " + archivos


def _dejar_de_seguir(v: Dict[str, Any], ctx: Contexto) -> str:
    return "git rm %s--cached %s" % (_recursivo(v["archivos"], ctx), citar_lista(v["archivos"]))


def _borrar_del_repositorio(v: Dict[str, Any], ctx: Contexto) -> str:
    return "git rm %s%s" % (_recursivo(v["archivos"], ctx), citar_lista(v["archivos"]))


def _ignorar(v: Dict[str, Any], ctx: Contexto) -> str:
    patrones = v["archivos"]
    if len(patrones) == 1:
        return "echo %s >> .gitignore" % _citar_patron(patrones[0])
    return "printf '%%s\\n' %s >> .gitignore" % " ".join(_citar_patron(p) for p in patrones)


def _anadir_remoto(v: Dict[str, Any], ctx: Contexto) -> str:
    nombre = citar_bash(v["nombre"]) if "nombre" in v else "origin"
    return "git remote add %s %s" % (nombre, _url_repositorio(v["url"]))


def _configurar_nombre(v: Dict[str, Any], ctx: Contexto) -> str:
    return "git config --global user.name " + _citar_texto(v["nombre"])


def _configurar_email(v: Dict[str, Any], ctx: Contexto) -> str:
    return "git config --global user.email " + _citar_texto(v["email"])


def _revertir(v: Dict[str, Any], ctx: Contexto) -> str:
    return "git revert " + (_referencia(v["commit"]) if "commit" in v else "HEAD")


def _con_commit(orden: str):
    """Función-plantilla: ``orden`` y, si se ha dicho, el commit."""

    def generar(v: Dict[str, Any], ctx: Contexto) -> str:
        return orden + (" " + _referencia(v["commit"]) if "commit" in v else "")

    return generar


# ---------------------------------------------------------------------------
# Reglas
# ---------------------------------------------------------------------------

REGLAS: List[Regla] = [
    # --- Empezar ---------------------------------------------------------
    Regla(
        id="git.iniciar",
        patrones=[
            "(<git_crear>|iniciar|inicia|inicializar|inicializa|inicialice|empezar|empieza|comenzar|comienza) "
            "[nuevo] <git_repo> [git|de git|nuevo] [<aqui>]",
            "(iniciar|inicia|inicializar|inicializa|inicialice) git [<aqui>]",
            "(usar|empezar a usar|empieza a usar|comenzar a usar) git [<aqui>]",
            "(<git_crear>|iniciar|inicia|inicializar|inicializa) [nuevo] <git_repo> [git|de git|nuevo] "
            "(en|llamado|que se llame) [<carpeta>] {carpeta}",
        ],
        comando="git init {carpeta}",
        descripcion="Convierte la carpeta en un repositorio de git (crea la carpeta oculta .git)",
        ejemplos=[
            ("crear un repositorio git", "git init"),
            ("inicializar git aquí", "git init"),
            ("crea un repositorio nuevo llamado web", "git init web"),
        ],
    ),
    Regla(
        id="git.clonar",
        patrones=[
            "(clonar|clona|clone|clonarme|clonate) [<git_repo>|proyecto] {url}",
            "(clonar|clona|clone|clonarme|clonate) [<git_repo>|proyecto] {url} en [<carpeta>] {carpeta}",
            "<descargar> (<git_repo>|proyecto de git) {url}",
            "<descargar> (<git_repo>|proyecto de git) {url} en [<carpeta>] {carpeta}",
            "<descargar> {url} con git",
        ],
        comando=_clonar,
        descripcion="Descarga una copia de un repositorio con todo su historial",
        ejemplos=[
            ("clonar https://github.com/ana/web.git", "git clone https://github.com/ana/web.git"),
            ("clona github.com/ana/web en la carpeta pruebas", "git clone https://github.com/ana/web pruebas"),
            ("descargar el repositorio https://gitlab.com/ana/juego", "git clone https://gitlab.com/ana/juego"),
        ],
    ),
    # --- Ver qué ha pasado -------------------------------------------------
    Regla(
        id="git.estado",
        patrones=[
            "<ver> estado [de git|de <git_repo>|de cambios]",
            "<dime> estado [de git|de <git_repo>]",
            "estado [de git|de <git_repo>]",
            "git estado",
            "como (esta|va) <git_repo>",
            "que (archivos|ficheros) (he cambiado|han cambiado|he modificado|han modificado|estan sin guardar|"
            "faltan por guardar)",
            "que (ha cambiado|he cambiado|he modificado|hay sin guardar|falta por guardar|hay pendiente)",
        ],
        comando="git status",
        descripcion="Muestra qué archivos han cambiado y cuáles están preparados para guardarse",
        ejemplos=[
            ("ver el estado del repositorio", "git status"),
            ("qué archivos he cambiado", "git status"),
            ("estado de git", "git status"),
        ],
    ),
    Regla(
        id="git.diferencias",
        patrones=[
            "<ver> (cambios|modificaciones|diferencias) "
            "[sin guardar|pendientes|no guardados|de git|de <git_repo>|<aqui>]",
            "<ver> (cambios|modificaciones|diferencias) (de|en) [<archivo>|<carpeta>] {archivo}",
            "que he (cambiado|modificado|tocado) en [<archivo>|<carpeta>] {archivo}",
        ],
        comando="git diff {archivo}",
        descripcion="Muestra línea a línea lo que has cambiado y aún no has preparado",
        ejemplos=[
            ("ver los cambios", "git diff"),
            ("ver los cambios de notas.txt", "git diff notas.txt"),
            ("qué he cambiado en index.html", "git diff index.html"),
        ],
    ),
    Regla(
        id="git.diferencias_preparadas",
        patrones=[
            "<ver> (cambios|modificaciones) (preparados|anadidos|en stage|que voy a guardar|de proximo commit|"
            "listos para commit)",
        ],
        comando="git diff --staged",
        descripcion="Muestra los cambios ya preparados, los que irán en la próxima versión guardada",
        ejemplos=[
            ("ver los cambios preparados", "git diff --staged"),
            ("muestra los cambios del próximo commit", "git diff --staged"),
        ],
    ),
    Regla(
        id="git.historial",
        patrones=[
            "<ver> historial (de git|de <git_repo>|de commits|de cambios|de versiones)",
            "historial (de git|de <git_repo>|de commits|de cambios|de versiones)",
            "<ver> [ultimos] commits",
            "<ver> ultimos {n:num} commits",
            "<ver> {n:num} ultimos commits",
            "<ver> historial de <git_rama> {rama}",
            "<ver> [ultimas] versiones guardadas",
            "<ver> ultimas {n:num} versiones [guardadas]",
            "<ver> {n:num} ultimas versiones [guardadas]",
            "que versiones (hay|tengo) guardadas",
        ],
        comando=_historial,
        descripcion="Muestra las últimas versiones guardadas, una por línea y con un dibujo de las ramas",
        ejemplos=[
            ("ver el historial de git", "git log --oneline --graph -n 20"),
            ("ver las versiones guardadas", "git log --oneline --graph -n 20"),
            ("ver los últimos 5 commits", "git log --oneline --graph -n 5"),
            ("ver el historial de la rama dev", "git log --oneline --graph -n 20 dev"),
        ],
    ),
    Regla(
        id="git.historial_archivo",
        patrones=[
            "[<ver>] historial (de|de cambios de) <archivo> {archivo}",
            "[<ver>] historial de cambios de {archivo}",
            "<ver> commits que (tocan|cambian|modifican|tocaron|cambiaron) [<archivo>|<carpeta>] {archivo}",
        ],
        comando="git log --oneline -- {archivo}",
        descripcion="Muestra las versiones guardadas que han cambiado un archivo, una por línea",
        ejemplos=[
            ("ver el historial del archivo app.py", "git log --oneline -- app.py"),
            ("historial de cambios de notas.txt", "git log --oneline -- notas.txt"),
        ],
    ),
    Regla(
        id="git.ver_commit",
        patrones=[
            "<ver> ultimo commit",
            "<ver> commit {commit}",
            "<ver> (cambios|modificaciones) de commit {commit}",
            "que (cambio|se cambio|hay) en commit {commit}",
            "que (cambio|se cambio|hay) en ultimo commit",
            "<ver> ultima version guardada",
            "<ver> version guardada {commit}",
            "que (cambio|se cambio|hay) en ultima version [guardada]",
            "que (cambio|se cambio|hay) en version [guardada] {commit}",
        ],
        comando=_con_commit("git show"),
        descripcion="Muestra qué cambió en una versión guardada (si no dices cuál, en la última)",
        ejemplos=[
            ("ver el último commit", "git show"),
            ("ver el commit a1b2c3d", "git show a1b2c3d"),
        ],
    ),
    Regla(
        id="git.autor_lineas",
        patrones=[
            "[<ver>|<dime>] quien (cambio|ha cambiado|escribio|ha escrito|modifico|ha modificado|toco|ha tocado|hizo) "
            "[cada linea de|cada linea en|cada cambio de|cada cambio en] [<archivo>] {archivo}",
            "<ver> (autor|autores) de cada linea de [<archivo>] {archivo}",
        ],
        comando="git blame {archivo}",
        descripcion="Muestra quién cambió cada línea de un archivo y en qué versión",
        ejemplos=[
            ("quién cambió cada línea de app.py", "git blame app.py"),
            ("quién ha escrito notas.txt", "git blame notas.txt"),
        ],
    ),
    # --- Guardar versiones (commits) ---------------------------------------
    Regla(
        id="git.anadir",
        patrones=[
            "<git_anadir> [<archivo>|<carpeta>] {archivos...} a "
            "(git|<git_repo>|commit|proximo commit|stage|area de preparacion)",
            "<git_anadir> a (git|commit|proximo commit|stage) [<archivo>|<carpeta>] {archivos...}",
            "(preparar|prepara) [<archivo>|<carpeta>] {archivos...} para commit",
        ],
        comando="git add {archivos}",
        descripcion="Prepara archivos para guardarlos en la próxima versión",
        ejemplos=[
            ("añadir notas.txt a git", "git add notas.txt"),
            ("agrega index.html y estilos.css al repositorio", "git add index.html estilos.css"),
        ],
    ),
    Regla(
        id="git.anadir_todo",
        patrones=[
            "<git_anadir> <todo> [<archivo>|cambios] [a git|a <git_repo>|a commit|a proximo commit|a stage]",
            "<git_anadir> cambios [a git|a <git_repo>|a commit|a stage]",
            "(preparar|prepara) <todo> [<archivo>|cambios] [para commit]",
        ],
        comando="git add -A",
        descripcion="Prepara todos los cambios para la próxima versión, también archivos nuevos y borrados",
        ejemplos=[
            ("añadir todo a git", "git add -A"),
            ("agrega todos los cambios", "git add -A"),
        ],
    ),
    Regla(
        id="git.commit",
        patrones=[
            "<git_crear> commit",
            "<git_crear> commit con mensaje {mensaje*}",
            "<git_crear> commit {mensaje}",
            "(confirmar|confirma|confirme|commitear|commitea) [<todo>] cambios [preparados]",
            "(confirmar|confirma|confirme|commitear|commitea) [cambios] con mensaje {mensaje*}",
            "commit con mensaje {mensaje*}",
            "commit",
        ],
        comando=_commit,
        descripcion="Guarda en una versión nueva lo que has preparado, con el mensaje que le pongas",
        ejemplos=[
            ('hacer commit con el mensaje "arreglo del menú"', 'git commit -m "arreglo del menú"'),
            ("haz un commit", "git commit"),
        ],
    ),
    Regla(
        id="git.guardar_cambios",
        patrones=[
            "<git_guardar> cambios",
            "<git_guardar> (cambios|<todo>) en (git|<git_repo>)",
            "<git_guardar> (cambios|<todo>|version) [en git|en <git_repo>] con mensaje {mensaje*}",
            "<git_guardar> (cambios|version) [en git|en <git_repo>] {mensaje}",
            "<git_guardar> [nueva] version [nueva] [en git|en <git_repo>]",
            "<git_crear> commit (de|con) <todo> [<archivo>|cambios]",
            "<git_crear> commit (de|con) <todo> [<archivo>|cambios] con mensaje {mensaje*}",
        ],
        comando=_guardar_cambios,
        descripcion="Prepara todos los cambios y los guarda en una versión nueva, con el mensaje que le pongas",
        ejemplos=[
            ("guardar cambios con el mensaje primera versión", 'git add -A && git commit -m "primera versión"'),
            ('guarda los cambios "login terminado"', 'git add -A && git commit -m "login terminado"'),
            ("guardar los cambios", "git add -A && git commit"),
        ],
    ),
    Regla(
        id="git.apartar",
        patrones=[
            "(<git_guardar>|apartar|aparta|aparte|esconder|esconde|reservar|reserva) [<todo>] cambios "
            "(para despues|para luego|para mas tarde|temporalmente|sin commit|sin hacer commit|en stash)",
            "(apartar|aparta|aparte|esconder|esconde) [<todo>] cambios",
            "<git_crear> stash",
            "stash",
        ],
        comando="git stash",
        descripcion="Aparta tus cambios para más tarde, sin guardar una versión, y deja la carpeta limpia",
        ejemplos=[
            ("guardar los cambios para luego", "git stash"),
            ("aparta los cambios", "git stash"),
        ],
    ),
    Regla(
        id="git.recuperar_apartados",
        patrones=[
            "(recuperar|recupera|sacar|saca|aplicar|aplica|devolver|devuelve|restaurar|restaura|traer|trae) "
            "[<todo>] cambios (apartados|guardados|escondidos|reservados|de stash)",
            "(recuperar|recupera|sacar|saca|aplicar|aplica) stash",
        ],
        comando="git stash pop",
        descripcion="Vuelve a poner los últimos cambios que apartaste y los quita de la lista de apartados",
        ejemplos=[
            ("recuperar los cambios apartados", "git stash pop"),
            ("saca el stash", "git stash pop"),
        ],
    ),
    Regla(
        id="git.ver_apartados",
        patrones=[
            "<ver> cambios (apartados|escondidos|reservados|en stash|guardados para despues|guardados para luego)",
            "<ver> [lista de] stash",
        ],
        comando="git stash list",
        descripcion="Lista los cambios que tienes apartados para más tarde",
        ejemplos=[
            ("ver los cambios apartados", "git stash list"),
            ("ver el stash", "git stash list"),
        ],
    ),
    # --- Compartir (GitHub, GitLab...) ---------------------------------------
    Regla(
        id="git.subir",
        patrones=[
            "<git_subir> [<todo>] (cambios|commits)",
            "<git_subir> [<todo>] (cambios|commits) a <git_remoto>",
            "<git_subir> [<todo>|codigo|proyecto|<git_repo>] a <git_remoto>",
            "<git_crear> push [a <git_remoto>]",
            "push",
        ],
        comando="git push",
        descripcion="Sube tus versiones guardadas al repositorio remoto (GitHub, GitLab...)",
        ejemplos=[
            ("subir los cambios", "git push"),
            ("sube el proyecto a github", "git push"),
            ("hacer push", "git push"),
        ],
    ),
    Regla(
        id="git.publicar_rama",
        patrones=[
            "<git_subir> <git_rama> [nueva|actual]",
            "<git_subir> <git_rama> {rama}",
            "(publicar|publica|publique) <git_rama> [nueva|actual]",
            "(publicar|publica|publique) <git_rama> {rama}",
            "<git_subir> [cambios] por primera vez",
        ],
        comando=_publicar_rama,
        descripcion="Sube una rama nueva y la enlaza con el remoto; luego basta con decir: subir los cambios",
        ejemplos=[
            ("subir la rama nueva", "git push -u origin HEAD"),
            ("publicar la rama dev", "git push -u origin dev"),
        ],
    ),
    Regla(
        id="git.bajar",
        patrones=[
            "(<descargar>|<git_traer>) [<todo>] (cambios|commits) [nuevos|de <git_remoto>|nuevos de <git_remoto>]",
            "<git_actualizar> <git_repo> [local|desde <git_remoto>|con <git_remoto>|con cambios de <git_remoto>]",
            "<git_crear> pull [de <git_remoto>]",
            "pull",
        ],
        comando="git pull",
        descripcion="Trae las versiones nuevas del repositorio remoto y las une a las tuyas",
        ejemplos=[
            ("bajar los cambios", "git pull"),
            ("trae los cambios de github", "git pull"),
            ("actualizar el repositorio", "git pull"),
        ],
    ),
    Regla(
        id="git.comprobar_remoto",
        patrones=[
            "<git_comprobar> si hay (cambios|commits) [nuevos] [en <git_remoto>]",
            "hay (cambios|commits) [nuevos] en <git_remoto>",
            "(<descargar>|<git_traer>) [<todo>] cambios sin (aplicar|aplicarlos|fusionar|mezclar|unir)",
        ],
        comando="git fetch && git status",
        descripcion="Mira si hay versiones nuevas en el remoto, sin aplicarlas, y te lo resume",
        ejemplos=[
            ("comprobar si hay cambios en github", "git fetch && git status"),
            ("traer los cambios sin aplicarlos", "git fetch && git status"),
        ],
    ),
    Regla(
        id="git.sincronizar",
        patrones=[
            "(sincronizar|sincroniza|sincronice) [<git_repo>|cambios|proyecto] con <git_remoto>",
            "(sincronizar|sincroniza|sincronice) (<git_repo>|git|cambios de git)",
        ],
        comando="git pull && git push",
        descripcion="Trae las versiones nuevas del remoto y después sube las tuyas",
        ejemplos=[
            ("sincronizar con github", "git pull && git push"),
            ("sincroniza el repositorio", "git pull && git push"),
        ],
    ),
    Regla(
        id="git.remotos",
        patrones=[
            "<ver> (remotos|repositorios remotos|servidores remotos|remoto|origin)",
            "a donde se (suben|sube|envian|mandan) [<todo>] cambios",
            "<ver> (url|direccion) de (<git_repo>|remoto)",
        ],
        comando="git remote -v",
        descripcion="Muestra a qué repositorios remotos se suben los cambios, con su dirección",
        ejemplos=[
            ("ver los remotos", "git remote -v"),
            ("a dónde se suben los cambios", "git remote -v"),
        ],
    ),
    Regla(
        id="git.anadir_remoto",
        patrones=[
            "(conectar|conecta|conecte|vincular|vincula|enlazar|enlaza|asociar|asocia) "
            "[<git_repo>|proyecto] (con|a) <git_remoto> {url}",
            "<git_anadir> [repositorio] remoto [origin] {url}",
            "<git_anadir> [repositorio] remoto {nombre} {url}",
            "<git_anadir> origin {url}",
        ],
        comando=_anadir_remoto,
        descripcion="Conecta tu repositorio con uno remoto, por ejemplo de GitHub",
        ejemplos=[
            (
                "conectar con github https://github.com/ana/web.git",
                "git remote add origin https://github.com/ana/web.git",
            ),
            ("añadir el remoto github.com/ana/web", "git remote add origin https://github.com/ana/web"),
        ],
    ),
    # --- Ramas -------------------------------------------------------------
    Regla(
        id="git.ramas",
        patrones=[
            "<ver> <git_rama>",
            "que <git_rama> (hay|tengo|existen)",
            "[<ver>] lista de <git_rama>",
        ],
        comando="git branch",
        descripcion="Lista las ramas; la actual sale marcada con un asterisco",
        ejemplos=[
            ("ver las ramas", "git branch"),
            ("qué ramas hay", "git branch"),
        ],
    ),
    Regla(
        id="git.ramas_todas",
        patrones=[
            "<ver> <todo> <git_rama>",
            "<ver> <git_rama> (remotas|de <git_remoto>|tambien remotas|locales y remotas)",
        ],
        comando="git branch -a",
        descripcion="Lista todas las ramas, también las del repositorio remoto",
        ejemplos=[
            ("ver todas las ramas", "git branch -a"),
            ("muestra las ramas remotas", "git branch -a"),
        ],
    ),
    Regla(
        id="git.rama_actual",
        patrones=[
            "en que <git_rama> estoy",
            "[<dime>|<ver>] <git_rama> actual",
            "que <git_rama> es esta",
        ],
        comando="git branch --show-current",
        descripcion="Dice en qué rama estás",
        ejemplos=[
            ("en qué rama estoy", "git branch --show-current"),
            ("dime la rama actual", "git branch --show-current"),
        ],
    ),
    Regla(
        id="git.crear_rama",
        patrones=[
            "<git_crear> [nueva] <git_rama> [nueva] {rama}",
            "<git_crear> [nueva] <git_rama> [nueva] (llamada|que se llame|con nombre|de nombre) {rama}",
            "nueva <git_rama> {rama}",
            "<git_crear> [nueva] <git_rama> [nueva] {rama} (desde|a partir de|basada en) [<git_rama>] {base}",
        ],
        comando="git switch -c {rama} {base}",
        descripcion="Crea una rama nueva y te cambia a ella (parte de la actual o de la que digas)",
        ejemplos=[
            ("crear una rama llamada login", "git switch -c login"),
            ("nueva rama arreglos", "git switch -c arreglos"),
            ("crea la rama pruebas desde main", "git switch -c pruebas main"),
        ],
    ),
    Regla(
        id="git.cambiar_rama",
        patrones=[
            "<git_cambiar> (a|en) <git_rama> {rama}",
            "(<git_volver>|pasar|pasa|pasate|pasarme|saltar|salta) a <git_rama> {rama}",
            "<git_cambiar> de <git_rama> a {rama}",
            "(usar|usa|use) <git_rama> {rama}",
        ],
        comando="git switch {rama}",
        descripcion="Cambia a otra rama (los archivos pasan a estar como en esa rama)",
        ejemplos=[
            ("cambiar a la rama main", "git switch main"),
            ("ir a la rama login", "git switch login"),
            ("volver a la rama main", "git switch main"),
        ],
    ),
    Regla(
        id="git.borrar_rama",
        patrones=["<git_borrar> <git_rama> {rama}"],
        comando="git branch -d {rama}",
        descripcion="Borra una rama ya fusionada; si tiene versiones sin fusionar, git no te deja",
        ejemplos=[
            ("borrar la rama login", "git branch -d login"),
            ("elimina la rama pruebas", "git branch -d pruebas"),
        ],
        peligroso=True,
        aviso="Vas a borrar la rama {rama} (si no está fusionada, git no te dejará)",
    ),
    Regla(
        id="git.borrar_rama_forzado",
        patrones=[
            "<git_borrar> <git_rama> {rama} (a fuerza|forzando|aunque no este fusionada|aunque no se haya fusionado|"
            "aunque tenga cambios|aunque tenga commits)",
        ],
        comando="git branch -D {rama}",
        descripcion="Borra una rama a la fuerza, aunque tenga versiones sin fusionar",
        ejemplos=[
            ("borrar la rama pruebas a la fuerza", "git branch -D pruebas"),
            ("elimina la rama vieja aunque no esté fusionada", "git branch -D vieja"),
        ],
        peligroso=True,
        aviso="¡OJO! Vas a borrar la rama {rama} AUNQUE tenga versiones sin fusionar: se perderían",
    ),
    Regla(
        id="git.borrar_rama_remota",
        patrones=[
            "<git_borrar> <git_rama> {rama} (de|en) <git_remoto>",
            "<git_borrar> <git_rama> remota {rama}",
        ],
        comando="git push origin --delete {rama}",
        descripcion="Borra una rama del repositorio remoto",
        ejemplos=[
            ("borrar la rama login de github", "git push origin --delete login"),
            ("elimina la rama remota pruebas", "git push origin --delete pruebas"),
        ],
        peligroso=True,
        aviso="Vas a borrar la rama {rama} del repositorio remoto (también para los demás)",
    ),
    Regla(
        id="git.renombrar_rama",
        patrones=[
            "<git_renombrar> <git_rama> [actual] (a|como|por) {nueva}",
            "<git_renombrar> <git_rama> {vieja} (a|como|por) {nueva}",
        ],
        comando="git branch -m {vieja} {nueva}",
        descripcion="Cambia el nombre de una rama; si no dices cuál, el de la actual",
        ejemplos=[
            ("renombrar la rama a main", "git branch -m main"),
            ("cambia el nombre de la rama dev a desarrollo", "git branch -m dev desarrollo"),
        ],
    ),
    Regla(
        id="git.fusionar",
        patrones=[
            "<git_fusionar> <git_rama> {rama} [con actual|en actual|con <git_rama> actual|en <git_rama> actual|aqui]",
            "<git_fusionar> <git_rama> {rama} (con|en) [<git_rama>] {destino}",
            "(fusionar|fusiona|fusione|mergear|mergea) {rama}",
            "<git_crear> merge (de|con) [<git_rama>] {rama}",
            "(<descargar>|<git_traer>) [<todo>] cambios de <git_rama> {rama}",
        ],
        comando=_fusionar,
        descripcion="Une los cambios de otra rama en la actual, o en la que digas (y te pasa a ella)",
        ejemplos=[
            ("fusionar la rama login", "git merge login"),
            ("une la rama dev en main", "git switch main && git merge dev"),
            ("hacer merge de pruebas", "git merge pruebas"),
        ],
    ),
    # --- Deshacer ----------------------------------------------------------
    Regla(
        id="git.deshacer_cambios",
        patrones=[
            "<git_deshacer> [<todo>] cambios (de|en) [<archivo>|<carpeta>] {archivos...}",
            "(restaurar|restaura|restaure) (<archivo>|<carpeta>) {archivos...}",
            "(restaurar|restaura|restaure|recuperar|recupera|recupere) [<archivo>|<carpeta>] {archivos...} "
            "(de|desde|con) (git|<git_repo>|ultimo commit)",
        ],
        comando="git restore {archivos}",
        descripcion="Deja archivos como en la última versión guardada y pierde sus cambios",
        ejemplos=[
            ("deshacer los cambios de notas.txt", "git restore notas.txt"),
            ("recuperar index.html de git", "git restore index.html"),
        ],
        peligroso=True,
        aviso="Vas a perder los cambios de {archivos} que no hayas guardado en una versión",
    ),
    Regla(
        id="git.deshacer_todo",
        patrones=[
            "<git_deshacer> [<todo>] cambios [sin guardar|no guardados|de git|<aqui>]",
            "<git_volver> a ultima version guardada",
        ],
        comando="git restore .",
        descripcion="Deja todos los archivos como en la última versión guardada y pierde los cambios",
        ejemplos=[
            ("deshacer todos los cambios", "git restore ."),
            ("descarta los cambios sin guardar", "git restore ."),
        ],
        peligroso=True,
        aviso="Vas a perder TODOS los cambios que no hayas guardado en una versión",
    ),
    Regla(
        id="git.quitar_preparado",
        patrones=[
            "(sacar|saca|saque|<git_borrar>) [<archivo>|<carpeta>] {archivos...} de "
            "(commit|proximo commit|stage|staging|area de preparacion|indice|index)",
            "(sacar|saca|saque|<git_borrar>) de (commit|proximo commit|stage|area de preparacion) "
            "[<archivo>|<carpeta>] {archivos...}",
            "(deshacer|deshaz) [git] add [de] [<archivo>|<carpeta>] {archivos...}",
            "(deshacer|deshaz) [git] add",
        ],
        comando=_quitar_preparado,
        descripcion="Saca archivos de lo preparado para la próxima versión, sin perder sus cambios",
        ejemplos=[
            ("sacar notas.txt del commit", "git restore --staged notas.txt"),
            ("deshacer el git add", "git restore --staged ."),
        ],
    ),
    Regla(
        id="git.dejar_de_seguir",
        patrones=[
            "(dejar de seguir|deja de seguir|deje de seguir|dejar de rastrear|deja de rastrear|no seguir) "
            "[<archivo>|<carpeta>] {archivos...} [en git|con git]",
            "(sacar|saca|<git_borrar>) [<archivo>|<carpeta>] {archivos...} de (git|<git_repo>) sin "
            "(borrar|borrarlo|borrarla|borrarlos|borrarlas|eliminarlo|eliminarla|eliminarlos)",
        ],
        comando=_dejar_de_seguir,
        descripcion="Git deja de seguir un archivo o carpeta, pero lo conserva en tu disco",
        ejemplos=[
            ("dejar de seguir .env en git", "git rm --cached .env"),
            ("quitar secreto.txt de git sin borrarlo", "git rm --cached secreto.txt"),
        ],
    ),
    Regla(
        id="git.borrar_del_repositorio",
        patrones=[
            "<git_borrar> [<archivo>|<carpeta>] {archivos...} (de|en) (git|<git_repo>)",
            "<git_borrar> [<archivo>|<carpeta>] {archivos...} con git",
        ],
        comando=_borrar_del_repositorio,
        descripcion="Borra archivos o carpetas del disco y del repositorio a la vez",
        ejemplos=[
            ("borrar viejo.txt del repositorio", "git rm viejo.txt"),
            ("elimina prueba.py de git", "git rm prueba.py"),
        ],
        peligroso=True,
        aviso="Vas a borrar {archivos} del disco y del repositorio",
    ),
    Regla(
        id="git.ignorar",
        patrones=[
            "(ignorar|ignora|ignore) [<archivo>|<carpeta>] {archivos...} (en|con|para) git",
            "<git_anadir> [<archivo>|<carpeta>] {archivos...} a (gitignore|.gitignore)",
            "<git_crear> que git ignore [<archivo>|<carpeta>] {archivos...}",
            "que git ignore [<archivo>|<carpeta>] {archivos...}",
        ],
        comando=_ignorar,
        descripcion="Añade nombres al archivo .gitignore para que git no los tenga en cuenta",
        ejemplos=[
            ("ignorar node_modules en git", "echo node_modules >> .gitignore"),
            ("añade .env al gitignore", "echo .env >> .gitignore"),
        ],
    ),
    Regla(
        id="git.revertir",
        patrones=[
            "(revertir|revierte|revierta) [commit] {commit}",
            "(revertir|revierte|revierta) ultimo commit",
            "(revertir|revierte|revierta) ultima version [guardada]",
            "(revertir|revierte|revierta) version [guardada] {commit}",
            "<git_deshacer> commit {commit} con (otro|nuevo) commit",
        ],
        comando=_revertir,
        descripcion="Guarda una versión nueva que deshace otra, sin reescribir el historial",
        ejemplos=[
            ("revertir el último commit", "git revert HEAD"),
            ("revierte el commit a1b2c3d", "git revert a1b2c3d"),
        ],
    ),
    Regla(
        id="git.deshacer_commit",
        patrones=[
            "(deshacer|deshaz|deshaga|cancelar|cancela|anular|anula) ultimo commit "
            "[pero mantener cambios|pero conservar cambios|sin perder cambios|y mantener cambios]",
            "(deshacer|deshaz|deshaga|cancelar|cancela|anular|anula) ultima version [guardada] "
            "[pero mantener cambios|pero conservar cambios|sin perder cambios|y mantener cambios]",
        ],
        comando="git reset --soft HEAD~1",
        descripcion="Deshace la última versión guardada pero conserva sus cambios preparados",
        ejemplos=[
            ("deshacer el último commit", "git reset --soft HEAD~1"),
            ("anula el último commit sin perder los cambios", "git reset --soft HEAD~1"),
        ],
        peligroso=True,
        aviso=(
            "Vas a deshacer la última versión guardada (tus cambios se quedan). "
            "Si ya la subiste, mejor di: revertir lo último"
        ),
    ),
    Regla(
        id="git.volver_borrando",
        patrones=[
            "<git_volver> a commit {commit} (borrando|perdiendo|descartando|eliminando) "
            "[<todo>] [demas|posterior|cambios|despues]",
            "<git_volver> a commit {commit} y (borrar|perder|descartar|eliminar) "
            "[<todo>] [demas|posterior|cambios|despues]",
            "<git_volver> a ultimo commit (borrando|perdiendo|descartando|eliminando) [<todo>] [cambios]",
            "<git_volver> a ultimo commit y (borrar|perder|descartar|eliminar) [<todo>] [cambios]",
            "<git_volver> a version [guardada] {commit} (borrando|perdiendo|descartando|eliminando) "
            "[<todo>] [demas|posterior|cambios|despues]",
            "<git_volver> a ultima version [guardada] (borrando|perdiendo|descartando|eliminando) [<todo>] [cambios]",
        ],
        comando=_con_commit("git reset --hard"),
        descripcion="Deja el proyecto como en una versión guardada y BORRA todo lo posterior",
        ejemplos=[
            ("volver al commit a1b2c3d borrando todo lo demás", "git reset --hard a1b2c3d"),
            ("volver al último commit perdiendo los cambios", "git reset --hard"),
        ],
        peligroso=True,
        aviso="¡OJO! Vas a dejar el proyecto como en esa versión y PERDER para siempre lo que no esté en ella",
    ),
    Regla(
        id="git.ir_a_commit",
        patrones=[
            "<git_volver> a commit {commit}",
            "<git_cambiar> a commit {commit}",
            "<ver> como estaba [<git_repo>|proyecto] en commit {commit}",
            "<git_volver> a version [guardada] {commit}",
            "<ver> como estaba [<git_repo>|proyecto] en version [guardada] {commit}",
        ],
        comando=_con_commit("git switch --detach"),
        descripcion="Viaja a una versión antigua solo para mirar; para volver, di: cambiar a la rama main",
        ejemplos=[
            ("volver al commit a1b2c3d", "git switch --detach a1b2c3d"),
            ("ver cómo estaba el proyecto en el commit 4f5e6d7", "git switch --detach 4f5e6d7"),
        ],
    ),
    # --- Etiquetas (versiones) ------------------------------------------------
    Regla(
        id="git.etiquetas",
        patrones=["<ver> (etiquetas|tags)", "que (etiquetas|tags) hay"],
        comando="git tag",
        descripcion="Lista las etiquetas (nombres de versiones como v1.0)",
        ejemplos=[
            ("ver las etiquetas", "git tag"),
            ("qué tags hay", "git tag"),
        ],
    ),
    Regla(
        id="git.etiquetar",
        patrones=[
            "(<git_crear>|poner|pon|ponle) (etiqueta|tag) {nombre}",
            "(etiquetar|etiqueta) [version] [como] {nombre}",
        ],
        comando="git tag {nombre}",
        descripcion="Pone una etiqueta (como v1.0) a la última versión guardada, para marcarla",
        ejemplos=[
            ("crear la etiqueta v1.0", "git tag v1.0"),
            ("etiquetar como v2.1", "git tag v2.1"),
        ],
    ),
    Regla(
        id="git.subir_etiquetas",
        patrones=["<git_subir> (etiquetas|tags) [a <git_remoto>]"],
        comando="git push --tags",
        descripcion="Sube tus etiquetas al repositorio remoto (al subir los cambios no se suben solas)",
        ejemplos=[
            ("subir las etiquetas", "git push --tags"),
            ("sube los tags a github", "git push --tags"),
        ],
    ),
    # --- Configuración -------------------------------------------------------
    Regla(
        id="git.configurar_nombre",
        patrones=[
            "<git_configurar> nombre (de|en|para) git (a|como|en) {nombre*}",
            "<git_configurar> nombre (de|en|para) git {nombre*}",
            "nombre (de|en|para) git es {nombre*}",
            "<git_configurar> git con nombre {nombre*}",
        ],
        comando=_configurar_nombre,
        descripcion="Pone el nombre que firmará tus versiones guardadas en todos tus proyectos",
        ejemplos=[
            ("configurar mi nombre en git como Ana López", 'git config --global user.name "Ana López"'),
            ("mi nombre de git es Luis", 'git config --global user.name "Luis"'),
        ],
    ),
    Regla(
        id="git.configurar_email",
        patrones=[
            "<git_configurar> (email|correo|correo electronico|e-mail|mail) (de|en|para) git [a|como|en] {email}",
            "(email|correo|correo electronico|e-mail|mail) (de|en|para) git es {email}",
        ],
        comando=_configurar_email,
        descripcion="Pone el email que firmará tus versiones en todos tus proyectos (usa el de GitHub)",
        ejemplos=[
            ("configurar mi email de git ana@ejemplo.com", 'git config --global user.email "ana@ejemplo.com"'),
            ("mi correo en git es luis@ejemplo.com", 'git config --global user.email "luis@ejemplo.com"'),
        ],
    ),
    Regla(
        id="git.ver_configuracion",
        patrones=[
            "<ver> (configuracion|ajustes) de git",
            "<ver> git config",
        ],
        comando="git config --list",
        descripcion="Muestra la configuración de git, como tu nombre y tu email",
        ejemplos=[
            ("ver la configuración de git", "git config --list"),
            ("muestra los ajustes de git", "git config --list"),
        ],
    ),
]
