import shutil
import subprocess
import sys

import pytest

from transpilador import motor
from transpilador.ejecutor import Ejecutor
from transpilador.motor import ErrorTraduccion
from transpilador.reglas import ejecutar

from util import comando, consola_de_prueba, ctx, es_peligrosa, regla_de, traducir

GOOGLE = "xdg-open 'https://www.google.com/search?q="

CASOS = [
    # ejecutar según la extensión
    ("ejecutar hola.py", "python3 hola.py"),
    ("ejecuta el script instalar.sh", "bash instalar.sh"),
    ("ejecute el programa juego.c", "gcc juego.c -o juego && ./juego"),
    ("ejecuto hola.py", "python3 hola.py"),
    ("corre servidor.js", "node servidor.js"),
    ("lanza app.ts", "npx tsx app.ts"),
    ("arranca el script prueba.rb", "ruby prueba.rb"),
    ("ejecutar script.pl", "perl script.pl"),
    ("ejecutar index.php", "php index.php"),
    ("ejecutar main.go", "go run main.go"),
    ("ejecutar analisis.R", "Rscript analisis.R"),
    ("ejecutar Main.java", "java Main.java"),
    ("ejecutar app.jar", "java -jar app.jar"),
    ("ejecutar main.cpp", "g++ main.cpp -o main && ./main"),
    ("ejecutar main.rs", "rustc main.rs -o main && ./main"),
    ("compila y ejecuta hola.c", "gcc hola.c -o hola && ./hola"),
    ("ejecutar src/juego.c", "gcc src/juego.c -o src/juego && src/juego"),
    ("ejecutar ./configurar", "./configurar"),
    ("ejecutar bin/arranque", "bin/arranque"),
    ('ejecutar "mi script.py"', "python3 'mi script.py'"),
    ("ejecutar -raro.py", "python3 ./-raro.py"),
    # con argumentos, en segundo plano, como administrador
    ("ejecutar saludo.py con los argumentos Ana 25", "python3 saludo.py Ana 25"),
    ("ejecuta copia.sh pasándole fotos copia", "bash copia.sh fotos copia"),
    ('ejecutar saludo.py con los argumentos "Ana María" *.txt', "python3 saludo.py 'Ana María' *.txt"),
    ("ejecutar juego.c con los argumentos facil", "gcc juego.c -o juego && ./juego facil"),
    ("ejecutar servidor.py en segundo plano", "nohup python3 servidor.py &"),
    ("lanza en segundo plano bot.js", "nohup node bot.js &"),
    ("ejecutar servidor.py sin bloquear la terminal", "nohup python3 servidor.py &"),
    ("ejecutar juego.c en segundo plano", "gcc juego.c -o juego && nohup ./juego &"),
    ("ejecutar instalar.sh como administrador", "sudo bash instalar.sh"),
    ("ejecuta configurar.py con sudo", "sudo python3 configurar.py"),
    ("ejecutar como root instalar.sh", "sudo bash instalar.sh"),
    # compilar
    ("compilar hola.c", "gcc hola.c -o hola"),
    ("compila juego.cpp", "g++ juego.cpp -o juego"),
    ("compilar main.rs", "rustc main.rs -o main"),
    ("compilar Main.java", "javac Main.java"),
    ("compilar main.go", "go build main.go"),
    ("compilar app.ts", "npx tsc app.ts"),
    ('compilar "mi juego.c"', "gcc 'mi juego.c' -o 'mi juego'"),
    # consolas
    ("abrir python", "python3"),
    ("usa python", "python3"),
    ("abrir la consola de python", "python3"),
    ("abre la consola de node", "node"),
    ("abrir el intérprete de ruby", "irb"),
    ("abrir la terminal de sqlite", "sqlite3"),
    ("inicia node en modo interactivo", "node"),
    # abrir archivos y webs
    ("abrir foto.png", "xdg-open foto.png"),
    ("abre el archivo informe.pdf", "xdg-open informe.pdf"),
    ("abrir notas.txt", "xdg-open notas.txt"),
    ("abrir script.py", "xdg-open script.py"),
    ('abrir "mi foto.png"', "xdg-open 'mi foto.png'"),
    ("abrir google.com", "xdg-open https://google.com"),
    ("abrir google.es", "xdg-open https://google.es"),
    ("abrir www.ejemplo.com", "xdg-open https://www.ejemplo.com"),
    ("abre la web wikipedia.org", "xdg-open https://wikipedia.org"),
    ("abrir la web de google.com", "xdg-open https://google.com"),
    ("ir a la web google.com", "xdg-open https://google.com"),
    ("navegar a la página wikipedia.org", "xdg-open https://wikipedia.org"),
    ("abrir https://ejemplo.com/buscar?q=hola&x=1", "xdg-open 'https://ejemplo.com/buscar?q=hola&x=1'"),
    ("abrir localhost:8000", "xdg-open http://localhost:8000"),
    ("abrir 192.168.1.1", "xdg-open http://192.168.1.1"),
    ("abrir index.html en el navegador", "xdg-open index.html"),
    ("abrir google.es en el navegador", "xdg-open https://google.es"),
    ("abrir el navegador", "xdg-open https://www.google.com"),
    ("abre el navegador web", "xdg-open https://www.google.com"),
    ("abrir internet", "xdg-open https://www.google.com"),
    # abrir con un programa
    ("abrir foto.png con gimp", "gimp foto.png"),
    ("abrir foto.png con la aplicación gimp", "gimp foto.png"),
    ("abre informe.md con el programa typora", "typora informe.md"),
    ("abrir notas.txt con vscode", "code notas.txt"),
    ("ejecutar hola.py con python", "python3 hola.py"),
    ("abre index.html con el navegador", "xdg-open index.html"),
    # explorador de archivos
    ("abrir el explorador de archivos aquí", "xdg-open ."),
    ("abrir el explorador", "xdg-open ."),
    ("abre esta carpeta en el explorador", "xdg-open ."),
    ("abre la carpeta Descargas en el explorador", "xdg-open Descargas"),
    ("abre el explorador en la carpeta Documentos", "xdg-open Documentos"),
    # buscar en internet
    ("buscar cómo instalar python en google", GOOGLE + "cómo+instalar+python'"),
    ("busca en internet recetas de tortilla", GOOGLE + "recetas+de+tortilla'"),
    ("buscar qué es C++ en internet", GOOGLE + "qué+es+C%2B%2B'"),
    ("buscar 100% algodón & lino en google", GOOGLE + "100%25+algodón+%26+lino'"),
    # un comando de bash tal cual
    ("ejecutar el comando ls -la", "ls -la"),
    ("ejecuta la orden echo hola", "echo hola"),
    ("ejecuta el comando sudo apt update", "sudo apt update"),
]


