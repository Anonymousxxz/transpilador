import os
import shutil
import subprocess

import pytest

from transpilador import motor
from transpilador.reglas import git

from util import comando, consola_de_prueba, ctx, es_peligrosa, regla_de, traducir

LOG = "git log --oneline --graph -n "

CASOS = [
    # empezar
    ("crear un repositorio git", "git init"),
    ("inicializar git aquí", "git init"),
    ("inicia un repositorio", "git init"),
    ("empezar a usar git", "git init"),
    ("crea un repositorio nuevo llamado web", "git init web"),
    ("crear un repo en la carpeta proyecto", "git init proyecto"),
    # clonar
    ("clonar https://github.com/ana/web.git", "git clone https://github.com/ana/web.git"),
    ("clona github.com/ana/web en la carpeta pruebas", "git clone https://github.com/ana/web pruebas"),
    ("clonar el repositorio git@github.com:ana/web.git", "git clone git@github.com:ana/web.git"),
    ("clonar ssh://git@ejemplo.com/web.git", "git clone ssh://git@ejemplo.com/web.git"),
    ("clonar ../proyecto en copia", "git clone ../proyecto copia"),
    ("clonar /srv/git/web.git", "git clone /srv/git/web.git"),
    ("descargar el repositorio https://gitlab.com/ana/juego", "git clone https://gitlab.com/ana/juego"),
    ("descarga https://github.com/ana/web con git", "git clone https://github.com/ana/web"),
    # ver qué ha pasado
    ("ver el estado del repositorio", "git status"),
    ("estado de git", "git status"),
    ("git estado", "git status"),
    ("muéstrame el estado de git", "git status"),
    ("qué archivos he cambiado", "git status"),
    ("qué ha cambiado", "git status"),
    ("como va el repositorio", "git status"),
    ("ver los cambios", "git diff"),
    ("ver los cambios sin guardar", "git diff"),
    ("ver los cambios de notas.txt", "git diff notas.txt"),
    ("qué he cambiado en index.html", "git diff index.html"),
    ("ver los cambios de la carpeta src", "git diff src"),
    ("ver las diferencias", "git diff"),
    ("ver las diferencias de notas.txt", "git diff notas.txt"),
    ("ver los cambios preparados", "git diff --staged"),
    ("muestra los cambios del próximo commit", "git diff --staged"),
    ("ver el historial de git", LOG + "20"),
    ("historial de commits", LOG + "20"),
    ("ver los commits", LOG + "20"),
    ("ver los últimos 5 commits", LOG + "5"),
    ("ver los últimos tres commits", LOG + "3"),
    ("ver los 10 últimos commits", LOG + "10"),
    ("ver el historial de la rama dev", LOG + "20 dev"),
    ("ver el historial del archivo app.py", "git log --oneline -- app.py"),
    ("historial de cambios de notas.txt", "git log --oneline -- notas.txt"),
    ("ver los commits que tocan app.py", "git log --oneline -- app.py"),
    ("ver el último commit", "git show"),
    ("ver el commit a1b2c3d", "git show a1b2c3d"),
    ("qué cambió en el commit a1b2c3d", "git show a1b2c3d"),
    ("qué hay en el último commit", "git show"),
    ("ver el commit anterior", "git show HEAD~1"),
    ("quién cambió cada línea de app.py", "git blame app.py"),
    ("quién ha escrito notas.txt", "git blame notas.txt"),
    ("ver quién hizo cada cambio en app.py", "git blame app.py"),
    ("dime quién escribió app.py", "git blame app.py"),
    # preparar y guardar versiones
    ("añadir notas.txt a git", "git add notas.txt"),
    ("agrega index.html y estilos.css al repositorio", "git add index.html estilos.css"),
    ("añade al commit app.py", "git add app.py"),
    ("añadir la carpeta src a git", "git add src"),
    ("preparar notas.txt para el commit", "git add notas.txt"),
    ("añadir todo a git", "git add -A"),
    ("agrega todos los cambios", "git add -A"),
    ("añade los cambios", "git add -A"),
    ("prepara todo para el commit", "git add -A"),
    ('hacer commit con el mensaje "arreglo del menú"', 'git commit -m "arreglo del menú"'),
    ("hacer un commit con mensaje arreglo del menú", 'git commit -m "arreglo del menú"'),
    ('haz un commit "primera versión"', 'git commit -m "primera versión"'),
    ("haz un commit", "git commit"),
    ("confirmar los cambios", "git commit"),
    ("commitea con el mensaje listo", 'git commit -m "listo"'),
    ("commit con mensaje listo", 'git commit -m "listo"'),
    ("commit", "git commit"),
    ("guardar cambios con el mensaje primera versión", 'git add -A && git commit -m "primera versión"'),
    ('guarda los cambios "login terminado"', 'git add -A && git commit -m "login terminado"'),
    ("guardar los cambios", "git add -A && git commit"),
    ("guarda todo en git", "git add -A && git commit"),
    ("guardar una nueva versión", "git add -A && git commit"),
    ("hacer un commit de todo", "git add -A && git commit"),
    ("haz un commit con todos los cambios", "git add -A && git commit"),
    ("hacer un commit de todo con el mensaje listo", 'git add -A && git commit -m "listo"'),
    ("salva los cambios en el repositorio con el mensaje listo", 'git add -A && git commit -m "listo"'),
    # apartar cambios (stash)
    ("guardar los cambios para luego", "git stash"),
    ("aparta los cambios", "git stash"),
    ("esconder los cambios", "git stash"),
    ("hacer stash", "git stash"),
    ("recuperar los cambios apartados", "git stash pop"),
    ("saca el stash", "git stash pop"),
    ("ver los cambios apartados", "git stash list"),
    ("ver el stash", "git stash list"),
    # compartir
    ("subir los cambios", "git push"),
    ("sube el proyecto a github", "git push"),
    ("envía los commits a gitlab", "git push"),
    ("sube todo a github", "git push"),
    ("subo los cambios", "git push"),
    ("hacer push", "git push"),
    ("subir la rama nueva", "git push -u origin HEAD"),
    ("publicar la rama dev", "git push -u origin dev"),
    ("subir los cambios por primera vez", "git push -u origin HEAD"),
    ("bajar los cambios", "git pull"),
    ("trae los cambios de github", "git pull"),
    ("descargar los cambios nuevos", "git pull"),
    ("actualizar el repositorio", "git pull"),
    ("hacer pull", "git pull"),
    ("comprobar si hay cambios en github", "git fetch && git status"),
    ("hay cambios nuevos en github", "git fetch && git status"),
    ("traer los cambios sin aplicarlos", "git fetch && git status"),
    ("sincronizar con github", "git pull && git push"),
    ("sincroniza el repositorio", "git pull && git push"),
    ("sincronizar el repositorio con github", "git pull && git push"),
    ("ver los remotos", "git remote -v"),
    ("a dónde se suben los cambios", "git remote -v"),
    ("ver la url del repositorio", "git remote -v"),
    ("conectar con github https://github.com/ana/web.git", "git remote add origin https://github.com/ana/web.git"),
    ("añadir el remoto github.com/ana/web", "git remote add origin https://github.com/ana/web"),
    (
        "añade el remoto upstream https://github.com/otro/web.git",
        "git remote add upstream https://github.com/otro/web.git",
    ),
    ("vincula el repositorio a github git@github.com:ana/web.git", "git remote add origin git@github.com:ana/web.git"),
    # ramas
    ("ver las ramas", "git branch"),
    ("qué ramas hay", "git branch"),
    ("lista de ramas", "git branch"),
    ("ver todas las ramas", "git branch -a"),
    ("muestra las ramas remotas", "git branch -a"),
    ("en qué rama estoy", "git branch --show-current"),
    ("dime la rama actual", "git branch --show-current"),
    ("crear una rama llamada login", "git switch -c login"),
    ("crear una rama nueva login", "git switch -c login"),
    ("nueva rama arreglos", "git switch -c arreglos"),
    ("crea la rama pruebas desde main", "git switch -c pruebas main"),
    ("cambiar a la rama main", "git switch main"),
    ("ir a la rama login", "git switch login"),
    ("volver a la rama main", "git switch main"),
    ("pásate a la rama dev", "git switch dev"),
    ("usa la rama dev", "git switch dev"),
    ("renombrar la rama a main", "git branch -m main"),
    ("cambia el nombre de la rama dev a desarrollo", "git branch -m dev desarrollo"),
    ("fusionar la rama login", "git merge login"),
    ("fusiona la rama dev con la actual", "git merge dev"),
    ("une la rama dev en main", "git switch main && git merge dev"),
    ("hacer merge de pruebas", "git merge pruebas"),
    ("mergea dev", "git merge dev"),
    ("trae los cambios de la rama dev", "git merge dev"),
    ("borrar la rama login", "git branch -d login"),
    ("elimina la rama pruebas", "git branch -d pruebas"),
    ("borrar la rama pruebas a la fuerza", "git branch -D pruebas"),
    ("elimina la rama vieja aunque no esté fusionada", "git branch -D vieja"),
    ("borrar la rama login de github", "git push origin --delete login"),
    ("elimina la rama remota pruebas", "git push origin --delete pruebas"),
    # deshacer
    ("deshacer los cambios de notas.txt", "git restore notas.txt"),
    ("descarta los cambios de a.txt y b.txt", "git restore a.txt b.txt"),
    ("deshacer los cambios de la carpeta src", "git restore src"),
    ("recuperar index.html de git", "git restore index.html"),
    ("restaura el archivo notas.txt", "git restore notas.txt"),
    ("deshacer todos los cambios", "git restore ."),
    ("descarta los cambios sin guardar", "git restore ."),
    ("sacar notas.txt del commit", "git restore --staged notas.txt"),
    ("sacar del commit notas.txt", "git restore --staged notas.txt"),
    ("deshacer el git add", "git restore --staged ."),
    ("deshaz el add de notas.txt", "git restore --staged notas.txt"),
    ("dejar de seguir .env en git", "git rm --cached .env"),
    ("deja de seguir los archivos a.txt y b.txt", "git rm --cached a.txt b.txt"),
    ("dejar de seguir la carpeta build en git", "git rm --cached build"),
    ("quitar secreto.txt de git sin borrarlo", "git rm --cached secreto.txt"),
    ("borrar viejo.txt del repositorio", "git rm viejo.txt"),
    ("elimina prueba.py de git", "git rm prueba.py"),
    ("ignorar node_modules en git", "echo node_modules >> .gitignore"),
    ("añade *.log al gitignore", "echo '*.log' >> .gitignore"),
    ("haz que git ignore la carpeta build", "echo build >> .gitignore"),
    ("añade la carpeta build al gitignore", "echo build >> .gitignore"),
    ("añade los archivos .env y notas.txt al gitignore", "printf '%s\\n' .env notas.txt >> .gitignore"),
    ("que git ignore los archivos .env y *.log", "printf '%s\\n' .env '*.log' >> .gitignore"),
    ("revertir el último commit", "git revert HEAD"),
    ("revierte el commit a1b2c3d", "git revert a1b2c3d"),
    ("revertir el commit anterior", "git revert HEAD~1"),
    ("deshacer el último commit", "git reset --soft HEAD~1"),
    ("anula el último commit sin perder los cambios", "git reset --soft HEAD~1"),
    ("volver al commit a1b2c3d borrando todo lo demás", "git reset --hard a1b2c3d"),
    ("volver al commit a1b2c3d y borrar todo lo demás", "git reset --hard a1b2c3d"),
    ("volver al último commit perdiendo los cambios", "git reset --hard"),
    ("volver al commit anterior borrando todo", "git reset --hard HEAD~1"),
    ("volver al commit a1b2c3d", "git switch --detach a1b2c3d"),
    ("volver al commit anterior", "git switch --detach HEAD~1"),
    ("ver cómo estaba el proyecto en el commit 4f5e6d7", "git switch --detach 4f5e6d7"),
    # lo mismo con «versión guardada», que es como lo llaman las descripciones
    ("ver las versiones guardadas", "git log --oneline --graph -n 20"),
    ("ver las últimas 5 versiones", "git log --oneline --graph -n 5"),
    ("ver la última versión guardada", "git show"),
    ("qué cambió en la versión a1b2c3d", "git show a1b2c3d"),
    ("deshacer la última versión guardada", "git reset --soft HEAD~1"),
    ("revertir la última versión", "git revert HEAD"),
    ("volver a la versión a1b2c3d", "git switch --detach a1b2c3d"),
    ("volver a la versión anterior", "git switch --detach HEAD~1"),
    ("volver a la versión a1b2c3d borrando todo lo demás", "git reset --hard a1b2c3d"),
    ("volver a la última versión guardada", "git restore ."),
    # etiquetas y configuración
    ("ver las etiquetas", "git tag"),
    ("qué tags hay", "git tag"),
    ("crear la etiqueta v1.0", "git tag v1.0"),
    ("etiquetar como v2.1", "git tag v2.1"),
    ("ponle el tag v3", "git tag v3"),
    ("subir las etiquetas", "git push --tags"),
    ("sube los tags a github", "git push --tags"),
    ("configurar mi nombre en git como Ana López", 'git config --global user.name "Ana López"'),
    ("mi nombre de git es Luis", 'git config --global user.name "Luis"'),
    ("pon mi nombre de git a Ana", 'git config --global user.name "Ana"'),
    ("configurar mi email de git ana@ejemplo.com", 'git config --global user.email "ana@ejemplo.com"'),
    ("mi correo en git es luis@ejemplo.com", 'git config --global user.email "luis@ejemplo.com"'),
    ("ver la configuración de git", "git config --list"),
    ("muestra los ajustes de git", "git config --list"),
]


