"""Pruebas de las reglas de «Archivos y carpetas» (reglas/archivos.py)."""

import os
import re

import pytest

from transpilador import motor
from transpilador.motor import ErrorTraduccion, Regla
from transpilador.reglas import archivos, navegacion, reglas_de

from util import comando, consola_de_prueba, ctx, es_peligrosa, regla_de, traducir

MAC = ctx(sistema="mac")


def en(carpeta, **cambios):
    """Contexto de pruebas dentro de una carpeta de verdad (tmp_path)."""
    return ctx(cwd=str(carpeta), home=str(carpeta), **cambios)


def distingue_mayusculas(carpeta):
    """False en sistemas de archivos que no distinguen «Fotos» de «fotos» (macOS, Windows)."""
    prueba = carpeta / "Mayus"
    prueba.mkdir()
    distingue = not (carpeta / "mayus").exists()
    prueba.rmdir()
    return distingue


def error_de(frase, contexto=None):
    """Mensaje de error amable que da ``frase`` (falla si no da error)."""
    with pytest.raises(ErrorTraduccion) as info:
        comando(frase, contexto)
    return str(info.value)


# ---------------------------------------------------------------------------
# Muchas formas de decir lo mismo: (frase, comando, regla)
# ---------------------------------------------------------------------------

CASOS = [
    # crear carpetas
    ("crear carpeta fotos", "mkdir fotos", "crear_carpeta"),
    ("crear la carpeta fotos", "mkdir fotos", "crear_carpeta"),
    ("crear un directorio llamado src", "mkdir src", "crear_carpeta"),
    ('crea una nueva carpeta que se llame "mis fotos"', "mkdir 'mis fotos'", "crear_carpeta"),
    ("haz una carpeta proyectos", "mkdir proyectos", "crear_carpeta"),
    ("nueva carpeta copias", "mkdir copias", "crear_carpeta"),
    ("crear las carpetas a, b y c", "mkdir a b c", "crear_carpeta"),
    ("crear carpeta proyecto/src", "mkdir -p proyecto/src", "crear_carpeta"),
    ("crear la carpeta fotos en el escritorio", "mkdir ~/Escritorio/fotos", "crear_carpeta"),
    ("crear una carpeta datos dentro de proyecto", "mkdir proyecto/datos", "crear_carpeta"),
    # crear archivos
    ("crear archivo notas.txt", "touch notas.txt", "crear_archivo"),
    ("crea un fichero vacío llamado datos.csv", "touch datos.csv", "crear_archivo"),
    ("nuevo archivo index.html", "touch index.html", "crear_archivo"),
    ("crear un archivo nuevo llamado README.md", "touch README.md", "crear_archivo"),
    ("crea hola.py y adios.py", "touch hola.py adios.py", "crear_archivo"),
    ("crear .gitignore", "touch .gitignore", "crear_archivo"),
    ("crear archivo notas.txt en la carpeta proyecto", "touch proyecto/notas.txt", "crear_archivo"),
    ("crear y editar hola.py", "nano hola.py", "crear_y_editar"),
    ("crea el archivo script.sh y edítalo", "nano script.sh", "crear_y_editar"),
    ("crear notas.txt con nano", "nano notas.txt", "crear_y_editar"),
    ("crear un archivo nuevo notas.txt para escribir", "nano notas.txt", "crear_y_editar"),
    # ver
    ("ver notas.txt", "cat notas.txt", "ver"),
    ("ver el archivo hola.py", "cat hola.py", "ver"),
    ("lee el fichero notas.txt", "cat notas.txt", "ver"),
    ("mira notas.txt", "cat notas.txt", "ver"),
    ("dime qué pone en notas.txt", "cat notas.txt", "ver"),
    ("qué dice el archivo notas.txt", "cat notas.txt", "ver"),
    ("qué contiene notas.txt", "cat notas.txt", "ver"),
    ("muéstrame el contenido de notas.txt", "cat notas.txt", "ver"),
    ("imprime el contenido de notas.txt", "cat notas.txt", "ver"),
    ("abrir notas.txt en la terminal", "cat notas.txt", "ver"),
    ("ver /etc/hosts", "cat /etc/hosts", "ver"),
    ("ver ~/.bashrc", "cat ~/.bashrc", "ver"),
    ("ver mis descargas", "ls ~/Descargas", "ver"),
    ("leer registro.log página a página", "less registro.log", "ver_paginado"),
    ("ver registro.log con calma", "less registro.log", "ver_paginado"),
    ("abre notas.txt con less", "less notas.txt", "ver_paginado"),
    # editar
    ("editar notas.txt", "nano notas.txt", "editar"),
    ("modifica notas.txt", "nano notas.txt", "editar"),
    ("edita el fichero config.ini con nano", "nano config.ini", "editar"),
    ("abrir notas.txt en el editor", "nano notas.txt", "editar"),
    ("abre notas.txt para modificarlo", "nano notas.txt", "editar"),
    ("abrir con nano notas.txt", "nano notas.txt", "editar"),
    ("escribe en el archivo notas.txt", "nano notas.txt", "editar"),
    ("editar .gitignore", "nano .gitignore", "editar"),
    # información
    ("dame información de notas.txt", "stat notas.txt", "info"),
    ("ver las propiedades de foto.png", "stat foto.png", "info"),
    ("todo sobre notas.txt", "stat notas.txt", "info"),
    ("cuándo se creó foto.png", "stat foto.png", "info"),
    ("qué tipo de archivo es datos", "file datos", "tipo"),
    ("dime el formato de foto.png", "file foto.png", "tipo"),
    ("qué formato tiene video", "file video", "tipo"),
    ("ver la ruta completa de notas.txt", "realpath notas.txt", "ruta_completa"),
    ("ruta absoluta de fotos", "realpath fotos", "ruta_completa"),
    ("en qué carpeta está guardado notas.txt", "realpath notas.txt", "ruta_completa"),
    # tamaños
    ("cuánto ocupa la carpeta fotos", "du -sh fotos", "tamano"),
    ("cuánto pesa la carpeta descargas", "du -sh ~/Descargas", "tamano"),
    ("cuánto ocupan a.txt y b.txt", "du -sh a.txt b.txt", "tamano"),
    ("qué tamaño tiene la carpeta proyecto", "du -sh proyecto", "tamano"),
    ("cuánto ocupa todo lo que hay aquí", "du -sh .", "tamano"),
    ("cuánto ocupa la carpeta actual", "du -sh .", "tamano"),
    ("ver lo que más ocupa", "du -sh * | sort -h", "tamanos_todo"),
    ("qué es lo que más espacio ocupa", "du -sh * | sort -h", "tamanos_todo"),
    ("cuánto ocupa cada carpeta", "du -sh * | sort -h", "tamanos_todo"),
    ("ver lo que más ocupa en descargas", "du -sh ~/Descargas/* | sort -h", "tamanos_todo"),
    ("qué pesa más en proyecto", "du -sh proyecto/* | sort -h", "tamanos_todo"),
    # copiar
    ("copiar notas.txt a fotos", "cp -i notas.txt fotos", "copiar"),
    ("copia el archivo notas.txt a la carpeta fotos", "cp -i notas.txt fotos", "copiar"),
    ("copiar notas.txt y foto.png a respaldo", "cp -i notas.txt foto.png respaldo", "copiar"),
    ("copia todos los archivos .txt a la carpeta textos", "cp -i *.txt textos", "copiar"),
    ("copiar todos los pdf a documentos", "cp -i *.pdf ~/Documentos", "copiar"),
    ("copia la carpeta proyecto como proyecto2", "cp -ri proyecto proyecto2", "copiar"),
    ("copia notas.txt como apuntes.txt", "cp -i notas.txt apuntes.txt", "copiar"),
    ("haz una copia de notas.txt en respaldo", "cp -i notas.txt respaldo", "copiar"),
    ("copiar notas.txt", "cp -i notas.txt notas_copia.txt", "duplicar"),
    ("duplica notas.txt", "cp -i notas.txt notas_copia.txt", "duplicar"),
    ("haz una copia de la carpeta fotos", "cp -ri fotos fotos_copia", "duplicar"),
    ("duplicar datos.tar.gz", "cp -i datos.tar.gz datos_copia.tar.gz", "duplicar"),
    ("duplicar .bashrc", "cp -i .bashrc .bashrc_copia", "duplicar"),
    ("duplicar fotos/a.png", "cp -i fotos/a.png fotos/a_copia.png", "duplicar"),
    # mover y renombrar
    ("mover notas.txt a fotos", "mv -i notas.txt fotos", "mover"),
    ("mueve notas.txt a la carpeta textos", "mv -i notas.txt textos", "mover"),
    ("lleva foto.png al escritorio", "mv -i foto.png ~/Escritorio", "mover"),
    ("traslada a.txt y b.txt a viejos", "mv -i a.txt b.txt viejos", "mover"),
    ("mover todos los .log a la carpeta registros", "mv -i *.log registros", "mover"),
    ("mover notas.txt a ~/textos", "mv -i notas.txt ~/textos", "mover"),
    ("mete foto.png en la carpeta fotos", "mv -i foto.png fotos", "mover"),
    ("pasa los archivos a.txt y b.txt a la carpeta viejos", "mv -i a.txt b.txt viejos", "mover"),
    ("renombrar notas.txt a apuntes.txt", "mv -i notas.txt apuntes.txt", "renombrar"),
    ("renombra el archivo notas.txt a apuntes.txt", "mv -i notas.txt apuntes.txt", "renombrar"),
    ("cambia el nombre de la carpeta fotos a imagenes", "mv -i fotos imagenes", "renombrar"),
    ("cambia el nombre de notas.txt por apuntes.txt", "mv -i notas.txt apuntes.txt", "renombrar"),
    ("renombrar fotos/a.png como b.png", "mv -i fotos/a.png fotos/b.png", "renombrar"),
    ("ponle de nombre apuntes.txt a notas.txt", "mv -i notas.txt apuntes.txt", "renombrar"),
    ("ponle el nombre apuntes.txt al archivo notas.txt", "mv -i notas.txt apuntes.txt", "renombrar"),
    # borrar y vaciar
    ("borrar notas.txt", "rm notas.txt", "borrar"),
    ("borra el fichero notas.txt", "rm notas.txt", "borrar"),
    ("elimina notas.txt y foto.png", "rm notas.txt foto.png", "borrar"),
    ("quitar notas.txt", "rm notas.txt", "borrar"),
    ("borrar *.log", "rm *.log", "borrar"),
    ("borrar foto.png de la carpeta fotos", "rm fotos/foto.png", "borrar"),
    ('borra "lista de la compra.txt"', "rm 'lista de la compra.txt'", "borrar"),
    ("borra todos los archivos .tmp", "rm *.tmp", "borrar_extension"),
    ("elimina todos los .pyc", "rm *.pyc", "borrar_extension"),
    ("borrar todos los archivos de tipo texto", "rm *.txt", "borrar_extension"),
    ("borrar el directorio build", "rm -r build", "borrar_carpeta"),
    ("elimina las carpetas a y b", "rm -r a b", "borrar_carpeta"),
    ("borrar la carpeta build entera", "rm -r build", "borrar_carpeta"),
    ("borrar la carpeta vacía tmp", "rmdir tmp", "borrar_carpeta_vacia"),
    ("elimina el directorio vacío viejo", "rmdir viejo", "borrar_carpeta_vacia"),
    ("borrar la carpeta tmp si está vacía", "rmdir tmp", "borrar_carpeta_vacia"),
    ("vaciar registro.log", "> registro.log", "vaciar"),
    ("vacía el archivo registro.log", "> registro.log", "vaciar"),
    ("deja notas.txt en blanco", "> notas.txt", "vaciar"),
    ("borra todo lo que pone en el archivo notas.txt", "> notas.txt", "vaciar"),
    ("vacía la carpeta tmp", "rm -r tmp/*", "vaciar_carpeta"),
    ("borra el contenido de la carpeta tmp", "rm -r tmp/*", "vaciar_carpeta"),
    ("borrar todo lo que hay dentro de cache", "rm -r cache/*", "vaciar_carpeta"),
    # buscar
    ("buscar notas.txt", "find . -iname notas.txt", "buscar_nombre"),
    ("busca notas", "find . -iname '*notas*'", "buscar_nombre"),
    ("encuentra hola.py", "find . -iname hola.py", "buscar_nombre"),
    ("localiza el archivo notas.txt", "find . -iname notas.txt", "buscar_nombre"),
    ("buscar archivos que se llamen informe", "find . -iname '*informe*'", "buscar_nombre"),
    ("busca ficheros llamados *.bak", "find . -name '*.bak'", "buscar_nombre"),
    ("busca el archivo notas.txt en documentos", "find ~/Documentos -iname notas.txt", "buscar_nombre"),
    ("dónde está foto.png", "find . -iname foto.png", "buscar_nombre"),
    ("buscar 'mi foto*'", "find . -iname 'mi foto*'", "buscar_nombre"),
    ("buscar archivos .py", "find . -name '*.py'", "buscar_extension"),
    ("buscar todos los archivos .mp3", "find . -name '*.mp3'", "buscar_extension"),
    ("buscar archivos .jpg en imágenes", "find ~/Imágenes -name '*.jpg'", "buscar_extension"),
    ("buscar todos los archivos de tipo pdf", "find . -name '*.pdf'", "buscar_extension"),
    ("buscar archivos de python", "find . -name '*.py'", "buscar_extension"),
    ("dónde están los archivos .log", "find . -name '*.log'", "buscar_extension"),
    ("buscar archivos terminados en .bak en proyecto", "find proyecto -name '*.bak'", "buscar_extension"),
    ("busca la carpeta src", "find . -type d -iname '*src*'", "buscar_carpeta"),
    ("buscar carpetas que se llamen node_modules", "find . -type d -iname '*node_modules*'", "buscar_carpeta"),
    ("dónde está la carpeta fotos", "find . -type d -iname '*fotos*'", "buscar_carpeta"),
    ("buscar archivos modificados recientemente", "find . -type f -mtime -1", "buscar_recientes"),
    ("busca archivos editados en los últimos 3 días", "find . -type f -mtime -3", "buscar_recientes"),
    ("buscar archivos cambiados en la última hora", "find . -type f -mmin -60", "buscar_recientes"),
    ("buscar archivos modificados este mes", "find . -type f -mtime -30", "buscar_recientes"),
    ("buscar archivos de hoy", "find . -type f -mtime -1", "buscar_recientes"),
    ("qué archivos he modificado hoy", "find . -type f -mtime -1", "buscar_recientes"),
    ("buscar archivos muy grandes", "find . -size +100M", "buscar_grandes"),
    ("buscar archivos de más de 1 giga", "find . -size +1G", "buscar_grandes"),
    ("buscar archivos mayores de 200M", "find . -size +200M", "buscar_grandes"),
    ("busca archivos de más de cien megas", "find . -size +100M", "buscar_grandes"),
    ("buscar archivos de más de 10 kilos", "find . -size +10k", "buscar_grandes"),
    ("qué archivos ocupan más de 1 G", "find . -size +1G", "buscar_grandes"),
    ("buscar carpetas vacías", "find . -empty", "buscar_vacios"),
    ("buscar archivos y carpetas vacíos", "find . -empty", "buscar_vacios"),
    ("qué carpetas están vacías", "find . -empty", "buscar_vacios"),
    # enlaces
    ("crear un enlace simbólico a /etc/hosts llamado hosts", "ln -s /etc/hosts hosts", "enlace"),
    ("crea un atajo a proyecto llamado p", "ln -s proyecto p", "enlace"),
    ("enlazar notas.txt como atajo.txt", "ln -s notas.txt atajo.txt", "enlace"),
    ("crear un acceso directo a la carpeta fotos en el escritorio", "ln -s ~/fotos ~/Escritorio", "enlace"),
    ("crear un enlace a notas.txt llamado docs/atajo", "ln -s ~/notas.txt docs/atajo", "enlace"),
]


