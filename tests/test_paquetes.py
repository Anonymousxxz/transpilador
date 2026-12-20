import os
import shutil
import subprocess
import sys

import pytest

from transpilador import motor
from transpilador.ejecutor import Ejecutor
from transpilador.motor import ErrorTraduccion
from transpilador.reglas import paquetes

from util import comando, consola_de_prueba, ctx, es_peligrosa, regla_de, traducir

DESACTIVAR = paquetes.DESACTIVAR_ENTORNO


# ---------------------------------------------------------------------------
# Frases naturales (Linux con apt, usuario normal)
# ---------------------------------------------------------------------------

CASOS = [
    # instalar
    ("instalar git", "sudo apt install git"),
    ("instala tree", "sudo apt install tree"),
    ("instale htop", "sudo apt install htop"),
    ("quiero instalar el paquete curl", "sudo apt install curl"),
    ("¿puedes instalar el programa VLC, por favor?", "sudo apt install vlc"),
    ("instala curl, vim y htop", "sudo apt install curl vim htop"),
    ("instalo git", "sudo apt install git"),
    ("instalar python", "sudo apt install python3"),
    ("instalar pip", "sudo apt install python3-pip"),
    ("instalar node", "sudo apt install nodejs"),
    ("instalar git con apt", "sudo apt install git"),
    ("instalar chrome.deb", "sudo apt install ./chrome.deb"),
    ("instalar Descargas/chrome.deb", "sudo apt install Descargas/chrome.deb"),
    # desinstalar
    ("desinstalar vlc", "sudo apt remove vlc"),
    ("desinstala gimp y vlc", "sudo apt remove gimp vlc"),
    ("quitar el programa gimp", "sudo apt remove gimp"),
    ("eliminar el paquete apache2", "sudo apt remove apache2"),
    ("borra la aplicación firefox", "sudo apt remove firefox"),
    # buscar
    ("buscar el paquete ffmpeg", "apt search ffmpeg"),
    ("busca paquetes tree", "apt search tree"),
    ("busca python en los repositorios", "apt search python"),
    ("buscar ffmpeg para instalar", "apt search ffmpeg"),
    ("busca el programa gimp para instalar", "apt search gimp"),
    # actualizar
    ("actualizar la lista de paquetes", "sudo apt update"),
    ("actualiza los repositorios", "sudo apt update"),
    ("actualizar el sistema", "sudo apt update && sudo apt upgrade"),
    ("actualiza todo", "sudo apt update && sudo apt upgrade"),
    ("actualizar todos los programas", "sudo apt update && sudo apt upgrade"),
    ("actualizar los paquetes", "sudo apt update && sudo apt upgrade"),
    ("actualizar el ordenador", "sudo apt update && sudo apt upgrade"),
    ("actualizar los programas instalados", "sudo apt update && sudo apt upgrade"),
    ("actualiza todos los programas instalados", "sudo apt update && sudo apt upgrade"),
    ("actualizo el sistema", "sudo apt update && sudo apt upgrade"),
    ("actualizar el programa firefox", "sudo apt install --only-upgrade firefox"),
    ("actualiza el paquete git", "sudo apt install --only-upgrade git"),
    # listar, info, limpiar
    ("ver los programas instalados", "apt list --installed"),
    ("qué paquetes tengo instalados", "apt list --installed"),
    ("qué programas tengo", "apt list --installed"),
    ("qué paquetes hay instalados", "apt list --installed"),
    ("lista de programas instalados", "apt list --installed"),
    ("información del paquete htop", "apt show htop"),
    ("info sobre el programa git", "apt show git"),
    ("dime la información del paquete vlc", "apt show vlc"),
    ("limpiar los paquetes que no se usan", "sudo apt autoremove"),
    ("borra los paquetes innecesarios", "sudo apt autoremove"),
    ("eliminar paquetes huérfanos", "sudo apt autoremove"),
    # versiones
    ("versión de git", "git --version"),
    ("qué versión de python tengo", "python3 --version"),
    ("¿cuál es la versión de node?", "node --version"),
    ("dime la versión de Git", "git --version"),
    ("versión de java", "java -version"),
    ("que version tengo de gcc", "gcc --version"),
    ("comprobar la versión de pip", "python3 -m pip --version"),
    ("versión de go", "go version"),
    ("versión de R", "R --version"),
    ("versión de ./mi-programa", "./mi-programa --version"),
    # pip
    ("instalar la librería requests", "python3 -m pip install requests"),
    ("instala flask con pip", "python3 -m pip install flask"),
    ("instalar con pip django", "python3 -m pip install django"),
    ("pip instala flask", "python3 -m pip install flask"),
    ("instalar numpy y pandas para python", "python3 -m pip install numpy pandas"),
    ("instalar el paquete de python django", "python3 -m pip install django"),
    ("instalar requests en el entorno virtual", "python3 -m pip install requests"),
    ("instalar la librería requests==2.31", "python3 -m pip install requests==2.31"),
    ("instalar la librería numpy>=1.20", "python3 -m pip install 'numpy>=1.20'"),
    ("desinstalar la librería requests", "python3 -m pip uninstall requests"),
    ("quitar la librería numpy", "python3 -m pip uninstall numpy"),
    ("desinstala flask con pip", "python3 -m pip uninstall flask"),
    ("ver las librerías de python instaladas", "python3 -m pip list"),
    ("qué módulos tengo", "python3 -m pip list"),
    ("ver los paquetes de pip", "python3 -m pip list"),
    ("información de la librería requests", "python3 -m pip show requests"),
    ("actualizar pip", "python3 -m pip install --upgrade pip"),
    ("actualizar la librería requests", "python3 -m pip install --upgrade requests"),
    ("actualiza numpy con pip", "python3 -m pip install --upgrade numpy"),
    ("instalar las dependencias", "python3 -m pip install -r requirements.txt"),
    ("instalar requirements.txt", "python3 -m pip install -r requirements.txt"),
    ("instala los requisitos de dev.txt", "python3 -m pip install -r dev.txt"),
    ("instalar las dependencias de package.json", "npm install"),
    ("guardar las dependencias", "python3 -m pip freeze > requirements.txt"),
    ("exporta las librerías en deps.txt", "python3 -m pip freeze > deps.txt"),
    # entornos virtuales
    ("crear un entorno virtual", "python3 -m venv .venv"),
    ("crea un entorno virtual aquí", "python3 -m venv .venv"),
    ("crear un venv", "python3 -m venv .venv"),
    ("crear un entorno virtual llamado env", "python3 -m venv env"),
    ("crear y activar un entorno virtual", "python3 -m venv .venv && source .venv/bin/activate"),
    ("activar el entorno virtual", "source .venv/bin/activate"),
    ("activa el venv", "source .venv/bin/activate"),
    ("activar el entorno virtual env", "source env/bin/activate"),
    ('activar el entorno virtual "mi env"', "source 'mi env/bin/activate'"),
    ("entrar en el entorno virtual", "source .venv/bin/activate"),
    ("desactivar el entorno virtual", DESACTIVAR),
    ("salir del entorno virtual", DESACTIVAR),
]