@pytest.mark.parametrize("frase, esperado", CASOS)
def test_frases(frase, esperado):
    assert comando(frase) == esperado


@pytest.mark.parametrize("frase, esperado", CASOS)
def test_frases_usan_reglas_de_git(frase, esperado):
    assert (regla_de(frase) or "").startswith("git."), frase


PRIMERA_PERSONA = [
    ("creo una rama llamada login", "git switch -c login"),
    ("borro la rama login", "git branch -d login"),
    ("añado notas.txt a git", "git add notas.txt"),
    ("renombro la rama a main", "git branch -m main"),
    ("actualizo el repositorio", "git pull"),
    ("compruebo si hay cambios en github", "git fetch && git status"),
    ("cambio a la rama dev", "git switch dev"),
    ("vuelvo al commit anterior", "git switch --detach HEAD~1"),
    ("fusiono la rama dev", "git merge dev"),
    ("subo los cambios", "git push"),
    ("guardo los cambios", "git add -A && git commit"),
    ("configuro mi nombre de git como Ana", 'git config --global user.name "Ana"'),
]


@pytest.mark.parametrize("frase, esperado", PRIMERA_PERSONA)
def test_primera_persona(frase, esperado):
    """Para las preguntas: «cómo creo una rama» se traduce como «creo una rama»."""
    assert comando(frase) == esperado