@pytest.mark.parametrize("frase, esperado, nombre", CASOS, ids=[c[0] for c in CASOS])
def test_frases(frase, esperado, nombre):
    assert regla_de(frase) == "archivos." + nombre
    assert comando(frase) == esperado


# ---------------------------------------------------------------------------
# Lo peligroso pide confirmación, y el aviso dice qué se va a perder
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, trozo_aviso",
    [
        ("borrar notas.txt", "notas.txt"),
        ("borrar a.txt y b.txt", "a.txt, b.txt"),
        ("borrar todos los .tmp", ".tmp"),
        ("borrar la carpeta fotos", "fotos"),
        ("vaciar registro.log", "registro.log"),
        ("vaciar la carpeta cache", "cache"),
    ],
)
def test_lo_que_borra_es_peligroso(frase, trozo_aviso):
    coincidencia = traducir(frase)
    assert coincidencia.peligroso
    assert coincidencia.aviso and trozo_aviso in coincidencia.aviso
    assert "{" not in coincidencia.aviso


@pytest.mark.parametrize(
    "frase",
    [
        "crear carpeta fotos",
        "crear archivo notas.txt",
        "copiar notas.txt a fotos",
        "mover notas.txt a fotos",
        "renombrar a.txt a b.txt",
        "borrar la carpeta vacía tmp",
        "ver notas.txt",
        "buscar notas.txt",
    ],
)
def test_lo_que_no_pierde_nada_no_pregunta(frase):
    assert not es_peligrosa(frase)