@pytest.mark.parametrize("frase, esperado", CASOS)
def test_frases(frase, esperado):
    assert comando(frase) == esperado


@pytest.mark.parametrize("frase, esperado", CASOS)
def test_frases_usan_reglas_de_paquetes(frase, esperado):
    assert (regla_de(frase) or "").startswith("paquetes."), frase


PRIMERA_PERSONA = [
    ("instalo git", "sudo apt install git"),
    ("desinstalo vlc", "sudo apt remove vlc"),
    ("elimino el programa gimp", "sudo apt remove gimp"),
    ("busco el paquete ffmpeg", "apt search ffmpeg"),
    ("actualizo el sistema", "sudo apt update && sudo apt upgrade"),
    ("compruebo la versión de git", "git --version"),
    ("creo un entorno virtual", "python3 -m venv .venv"),
    ("creo y activo un entorno virtual", "python3 -m venv .venv && source .venv/bin/activate"),
    ("activo el entorno virtual", "source .venv/bin/activate"),
    ("uso el venv", "source .venv/bin/activate"),
    ("desactivo el entorno virtual", DESACTIVAR),
    ("salgo del entorno virtual", DESACTIVAR),
]


@pytest.mark.parametrize("frase, esperado", PRIMERA_PERSONA)
def test_primera_persona(frase, esperado):
    """Para las preguntas: «cómo instalo git» se traduce como «instalo git»."""
    assert comando(frase) == esperado


def test_preguntar_como_no_ejecuta():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("cómo instalo git") == 0
    assert consola.procesar("cómo creo un entorno virtual") == 0
    assert ejecutor.comandos == []
    assert "instalar git" in salida.getvalue()
    assert "apt" not in salida.getvalue() and "venv" not in salida.getvalue()