@pytest.mark.parametrize("frase, esperado", CASOS)
def test_frases(frase, esperado):
    assert comando(frase) == esperado


@pytest.mark.parametrize("frase, esperado", CASOS)
def test_frases_usan_reglas_de_ejecutar(frase, esperado):
    assert (regla_de(frase) or "").startswith("ejecutar."), frase


PRIMERA_PERSONA = [
    ("ejecuto hola.py", "python3 hola.py"),
    ("corro servidor.js", "node servidor.js"),
    ("abro foto.png", "xdg-open foto.png"),
    ("compilo hola.c", "gcc hola.c -o hola"),
    ("busco recetas en google", GOOGLE + "recetas'"),
]


@pytest.mark.parametrize("frase, esperado", PRIMERA_PERSONA)
def test_primera_persona(frase, esperado):
    """Para las preguntas: «cómo ejecuto hola.py» se traduce como «ejecuto hola.py»."""
    assert comando(frase) == esperado


# ---------------------------------------------------------------------------
# "ejecutar .py": el único archivo con esa extensión
# ---------------------------------------------------------------------------


def test_solo_extension_sin_archivos(tmp_path):
    with pytest.raises(ErrorTraduccion, match=r"No hay ningún archivo \.py"):
        traducir("ejecutar .py", ctx(cwd=str(tmp_path)))


def test_solo_extension_con_un_archivo(tmp_path):
    (tmp_path / "hola.py").write_text("print('hola')\n")
    (tmp_path / "notas.txt").write_text("")
    (tmp_path / "carpeta.py").mkdir()  # una carpeta no cuenta
    c = ctx(cwd=str(tmp_path))
    assert comando("ejecutar .py", c) == "python3 hola.py"
    assert comando("ejecuta el script .py", c) == "python3 hola.py"
    assert comando("ejecutar .py con los argumentos Ana", c) == "python3 hola.py Ana"
    assert comando("ejecutar .py en segundo plano", c) == "nohup python3 hola.py &"
    assert comando("ejecutar .PY", c) == "python3 hola.py"