def test_copiar_mover_y_renombrar_preguntan_antes_de_sobrescribir():
    for frase in ("copiar a.txt a b", "mover a.txt a b", "renombrar a.txt a b.txt", "duplicar a.txt"):
        assert " -i " in comando(frase) or comando(frase).split()[1].endswith("i"), frase


def test_avisos_usan_huecos_que_existen():
    for regla in archivos.REGLAS:
        if not regla.aviso:
            continue
        for nombre in re.findall(r"\{(\w+)\}", regla.aviso):
            assert nombre in regla.huecos, (regla.id, nombre)


def test_todo_lo_que_borra_o_vacia_es_peligroso():
    for regla in archivos.REGLAS:
        borra = any(regla.generar(dict(v), ctx()).startswith(("rm ", "> ")) for v in _valores_de(regla))
        if borra:
            assert regla.peligroso and regla.aviso, regla.id


def _valores_de(regla):
    """Valores de los ejemplos de una regla (para generar sus comandos)."""
    for frase, _ in regla.ejemplos:
        encontrado = motor.buscar(frase, [regla])
        if encontrado:
            yield encontrado[2]


def test_la_consola_pide_confirmacion_para_borrar():
    consola, ejecutor, salida = consola_de_prueba(respuestas=["n"])
    assert consola.procesar("borrar notas.txt") == 1
    assert ejecutor.comandos == []
    assert "para siempre" in salida.getvalue()

    consola, ejecutor, _ = consola_de_prueba(respuestas=["s"])
    consola.procesar("borrar notas.txt")
    assert ejecutor.comandos == [("rm notas.txt", True)]