def test_preguntar_como_no_ejecuta():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("cómo creo una rama llamada login") == 0
    assert consola.procesar("cómo vuelvo al commit anterior") == 0
    assert ejecutor.comandos == []
    assert "rama" in salida.getvalue() and "commit" in salida.getvalue()
    assert "git switch" not in salida.getvalue()


# ---------------------------------------------------------------------------
# Confirmaciones: lo que puede hacerte perder trabajo
# ---------------------------------------------------------------------------

PELIGROSAS = [
    "borrar la rama login",
    "borrar la rama pruebas a la fuerza",
    "borrar la rama login de github",
    "deshacer los cambios de notas.txt",
    "deshacer todos los cambios",
    "borrar viejo.txt del repositorio",
    "deshacer el último commit",
    "volver al commit a1b2c3d borrando todo lo demás",
    "volver al último commit perdiendo los cambios",
    "volver al commit anterior borrando todo",
    "volver a la versión a1b2c3d borrando todo lo demás",
    "volver a la última versión guardada",
    "deshacer la última versión guardada",
]

SEGURAS = [
    "ver el estado del repositorio",
    "haz un commit",
    "guardar los cambios",
    "guardar los cambios para luego",
    "subir los cambios",
    "bajar los cambios",
    "crear una rama llamada login",
    "cambiar a la rama main",
    "fusionar la rama login",
    "sacar notas.txt del commit",
    "dejar de seguir .env en git",
    "ignorar node_modules en git",
    "revertir el último commit",
    "volver al commit a1b2c3d",
]