def test_solo_extension_con_varios_archivos(tmp_path):
    (tmp_path / "uno.py").write_text("")
    (tmp_path / "dos.py").write_text("")
    with pytest.raises(ErrorTraduccion) as error:
        traducir("ejecutar .py", ctx(cwd=str(tmp_path)))
    assert "dos.py, uno.py" in str(error.value)
    assert "ejecutar dos.py" in str(error.value)


def test_solo_extension_otros_lenguajes(tmp_path):
    (tmp_path / "instalar.sh").write_text("")
    (tmp_path / "juego.c").write_text("")
    (tmp_path / "informe.pdf").write_text("")
    (tmp_path / "web.html").write_text("")
    c = ctx(cwd=str(tmp_path))
    assert comando("ejecutar .sh", c) == "bash instalar.sh"
    assert comando("ejecutar .c", c) == "gcc juego.c -o juego && ./juego"
    assert comando("compilar .c", c) == "gcc juego.c -o juego"
    assert comando("abrir .pdf", c) == "xdg-open informe.pdf"
    assert comando("abrir .html en el navegador", c) == "xdg-open web.html"
    assert comando("abrir .html con firefox", c) == "firefox web.html"


def test_un_archivo_oculto_se_abre_tal_cual(tmp_path):
    (tmp_path / ".gitignore").write_text("")
    assert comando("abrir .gitignore", ctx(cwd=str(tmp_path))) == "xdg-open .gitignore"


# ---------------------------------------------------------------------------
# Cada sistema
# ---------------------------------------------------------------------------


def test_mac_usa_open_y_clang():
    c = ctx(sistema="mac", gestor="brew")
    assert comando("ejecutar juego.c", c) == "clang juego.c -o juego && ./juego"
    assert comando("ejecutar main.cpp", c) == "clang++ main.cpp -o main && ./main"
    assert comando("abrir foto.png", c) == "open foto.png"
    assert comando("abrir google.com", c) == "open https://google.com"
    assert comando("abrir el explorador", c) == "open ."
    assert comando("abre index.html con el navegador", c) == "open index.html"
    assert comando("buscar recetas en google", c) == "open 'https://www.google.com/search?q=recetas'"
    assert comando("ejecutar instalar.sh como administrador", c) == "sudo bash instalar.sh"


def test_termux_usa_termux_open_y_nunca_sudo():
    c = ctx(sistema="termux", gestor="pkg")
    assert comando("ejecutar juego.c", c) == "clang juego.c -o juego && ./juego"
    assert comando("abrir foto.png", c) == "termux-open foto.png"
    assert comando("abrir google.com", c) == "termux-open https://google.com"
    with pytest.raises(ErrorTraduccion, match="Termux"):
        traducir("abrir el explorador", c)
    with pytest.raises(ErrorTraduccion, match="Termux"):
        traducir("ejecutar instalar.sh como administrador", c)


def test_root_no_necesita_sudo():
    assert comando("ejecutar instalar.sh como administrador", ctx(es_root=True)) == "bash instalar.sh"


# ---------------------------------------------------------------------------
# Archivos, webs y programas instalados
# ---------------------------------------------------------------------------


def test_un_archivo_que_existe_gana_a_la_web(tmp_path):
    (tmp_path / "google.com").write_text("")
    (tmp_path / "index.html").write_text("")
    c = ctx(cwd=str(tmp_path))
    assert comando("abrir google.com", c) == "xdg-open google.com"
    assert comando("abrir index.html en el navegador", c) == "xdg-open index.html"


def test_web_sin_dominio_pide_la_direccion_completa():
    with pytest.raises(ErrorTraduccion, match="dirección completa"):
        traducir("abrir la página google")


@pytest.fixture
def programas_instalados(monkeypatch):
    instalados = {"htop", "firefox"}
    monkeypatch.setattr(shutil, "which", lambda nombre, *a, **k: "/usr/bin/" + nombre if nombre in instalados else None)


def test_programas_instalados_se_ejecutan_por_su_nombre(programas_instalados):
    assert comando("ejecutar htop") == "htop"
    assert comando("abrir firefox") == "firefox"
    assert comando("ejecutar mi_programa") == "./mi_programa"
    assert comando("abrir documento") == "xdg-open documento"


def test_un_archivo_local_gana_al_programa_instalado(programas_instalados, tmp_path):
    (tmp_path / "htop").write_text("")
    (tmp_path / "firefox").write_text("")
    c = ctx(cwd=str(tmp_path))
    assert comando("ejecutar htop", c) == "./htop"
    assert comando("abrir firefox", c) == "xdg-open firefox"