def test_la_consola_crea_carpetas_sin_preguntar():
    consola, ejecutor, _ = consola_de_prueba()
    assert consola.procesar("crear carpeta fotos") == 0
    assert ejecutor.comandos == [("mkdir fotos", True)]


# ---------------------------------------------------------------------------
# Seguridad: frases raras no acaban en comandos absurdos o peligrosos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, trozo",
    [
        ("borrar todo", "seguridad"),
        ("borra todos los archivos", "seguridad"),
        ("borrar *", "seguridad"),
        ("copiar todo a fotos", "seguridad"),
        ("mover todo a fotos", "seguridad"),
        ("borrar la carpeta actual", "sal primero"),
        ("borrar la carpeta /", "seguridad"),
        ("borrar la carpeta ~", "seguridad"),
        ("vaciar la carpeta ~", "seguridad"),
        ("borrar la carpeta ..", "seguridad"),
        ("borrar la papelera", "papelera"),
        ("vaciar la papelera", "papelera"),
        ("mover notas.txt a la papelera", "papelera"),
        ("copiar notas.txt al portapapeles", "copia el texto con el ratón"),
        ("haz una copia de seguridad", "copia de seguridad"),
        ("borrar el archivo", "nombre exacto"),
        ("crear carpeta", "llamar"),
        ("crear un archivo", "llamar"),
        ("crear fotos", "archivo o una carpeta"),
        ("crear a.txt fotos", "No sé qué quieres crear"),
        ("renombrar notas.txt", "nombre nuevo"),
        ("crear un enlace a notas.txt", "llamar"),
        ("buscar los archivos de tipo raro", "extensión"),
        ("buscar archivos de más de 5 litros", "unidad"),
        ("buscar archivos modificados en los últimos 0 días", "días"),
        ("ver https://ejemplo.com", "ver la página https://ejemplo.com"),
        ("ver $HOME", "dime el valor de HOME"),
        ("ver datos.zip", "ver datos.zip sin descomprimir"),
        ("ver copia.tar.gz", "ver copia.tar.gz sin descomprimir"),
        ("ver notas.gz", "descomprimir notas.gz"),
        ("ver foto.png", "abrir foto.png"),
        ("editar video.mp4", "abrir video.mp4"),
    ],
)
def test_errores_amables(frase, trozo):
    assert trozo in error_de(frase)