@pytest.mark.parametrize("frase", PELIGROSAS)
def test_pide_confirmacion(frase):
    assert es_peligrosa(frase)


@pytest.mark.parametrize("frase", SEGURAS)
def test_no_pide_confirmacion(frase):
    assert not es_peligrosa(frase)


def test_avisos_claros():
    assert "login" in traducir("borrar la rama login").aviso
    assert traducir("borrar la rama pruebas a la fuerza").aviso.startswith("¡OJO!")
    assert traducir("volver al último commit perdiendo los cambios").aviso.startswith("¡OJO!")
    assert "notas.txt" in traducir("deshacer los cambios de notas.txt").aviso
    assert "revertir" in traducir("deshacer el último commit").aviso


# ---------------------------------------------------------------------------
# Comillas, direcciones y carpetas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("hacer commit con el mensaje Ana's web", 'git commit -m "Ana\'s web"'),
        ("guardar los cambios con el mensaje cuesta $5", "git add -A && git commit -m 'cuesta $5'"),
        ("hacer commit con el mensaje usar `ls` siempre", "git commit -m 'usar `ls` siempre'"),
        ('haz un commit con el mensaje dijo "hola"', "git commit -m 'dijo \"hola\"'"),
        ("configurar mi nombre en git como Ana $HOME", "git config --global user.name 'Ana $HOME'"),
    ],
)
def test_mensajes_con_simbolos_se_citan_bien(frase, esperado):
    assert comando(frase) == esperado