@pytest.mark.parametrize(
    "frase, ejemplo",
    [
        ("ejecutar el programa", "ejecutar hola.py"),
        ("ejecutar el script", "ejecutar hola.py"),
        ("ejecutar el archivo", "ejecutar hola.py"),
        ("ejecutar todo", "ejecutar hola.py"),
        ("ejecutar el script en segundo plano", "ejecutar hola.py"),
        ("compilar el archivo", "compilar hola.c"),
        ("abrir el archivo", "abrir foto.png"),
        ("abrir la web", "abrir google.com"),
        ("abrir el archivo con gimp", "abrir foto.png con gimp"),
    ],
)
def test_sin_nombre_pide_cual(frase, ejemplo):
    with pytest.raises(ErrorTraduccion, match="Dime cuál") as error:
        traducir(frase)
    assert ejemplo in str(error.value)


def test_un_archivo_que_se_llama_como_la_palabra_si_vale(tmp_path, monkeypatch):
    (tmp_path / "script").write_text("")
    assert comando("ejecutar el script", ctx(cwd=str(tmp_path))) == "./script"
    monkeypatch.setattr(shutil, "which", lambda *a, **k: None)
    assert comando('ejecutar "script"') == "./script"  # entre comillas es un nombre


def test_navegador_en_cada_sistema():
    assert comando("abrir el navegador", ctx(sistema="mac", gestor="brew")) == "open https://www.google.com"
    assert comando("abrir el navegador", ctx(sistema="termux", gestor="pkg")) == "termux-open https://www.google.com"


def test_avisa_si_el_archivo_no_esta(tmp_path):
    (tmp_path / "hola.py").write_text("")
    (tmp_path / "fotos").mkdir()
    c = ctx(cwd=str(tmp_path))
    with pytest.raises(ErrorTraduccion, match=r"«hola».*¿Quisiste decir hola\.py\?"):
        traducir("ejecutar hola", c)
    with pytest.raises(ErrorTraduccion, match=r"¿Quisiste decir hola\.py\?"):
        traducir("ejecutar Hola.py", c)
    with pytest.raises(ErrorTraduccion, match="ver archivos"):
        traducir("ejecutar nada.py", c)
    with pytest.raises(ErrorTraduccion, match="ver archivos"):
        traducir("abrir foto.png", c)
    with pytest.raises(ErrorTraduccion, match="entrar en fotos"):
        traducir("ejecutar fotos", c)
    assert comando("abrir fotos", c) == "xdg-open fotos"
    assert comando('ejecutar $HOME/prueba.sh', c) == 'bash "$HOME/prueba.sh"'


def test_lenguajes_que_no_se_compilan():
    with pytest.raises(ErrorTraduccion, match="ejecutar"):
        traducir("compilar hola.py")
    with pytest.raises(ErrorTraduccion, match="No conozco la consola"):
        traducir("abrir la consola de cobol")


# ---------------------------------------------------------------------------
# Confirmaciones
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "ejecuta el comando rm -rf carpeta",
        "ejecutar el comando sudo rm notas.txt",
        "ejecutar comando kill 1234",
        "ejecutar el comando mkfs.ext4 /dev/sdb1",
        "ejecuta la orden mv a.txt b.txt",
    ],
)
def test_comandos_que_borran_piden_confirmacion(frase):
    assert es_peligrosa(frase)


@pytest.mark.parametrize(
    "frase",
    ["ejecutar el comando ls -la", "ejecuta el comando sudo apt update", "ejecutar hola.py", "abrir foto.png"],
)
def test_lo_demas_no_pregunta(frase):
    assert not es_peligrosa(frase)


def test_aviso_muestra_el_comando():
    assert "rm -rf carpeta" in traducir("ejecuta el comando rm -rf carpeta").aviso


# ---------------------------------------------------------------------------
# En la consola
# ---------------------------------------------------------------------------


def test_consola_ejecutar_extension_sin_archivos(tmp_path):
    consola, ejecutor, salida = consola_de_prueba(contexto=ctx(cwd=str(tmp_path)))
    assert consola.procesar("ejecutar .py") == 1
    assert ejecutor.comandos == []
    assert "No hay ningún archivo .py" in salida.getvalue()