@pytest.mark.parametrize(
    "frase",
    [
        "quitar el paquete vim",
        "borrar la rama vieja",
        "eliminar el usuario pepe",
        "borrar el commit",
        "borrar el historial",
        "borrar la caché",
        "vaciar la caché",
        "borrar el paquete vim y todo",
    ],
)
def test_borrar_palabras_sueltas_que_no_existen_no_da_rm(frase):
    try:
        resultado = comando(frase)
    except ErrorTraduccion as error:
        assert "No hay ningún archivo" in str(error)
    else:
        # Otra categoría ya entiende la frase: entonces no es un rm nuestro.
        assert not regla_de(frase).startswith("archivos."), resultado


@pytest.mark.parametrize(
    "frase, trozo",
    [
        ("información de la red", "no es un archivo"),
        ("detalles del procesador", "no es un archivo"),
        ("modificar permisos", "no es un archivo"),
        ("crear un usuario", "no es un archivo"),
        ("crear usuario pepe", "no es un archivo"),
        ("copiar la contraseña", "no es un archivo"),
        ("duplicar la pantalla", "no es un archivo"),
        ("buscar ayuda", "Escribe «ayuda»"),
        ("tamaño del disco", "espacio libre en disco"),
        ("cuánto ocupa la memoria", "ver la memoria"),
        ("vaciar la pantalla", "escribe: limpiar la pantalla"),
    ],
)
def test_cosas_del_ordenador_no_son_archivos(frase, trozo):
    assert trozo in error_de(frase)


def test_las_pistas_de_sistema_llevan_a_frases_que_se_entienden():
    for frase in ("espacio libre en disco", "ver la memoria"):
        assert (regla_de(frase) or "").startswith("sistema."), frase