@pytest.mark.skipif(shutil.which("bash") is None, reason="hace falta bash")
def test_el_mensaje_llega_intacto_a_bash():
    orden = comando("guardar los cambios con el mensaje cuesta $5 y `nada`")
    mensaje = orden.split(" -m ", 1)[1]
    salida = subprocess.run(["bash", "-c", "printf '%s' " + mensaje], capture_output=True, text=True)
    assert salida.stdout == "cuesta $5 y `nada`"


def test_palabras_que_nombran_commits():
    assert comando('ver el commit "anterior"') == "git show anterior"  # entre comillas: tal cual
    assert comando("ver el commit penúltimo") == "git show HEAD~1"


def test_direcciones_de_repositorios():
    assert comando("clonar github.com/ana/web") == "git clone https://github.com/ana/web"
    assert comando("clonar gitlab.com/ana/web.git") == "git clone https://gitlab.com/ana/web.git"
    assert comando("clonar git@github.com:ana/web.git") == "git clone git@github.com:ana/web.git"
    assert comando("clonar ../proyecto") == "git clone ../proyecto"
    assert comando("clonar notas.txt") == "git clone notas.txt"


def test_carpetas_reales_usan_r(tmp_path):
    (tmp_path / "build").mkdir()
    (tmp_path / "viejo.txt").write_text("x")
    c = ctx(cwd=str(tmp_path))
    assert comando("dejar de seguir la carpeta build en git", c) == "git rm -r --cached build"
    assert comando("borrar la carpeta build del repositorio", c) == "git rm -r build"
    assert comando("borrar viejo.txt del repositorio", c) == "git rm viejo.txt"
    assert comando("dejar de seguir viejo.txt en git", c) == "git rm --cached viejo.txt"


@pytest.mark.skipif(shutil.which("bash") is None, reason="hace falta bash")
def test_ignorar_no_expande_comodines(tmp_path):
    (tmp_path / "a.log").write_text("")
    (tmp_path / "b.log").write_text("")
    for frase in ("añade *.log al gitignore", "que git ignore los archivos .env y *.log"):
        subprocess.run(["bash", "-c", comando(frase)], cwd=str(tmp_path), check=True)
    assert (tmp_path / ".gitignore").read_text() == "*.log\n.env\n*.log\n"


# ---------------------------------------------------------------------------
# Prueba de verdad con git, en una carpeta temporal
# ---------------------------------------------------------------------------