# ---------------------------------------------------------------------------
# Cada gestor de paquetes
# ---------------------------------------------------------------------------

GESTORES = [
    # gestor, instalar, desinstalar, buscar, actualizar todo, listar
    ("apt", "sudo apt install git", "sudo apt remove git", "apt search git",
     "sudo apt update && sudo apt upgrade", "apt list --installed"),
    ("dnf", "sudo dnf install git", "sudo dnf remove git", "dnf search git", "sudo dnf upgrade",
     "dnf list --installed"),
    ("yum", "sudo yum install git", "sudo yum remove git", "yum search git", "sudo yum update", "yum list installed"),
    ("pacman", "sudo pacman -S git", "sudo pacman -R git", "pacman -Ss git", "sudo pacman -Syu", "pacman -Q"),
    ("zypper", "sudo zypper install git", "sudo zypper remove git", "zypper search git", "sudo zypper update",
     "zypper search --installed-only"),
    ("apk", "sudo apk add git", "sudo apk del git", "apk search git", "sudo apk update && sudo apk upgrade",
     "apk list --installed"),
    ("xbps-install", "sudo xbps-install -S git", "sudo xbps-remove git", "xbps-query -Rs git", "sudo xbps-install -Su",
     "xbps-query -l"),
    ("emerge", "sudo emerge --ask git", "sudo emerge --ask --depclean git", "emerge --search git",
     "sudo emerge --sync && sudo emerge --ask --update --deep --newuse @world", "cat /var/lib/portage/world"),
    ("brew", "brew install git", "brew uninstall git", "brew search git", "brew update && brew upgrade", "brew list"),
]


@pytest.mark.parametrize("gestor, instalar, desinstalar, buscar, actualizar, listar", GESTORES)
def test_cada_gestor(gestor, instalar, desinstalar, buscar, actualizar, listar):
    c = ctx(gestor=gestor, sistema="mac" if gestor == "brew" else "linux")
    assert comando("instalar git", c) == instalar
    assert comando("desinstalar git", c) == desinstalar
    assert comando("buscar el paquete git", c) == buscar
    assert comando("actualizar el sistema", c) == actualizar
    assert comando("ver los programas instalados", c) == listar


def test_termux_usa_pkg_sin_sudo():
    c = ctx(sistema="termux", gestor="pkg")
    assert comando("instalar git", c) == "pkg install git"
    assert comando("desinstalar git", c) == "pkg uninstall git"
    assert comando("actualizar el sistema", c) == "pkg upgrade"
    assert comando("actualizar la lista de paquetes", c) == "pkg update"
    assert comando("ver los programas instalados", c) == "pkg list-installed"
    assert comando("instalar python", c) == "pkg install python"
    assert comando("instalar pip", c) == "pkg install python-pip"
    assert comando("instalar node", c) == "pkg install nodejs"


def test_root_no_necesita_sudo():
    c = ctx(es_root=True)
    assert comando("instalar git", c) == "apt install git"
    assert comando("actualizar el sistema", c) == "apt update && apt upgrade"
    assert comando("limpiar los paquetes que no se usan", c) == "apt autoremove"


def test_brew_nunca_usa_sudo_ni_siendo_root():
    c = ctx(sistema="mac", gestor="brew", es_root=False)
    assert comando("instalar wget", c) == "brew install wget"
    assert comando("actualizar el programa wget", c) == "brew upgrade wget"
    assert comando("instalar nodejs", c) == "brew install node"
    assert comando("instalar node", c) == "brew install node"


def test_alias_segun_gestor():
    assert comando("instalar python", ctx(gestor="dnf")) == "sudo dnf install python3"
    assert comando("instalar python", ctx(gestor="pacman")) == "sudo pacman -S python"
    assert comando("instalar pip", ctx(gestor="pacman")) == "sudo pacman -S python-pip"
    assert comando("instalar pip", ctx(gestor="apk")) == "sudo apk add py3-pip"
    # Entre comillas se respeta el nombre exacto.
    assert comando('instalar "python"') == "sudo apt install python"


def test_sin_gestor_explica_el_problema():
    with pytest.raises(ErrorTraduccion, match="brew.sh"):
        traducir("instalar git", ctx(sistema="mac", gestor=None))
    with pytest.raises(ErrorTraduccion, match="gestor de paquetes"):
        traducir("instalar git", ctx(gestor=None))