@pytest.mark.parametrize(
    "frase, sugerencia, regla",
    [
        ("ver $HOME", "dime el valor de HOME", "sistema.ver_variable"),
        ("ver https://ejemplo.com", "ver la página https://ejemplo.com", "red.ver_pagina"),
        ("ver datos.zip", "ver datos.zip sin descomprimir", "comprimir.listar"),
        ('ver "mis fotos.zip"', 'ver "mis fotos.zip" sin descomprimir', "comprimir.listar"),
        ("ver notas.gz", "descomprimir notas.gz", "comprimir.descomprimir"),
        ("vaciar la pantalla", "limpiar la pantalla", "sistema.limpiar"),
        ("borrar todo", "borrar todos los .tmp", "archivos.borrar_extension"),
        ("copiar notas.txt al portapapeles", "ver notas.txt", "archivos.ver"),
    ],
)
def test_los_errores_sugieren_frases_que_se_entienden(frase, sugerencia, regla):
    """Lo que se sugiere escribir es una frase en español que de verdad funciona, no un comando."""
    assert sugerencia in error_de(frase)
    assert regla_de(sugerencia) == regla


def test_un_archivo_de_verdad_con_nombre_de_cosa_se_respeta(tmp_path):
    (tmp_path / "red").write_text("x")
    (tmp_path / "permisos").write_text("x")
    contexto = en(tmp_path)
    assert comando("información de la red", contexto) == "stat red"
    assert comando("modificar permisos", contexto) == "nano permisos"


def test_si_se_puede_mirar_la_carpeta_avisa_antes_de_fallar(tmp_path):
    (tmp_path / "notas.txt").write_text("hola")
    (tmp_path / "fotos").mkdir()
    contexto = en(tmp_path)
    assert "notas.txt" in error_de("información de notas", contexto)
    assert "No hay ningún archivo ni carpeta llamado «proyecto»" in error_de("cuánto ocupa proyecto", contexto)
    # Las carpetas personales no se comprueban aquí: se buscan en tu carpeta personal.
    assert comando("cuánto ocupa vídeos", contexto) == "du -sh ~/Vídeos"
    assert comando("cuánto ocupa fotos", contexto) == "du -sh fotos"
    assert comando("qué tipo de archivo es notas.txt", contexto) == "file notas.txt"


def test_borrar_el_nombre_raro_entre_comillas_se_respeta():
    assert comando('borrar "historial"') == "rm historial"
    assert comando("borrar -raro.txt") == "rm ./-raro.txt"


# ---------------------------------------------------------------------------
# Lo que depende de lo que hay en el disco (con carpetas temporales)
# ---------------------------------------------------------------------------


def test_borrar_una_carpeta_sin_decirlo_avisa(tmp_path):
    (tmp_path / "fotos").mkdir()
    assert "borrar la carpeta fotos" in error_de("borrar fotos", en(tmp_path))
    assert comando("borrar fotos con todo", en(tmp_path)) == "rm -r fotos"


def test_borrar_archivo_sin_extension_que_existe(tmp_path):
    (tmp_path / "LEEME").write_text("hola")
    assert comando("borrar LEEME", en(tmp_path)) == "rm LEEME"


def test_borrar_enlace_a_carpeta_es_rm_normal(tmp_path):
    (tmp_path / "real").mkdir()
    os.symlink(str(tmp_path / "real"), str(tmp_path / "atajo"))
    assert comando("borrar atajo", en(tmp_path)) == "rm atajo"


def test_copiar_carpeta_que_existe_usa_r(tmp_path):
    (tmp_path / "fotos").mkdir()
    os.symlink(str(tmp_path / "fotos"), str(tmp_path / "atajo"))
    assert comando("copiar fotos a respaldo", en(tmp_path)) == "cp -ri fotos respaldo"
    assert comando("copiar atajo a respaldo", en(tmp_path)) == "cp -ri atajo respaldo"
    assert comando("duplicar fotos", en(tmp_path)) == "cp -ri fotos fotos_copia"


def test_ver_una_carpeta_la_lista(tmp_path):
    (tmp_path / "fotos").mkdir()
    assert comando("ver fotos", en(tmp_path)) == "ls fotos"


def test_ver_sugiere_nombres_parecidos(tmp_path):
    (tmp_path / "notas.txt").write_text("hola")
    mensaje = error_de("ver notas", en(tmp_path))
    assert "notas.txt" in mensaje


def test_ver_palabra_suelta_que_no_existe():
    assert "No hay ningún archivo ni carpeta llamado «memorias»" in error_de("ver memorias")