def _entorno_git(casa):
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    entorno.update(
        HOME=str(casa),
        XDG_CONFIG_HOME=str(casa / ".config"),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="Prueba",
        GIT_AUTHOR_EMAIL="prueba@ejemplo.com",
        GIT_COMMITTER_NAME="Prueba",
        GIT_COMMITTER_EMAIL="prueba@ejemplo.com",
        GIT_PAGER="cat",
        PAGER="cat",
        GIT_EDITOR="true",
        LC_ALL="C",
    )
    return entorno


@pytest.mark.skipif(shutil.which("git") is None or shutil.which("bash") is None, reason="hace falta git y bash")
def test_flujo_completo_con_git(tmp_path):
    casa = tmp_path / "casa"
    casa.mkdir()
    (casa / ".gitconfig").write_text("[init]\n\tdefaultBranch = main\n")
    repo = tmp_path / "repo"
    repo.mkdir()
    entorno = _entorno_git(casa)
    c = ctx(cwd=str(repo))

    def correr(frase):
        resultado = subprocess.run(
            ["bash", "-c", comando(frase, c)], cwd=str(repo), env=entorno, capture_output=True, text=True
        )
        assert resultado.returncode == 0, (frase, resultado.stdout, resultado.stderr)
        return resultado.stdout

    correr("crear un repositorio git")
    assert (repo / ".git").is_dir()
    (repo / "notas.txt").write_text("hola\n")
    correr("guardar los cambios con el mensaje primera versión")
    assert "primera versión" in correr("ver el historial de git")

    correr("crear una rama llamada login")
    assert correr("en qué rama estoy").strip() == "login"

    (repo / "notas.txt").write_text("estropeado\n")
    assert "notas.txt" in correr("ver los cambios")
    correr("deshacer los cambios de notas.txt")
    assert (repo / "notas.txt").read_text() == "hola\n"

    (repo / "notas.txt").write_text("a medias\n")
    correr("guardar los cambios para luego")
    assert (repo / "notas.txt").read_text() == "hola\n"
    correr("recuperar los cambios apartados")
    assert (repo / "notas.txt").read_text() == "a medias\n"

    correr("ignorar *.log en git")
    (repo / "error.log").write_text("x")
    estado = correr("ver el estado del repositorio")
    assert "error.log" not in estado and ".gitignore" in estado

    correr('guarda los cambios "segunda versión"')
    correr("cambiar a la rama main")
    assert (repo / "notas.txt").read_text() == "hola\n"
    correr("fusionar la rama login")
    assert (repo / "notas.txt").read_text() == "a medias\n"

    correr("deshacer el último commit")
    assert "segunda versión" not in correr("ver el historial de git")
    assert (repo / "notas.txt").read_text() == "a medias\n"  # --soft: los cambios se quedan


# ---------------------------------------------------------------------------
# Frases de otras categorías: no son de git
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "ver archivos",
        "crear carpeta fotos",
        "borrar notas.txt",
        "borrar la carpeta fotos",
        "renombrar notas.txt a viejo.txt",
        "cambiar a la carpeta fotos",
        "entrar en fotos",
        "guardar hola en notas.txt",
        "buscar hola en notas.txt",
        "instalar git",
        "versión de git",
        "descargar https://ejemplo.com/a.zip",
        "ver el estado del servicio nginx",
        "ver el historial",
        "comprimir la carpeta fotos",
        "actualizar el sistema",
        "ver las diferencias entre a.txt y b.txt",
        "sincronizar las carpetas a y b",
    ],
)
def test_no_roba_frases_de_otras_categorias(frase):
    assert not (regla_de(frase) or "").startswith("git."), frase


# ---------------------------------------------------------------------------
# Calidad de las reglas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("regla", git.REGLAS, ids=lambda r: r.id)
def test_reglas_bien_formadas(regla):
    assert regla.id.startswith("git.")
    assert len(regla.descripcion) <= 90, regla.descripcion
    assert len(regla.ejemplos) >= 2
    if regla.peligroso:
        assert regla.aviso


def test_macros_propias_con_prefijo():
    for nombre in ("git_rama", "git_repo", "git_remoto", "git_subir", "git_deshacer"):
        assert nombre in motor.MACROS