def test_consola_ejecutar_extension_con_un_archivo(tmp_path):
    (tmp_path / "hola.py").write_text("print('hola')\n")
    consola, ejecutor, _ = consola_de_prueba(contexto=ctx(cwd=str(tmp_path)))
    assert consola.procesar("ejecutar .py") == 0
    assert ejecutor.comandos == [("python3 hola.py", True)]


def test_consola_pregunta_antes_de_un_comando_que_borra():
    consola, ejecutor, salida = consola_de_prueba(respuestas=["n"])
    assert consola.procesar("ejecuta el comando rm -rf carpeta") == 1
    assert ejecutor.comandos == []
    assert "rm -rf carpeta" in salida.getvalue()


def test_consola_pide_confirmacion_fuerte_si_es_catastrofico():
    consola, ejecutor, _ = consola_de_prueba(respuestas=["s"])  # "s" no basta: hay que escribir "si"
    assert consola.procesar("ejecuta el comando rm -rf .") == 1
    assert ejecutor.comandos == []


def test_consola_como_ejecuto_explica_sin_ejecutar():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("cómo ejecuto hola.py") == 0
    assert ejecutor.comandos == []
    assert "ejecutar hola.py" in salida.getvalue()
    assert "python3" not in salida.getvalue()


# ---------------------------------------------------------------------------
# Ejecución de verdad (en una carpeta temporal)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("bash") is None, reason="hace falta bash")
def test_ejecutar_de_verdad_un_script_con_argumentos(tmp_path):
    script = "import sys\nopen('salida.txt', 'w').write('|'.join(sys.argv[1:]))\n"
    (tmp_path / "saludo.py").write_text(script)
    c = ctx(cwd=str(tmp_path))
    orden = comando('ejecutar .py con los argumentos "Ana María" 25', c)
    orden = orden.replace("python3 ", sys.executable + " ", 1)
    ejecutor = Ejecutor(c, escribir=lambda texto: None)
    try:
        assert ejecutor.ejecutar(orden) == 0
    finally:
        ejecutor.cerrar()
    assert (tmp_path / "salida.txt").read_text() == "Ana María|25"


@pytest.mark.skipif(shutil.which("gcc") is None, reason="hace falta gcc")
def test_compilar_y_ejecutar_c_de_verdad(tmp_path):
    codigo = (
        "#include <stdio.h>\n"
        'int main(void) { FILE *f = fopen("salida.txt", "w"); fputs("hola", f); fclose(f); return 0; }\n'
    )
    (tmp_path / "hola.c").write_text(codigo)
    c = ctx(cwd=str(tmp_path))
    resultado = subprocess.run(["bash", "-c", comando("ejecutar hola.c", c)], cwd=str(tmp_path), capture_output=True)
    assert resultado.returncode == 0, resultado.stderr
    assert (tmp_path / "salida.txt").read_text() == "hola"


# ---------------------------------------------------------------------------
# Frases de otras categorías: no son de ejecutar
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "abrir la carpeta fotos",
        "entrar en fotos",
        "iniciar un servidor web",
        "lanzar un ping a google.com",
        "iniciar el servicio nginx",
        "ver la web google.com",
        "descargar https://ejemplo.com/a.zip",
        "buscar hola en notas.txt",
        "buscar archivos .py",
        "abrir notas.txt con nano",
        "instalar git",
        "activar el entorno virtual",
        "ejecutar el entorno virtual",
        "matar el proceso 1234",
    ],
)
def test_no_roba_frases_de_otras_categorias(frase):
    assert not (regla_de(frase) or "").startswith("ejecutar."), frase


# ---------------------------------------------------------------------------
# Calidad de las reglas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("regla", ejecutar.REGLAS, ids=lambda r: r.id)
def test_reglas_bien_formadas(regla):
    assert regla.id.startswith("ejecutar.")
    assert len(regla.descripcion) <= 90, regla.descripcion
    assert len(regla.ejemplos) >= 2
    if regla.peligroso:
        assert regla.aviso


def test_se_mantiene_la_regla_original():
    ids = [r.id for r in ejecutar.REGLAS]
    assert ids[0] == "ejecutar.archivo"
    assert ("ejecutar hola.py", "python3 hola.py") in ejecutar.REGLAS[0].ejemplos


def test_macros_propias_con_prefijo():
    for nombre in ("ejecutar_que", "ejecutar_verbo", "ejecutar_abrir", "ejecutar_web"):
        assert nombre in motor.MACROS