def test_atajo_punto_extension(tmp_path):
    (tmp_path / "hola.py").write_text("print('hola')")
    contexto = en(tmp_path)
    assert comando("ver .py", contexto) == "cat hola.py"
    assert comando("editar .py", contexto) == "nano hola.py"
    assert comando("información de .py", contexto) == "stat hola.py"
    (tmp_path / "adios.py").write_text("print('adios')")
    mensaje = error_de("ver .py", contexto)
    assert "adios.py" in mensaje and "hola.py" in mensaje
    assert "No hay ningún archivo .sh" in error_de("ver .sh", contexto)


def test_editar_carpeta_avisa(tmp_path):
    (tmp_path / "fotos").mkdir()
    assert "es una carpeta" in error_de("editar fotos", en(tmp_path))
    assert "es una carpeta" in error_de("ver fotos poco a poco", en(tmp_path))


def test_vaciar_carpeta_y_archivo_cruzados(tmp_path):
    (tmp_path / "fotos").mkdir()
    (tmp_path / "notas").write_text("x")
    assert "vaciar la carpeta fotos" in error_de("vaciar fotos", en(tmp_path))
    assert "vaciar notas" in error_de("vaciar la carpeta notas", en(tmp_path))
    assert "vaciar notas.txt" in error_de("vaciar la carpeta notas.txt")


def test_enlace_a_otra_carpeta_usa_ruta_completa(tmp_path):
    (tmp_path / "docs").mkdir()
    contexto = en(tmp_path)
    assert comando("crear un enlace a notas.txt llamado docs", contexto) == "ln -s ~/notas.txt docs"
    assert comando("crear un enlace a notas.txt llamado atajo", contexto) == "ln -s notas.txt atajo"


def test_corrige_mayusculas_y_tildes_de_lo_que_existe(tmp_path):
    if not distingue_mayusculas(tmp_path):
        pytest.skip("este sistema de archivos no distingue mayúsculas")
    (tmp_path / "Fotos").mkdir()
    (tmp_path / "LEEME.md").write_text("hola")
    (tmp_path / "notas.txt").write_text("x")
    contexto = en(tmp_path)
    assert comando("ver leeme.md", contexto) == "cat LEEME.md"
    assert comando("editar leeme.md", contexto) == "nano LEEME.md"
    assert comando("duplicar leeme.md", contexto) == "cp -i LEEME.md LEEME_copia.md"
    assert comando("renombrar leeme.md a README.md", contexto) == "mv -i LEEME.md README.md"
    assert comando("cuánto ocupa fotos", contexto) == "du -sh Fotos"
    # Sin corregir el destino, mv le cambiaría el nombre a notas.txt en vez de moverlo.
    assert comando("mover notas.txt a fotos", contexto) == "mv -i notas.txt Fotos"
    # Un nombre nuevo no se cambia por otro que ya existe.
    assert comando("copiar notas.txt como Notas.txt", contexto) == "cp -i notas.txt Notas.txt"


def test_para_borrar_no_se_adivinan_mayusculas(tmp_path):
    if not distingue_mayusculas(tmp_path):
        pytest.skip("este sistema de archivos no distingue mayúsculas")
    (tmp_path / "Fotos").mkdir()
    (tmp_path / "LEEME.md").write_text("hola")
    contexto = en(tmp_path)
    assert "borrar LEEME.md" in error_de("borrar leeme.md", contexto)
    assert "borrar la carpeta Fotos" in error_de("borrar la carpeta fotos", contexto)
    assert "vaciar la carpeta Fotos" in error_de("vaciar la carpeta fotos", contexto)
    assert "vaciar LEEME.md" in error_de("vaciar leeme.md", contexto)
    assert comando("borrar LEEME.md", contexto) == "rm LEEME.md"


def test_destino_personal_en_mac():
    assert comando("mover notas.txt a descargas", MAC) == "mv -i notas.txt ~/Downloads"
    assert comando("copiar notas.txt al escritorio", MAC) == "cp -i notas.txt ~/Desktop"


def test_stat_en_mac():
    assert comando("información de notas.txt", MAC) == "stat -x notas.txt"
    assert comando("información de notas.txt") == "stat notas.txt"


def test_borrar_no_traduce_carpetas_personales():
    # En lo que borra no se adivina: «descargas» no se convierte en ~/Descargas.
    assert comando("borrar la carpeta descargas") == "rm -r descargas"
    assert comando("vaciar la carpeta descargas") == "rm -r descargas/*"


# ---------------------------------------------------------------------------
# No se queda con frases de otras categorías
# ---------------------------------------------------------------------------


def _mis_reglas_y(*otras):
    return list(navegacion.REGLAS) + list(archivos.REGLAS) + list(otras)