def test_accion_que_el_gestor_no_tiene():
    with pytest.raises(ErrorTraduccion, match="zypper"):
        traducir("limpiar los paquetes que no se usan", ctx(gestor="zypper"))
    with pytest.raises(ErrorTraduccion, match="emerge"):
        traducir("información del paquete git", ctx(gestor="emerge"))


@pytest.mark.parametrize(
    "frase, mensaje",
    [
        ("instalar programas", "instalar el programa git"),
        ("instala el programa", "instalar el programa git"),
        ("instalar todo", "instalar el programa git"),
        ("desinstalar todo", "desinstalar el programa git"),
        ("actualizar el programa instalados", "actualizar el programa git"),
        ("instalar la librería", "instalar la librería requests"),
        ("desinstalar los módulos", "desinstalar la librería requests"),
    ],
)
def test_sin_nombre_de_paquete_pide_el_nombre(frase, mensaje):
    with pytest.raises(ErrorTraduccion, match="Dime el nombre") as error:
        traducir(frase)
    assert str(error.value).endswith(mensaje)


def test_informacion_sin_nombre_pide_la_libreria():
    with pytest.raises(ErrorTraduccion) as error:
        traducir("ver la información de la librería todo")
    assert "instalar" not in str(error.value)
    assert str(error.value).endswith("información de la librería requests")
    assert traducir("información de la librería requests") is not None


def test_entre_comillas_se_instala_tal_cual():
    assert comando('instalar "todo"') == "sudo apt install todo"


def test_paquetes_descargados_segun_el_sistema():
    assert comando("instalar paquete.rpm", ctx(gestor="dnf")) == "sudo dnf install ./paquete.rpm"
    with pytest.raises(ErrorTraduccion, match=r"\.deb"):
        traducir("instalar paquete.rpm")
    with pytest.raises(ErrorTraduccion, match=r"\.rpm"):
        traducir("instalar chrome.deb", ctx(gestor="dnf"))


def test_gestor_desconocido():
    with pytest.raises(ErrorTraduccion, match="nix"):
        traducir("instalar git", ctx(gestor="nix"))


def test_pip_no_depende_del_gestor():
    for c in (ctx(gestor=None), ctx(sistema="termux", gestor="pkg"), ctx(sistema="mac", gestor="brew")):
        assert comando("instalar la librería requests", c) == "python3 -m pip install requests"
        assert comando("crear un entorno virtual", c) == "python3 -m venv .venv"


# ---------------------------------------------------------------------------
# Confirmaciones
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "desinstalar vlc",
        "borra el programa gimp",
        "limpiar los paquetes que no se usan",
        "desinstalar la librería requests",
        "guardar las dependencias",
    ],
)
def test_lo_que_quita_o_sobrescribe_pide_confirmacion(frase):
    assert es_peligrosa(frase)


@pytest.mark.parametrize(
    "frase",
    ["instalar git", "actualizar el sistema", "instalar la librería requests", "crear un entorno virtual",
     "activar el entorno virtual", "versión de git"],
)
def test_lo_que_no_quita_nada_no_pregunta(frase):
    assert not es_peligrosa(frase)


def test_aviso_nombra_los_paquetes():
    assert traducir("desinstala gimp y vlc").aviso == "Vas a desinstalar gimp, vlc"
    assert "requests" in traducir("desinstalar la librería requests").aviso


# ---------------------------------------------------------------------------
# Lo que depende de la carpeta actual
# ---------------------------------------------------------------------------


def test_dependencias_segun_el_proyecto(tmp_path):
    c = ctx(cwd=str(tmp_path))
    with pytest.raises(ErrorTraduccion, match="requirements.txt"):
        traducir("instalar las dependencias", c)
    (tmp_path / "package.json").write_text("{}")
    assert comando("instalar las dependencias", c) == "npm install"
    (tmp_path / "requirements.txt").write_text("requests\n")
    assert comando("instalar las dependencias", c) == "python3 -m pip install -r requirements.txt"