def _falsa(id_regla, patron):
    return Regla(id=id_regla, patrones=[patron], comando="true", descripcion="regla falsa para la prueba")


@pytest.mark.parametrize(
    "frase, falsa",
    [
        ("buscar hola en notas.txt", _falsa("texto.buscar", "<buscar> {texto} en {archivo}")),
        ("escribe hola en notas.txt", _falsa("texto.escribir", "<escribir> {texto} en {archivo}")),
        ("mete hola en notas.txt", _falsa("texto.escribir", "<escribir> {texto} en {archivo}")),
        ("quitar el paquete vim", _falsa("paquetes.quitar", "<borrar> paquete {nombre}")),
        ("buscar el paquete vim", _falsa("paquetes.buscar", "<buscar> paquete {nombre}")),
        ("borrar la rama vieja", _falsa("git.borrar_rama", "<borrar> rama {rama}")),
        ("crear una rama nueva", _falsa("git.crear_rama", "<crear> rama [nueva|<archivos_nuevo>]")),
        ("crear un zip de fotos", _falsa("comprimir.zip", "<crear> zip (de|con) {cosas...}")),
        ("copiar notas.txt a pi@casa:/tmp por ssh", _falsa("red.scp", "<copiar> {origen} a {destino} por ssh")),
        ("hacer ejecutable script.sh", _falsa("permisos.ejecutable", "<crear> ejecutable {archivo}")),
        ("abrir notas.txt", _falsa("ejecutar.abrir", "<abrir> {archivo}")),
    ],
)
def test_reglas_mas_concretas_de_otras_categorias_ganan(frase, falsa):
    encontrado = motor.buscar(frase, _mis_reglas_y(falsa))
    assert encontrado is not None and encontrado[0].id == falsa.id


@pytest.mark.parametrize(
    "frase, categoria",
    [
        ("buscar hola en notas.txt", "texto"),
        ("busca la palabra error en registro.log", "texto"),
        ("escribe hola en notas.txt", "texto"),
        ("ver las primeras líneas de notas.txt", "texto"),
        ("ver las últimas líneas de registro.log", "texto"),
        ("contar las líneas de notas.txt", "texto"),
        ("ver las diferencias entre a.txt y b.txt", "texto"),
        ("borrar la pantalla", "sistema"),
        ("cuánto espacio queda en el disco", "sistema"),
        ("copiar notas.txt a usuario@servidor:/tmp por ssh", "red"),
        ("descargar https://ejemplo.com/foto.jpg", "red"),
        ("hacer ejecutable script.sh", "permisos"),
        ("ver los permisos de notas.txt", "permisos"),
        ("comprimir la carpeta fotos", "comprimir"),
        ("descomprimir datos.zip", "comprimir"),
        ("quitar el paquete vim", "paquetes"),
        ("buscar el paquete vim", "paquetes"),
        ("borrar la rama vieja", "git"),
        ("ejecutar hola.py", "ejecutar"),
        ("abrir notas.txt", "ejecutar"),
        ("abrir foto.png", "ejecutar"),
    ],
)
def test_si_otra_categoria_entiende_la_frase_gana_ella(frase, categoria):
    if motor.buscar(frase, reglas_de(categoria)) is None:
        pytest.skip("la categoría %s todavía no entiende «%s»" % (categoria, frase))
    assert (regla_de(frase) or "").startswith(categoria + ".")


def test_los_ejemplos_de_otras_categorias_no_son_mios():
    """Ninguna regla de archivos se queda con un ejemplo de otra categoría."""
    from transpilador.reglas import todas_las_reglas

    for regla in todas_las_reglas():
        if regla.categoria in ("archivos", "navegacion"):
            continue
        for frase, _ in regla.ejemplos:
            assert not (regla_de(frase) or "").startswith(("archivos.", "navegacion.")), (regla.id, frase)


# ---------------------------------------------------------------------------
# Reglas bien escritas
# ---------------------------------------------------------------------------


def test_descripciones_cortas_y_ejemplos_exactos():
    for regla in archivos.REGLAS:
        assert len(regla.descripcion) <= 90, regla.id
        assert len(regla.ejemplos) >= 2, regla.id
        assert all(esperado is not None for _, esperado in regla.ejemplos), regla.id
        assert regla.id.startswith("archivos."), regla.id


def test_macros_con_prefijo_de_la_categoria():
    fuente = open(archivos.__file__, encoding="utf-8").read()
    bloque = fuente.split("definir_macros(", 1)[1].split("\n)\n", 1)[0]
    for nombre in re.findall(r'^\s{8}"(\w+)":', bloque, flags=re.M):
        assert nombre.startswith("archivos_"), nombre