def test_activar_busca_el_entorno_que_hay(tmp_path):
    c = ctx(cwd=str(tmp_path))
    with pytest.raises(ErrorTraduccion, match="crear un entorno virtual"):
        traducir("activar el entorno virtual", c)
    (tmp_path / "proyecto_env" / "bin").mkdir(parents=True)
    (tmp_path / "proyecto_env" / "bin" / "activate").write_text("")
    assert comando("activar el entorno virtual", c) == "source proyecto_env/bin/activate"
    (tmp_path / "venv" / "bin").mkdir(parents=True)
    (tmp_path / "venv" / "bin" / "activate").write_text("")
    assert comando("activar el entorno virtual", c) == "source venv/bin/activate"
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "activate").write_text("")
    assert comando("activar el entorno virtual", c) == "source .venv/bin/activate"
    # Si dices el nombre, se usa ese.
    assert comando("activar el entorno virtual venv", c) == "source venv/bin/activate"


def _bash(script, env):
    return subprocess.run(["bash", "-c", script], env=env, capture_output=True, encoding="utf-8")


@pytest.mark.skipif(shutil.which("bash") is None, reason="hace falta bash")
def test_desactivar_quita_el_entorno_del_path():
    env = dict(os.environ, VIRTUAL_ENV="/tmp/mi proyecto/.venv", VIRTUAL_ENV_PROMPT="(.venv) ",
               PATH="/tmp/mi proyecto/.venv/bin:/usr/bin:/bin")
    salida = _bash(DESACTIVAR + '; echo "$PATH|${VIRTUAL_ENV-nada}|${VIRTUAL_ENV_PROMPT-nada}"', env)
    assert salida.stdout.strip() == "/usr/bin:/bin|nada|nada"


@pytest.mark.skipif(shutil.which("bash") is None, reason="hace falta bash")
def test_desactivar_sin_entorno_avisa_y_no_toca_el_path():
    env = dict(os.environ, PATH="/bin:/usr/bin")
    env.pop("VIRTUAL_ENV", None)
    salida = _bash(DESACTIVAR + '; echo "$PATH"', env)
    assert salida.returncode == 0
    assert salida.stdout.splitlines() == ["No estás en ningún entorno virtual", "/bin:/usr/bin"]


@pytest.mark.skipif(shutil.which("bash") is None, reason="hace falta bash")
def test_activar_y_desactivar_de_verdad_con_el_ejecutor(tmp_path, monkeypatch):
    """El entorno activado sigue activo en el comando siguiente y se puede desactivar."""
    creado = subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(tmp_path / ".venv")])
    if creado.returncode != 0:
        pytest.skip("no se puede crear un entorno virtual aquí")
    monkeypatch.setattr(os, "environ", dict(os.environ))
    os.environ.pop("VIRTUAL_ENV", None)
    path_original = os.environ.get("PATH", "")
    c = ctx(cwd=str(tmp_path))
    ejecutor = Ejecutor(c, escribir=lambda texto: None)
    try:
        assert ejecutor.ejecutar(comando("activar el entorno virtual", c)) == 0
        assert os.environ["VIRTUAL_ENV"].endswith(".venv")
        assert os.environ["PATH"].split(os.pathsep)[0].endswith(os.path.join(".venv", "bin"))
        assert ejecutor.ejecutar(comando("desactivar el entorno virtual", c)) == 0
        assert "VIRTUAL_ENV" not in os.environ
        assert os.environ["PATH"] == path_original
    finally:
        ejecutor.cerrar()


# ---------------------------------------------------------------------------
# Frases de otras categorías: no son de paquetes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "ver archivos",
        "crear carpeta fotos",
        "borrar notas.txt",
        "limpiar pantalla",
        "buscar hola en notas.txt",
        "buscar archivos .py",
        "descargar https://ejemplo.com/a.zip",
        "entrar en venv",
        "ver procesos",
        "cuál es mi ip",
        "actualizar el repositorio",
        "guardar hola en notas.txt",
        "guardar los cambios",
        "iniciar el servicio nginx",
    ],
)
def test_no_roba_frases_de_otras_categorias(frase):
    assert not (regla_de(frase) or "").startswith("paquetes."), frase


# ---------------------------------------------------------------------------
# Calidad de las reglas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("regla", paquetes.REGLAS, ids=lambda r: r.id)
def test_reglas_bien_formadas(regla):
    assert regla.id.startswith("paquetes.")
    assert len(regla.descripcion) <= 90, regla.descripcion
    assert len(regla.ejemplos) >= 2
    if regla.peligroso:
        assert regla.aviso


def test_macros_propias_con_prefijo():
    for nombre in ("paquetes_programa", "paquetes_libreria", "paquetes_entorno", "paquetes_instalar"):
        assert nombre in motor.MACROS
