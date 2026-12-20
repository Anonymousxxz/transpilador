"""Pruebas de las reglas de «Moverse por las carpetas» (reglas/navegacion.py)."""

import os

import pytest

from transpilador import motor
from transpilador.motor import Arg, ErrorTraduccion, Regla
from transpilador.reglas import navegacion, reglas_de, todas_las_reglas
from transpilador.reglas.navegacion import (
    carpeta_personal,
    citar_ruta_usuario,
    es_archivo,
    es_extension_conocida,
    extension_buscada,
    resolver_carpeta,
    ruta_absoluta,
    sin_barra_final,
)

from util import comando, consola_de_prueba, ctx, regla_de

MAC = ctx(sistema="mac")
TERMUX = ctx(sistema="termux", gestor="pkg")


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


# ---------------------------------------------------------------------------
# Los ejemplos de siempre (README, tutorial): no se pueden romper
# ---------------------------------------------------------------------------


def test_ejemplos_canonicos():
    assert comando("ver archivos") == "ls"
    assert comando("entrar en fotos") == "cd fotos"
    assert comando("dónde estoy") == "pwd"
    assert comando("volver atrás") == "cd .."
    assert regla_de("ver archivos") == "navegacion.listar"
    assert regla_de("entrar en fotos") == "navegacion.entrar"
    assert regla_de("dónde estoy") == "navegacion.donde_estoy"


def test_ids_de_la_semilla_siguen_existiendo():
    ids = {r.id for r in navegacion.REGLAS}
    for nombre in ("listar", "listar_en", "entrar", "subir", "inicio", "donde_estoy"):
        assert "navegacion." + nombre in ids


@pytest.mark.parametrize("frase", ["ejecutar x.py", "ejecuta hola.py", "ejecutar .py", "ejecutar el script prueba.sh"])
def test_ejecutar_no_es_de_navegacion_ni_de_archivos(frase):
    regla = regla_de(frase) or ""
    assert not regla.startswith(("navegacion.", "archivos.")), regla


# ---------------------------------------------------------------------------
# Muchas formas de decir lo mismo: (frase, comando, regla)
# ---------------------------------------------------------------------------

CASOS = [
    # listar
    ("ver archivos", "ls", "listar"),
    ("Ver Archivos", "ls", "listar"),
    ("ver los archivos", "ls", "listar"),
    ("muéstrame los archivos", "ls", "listar"),
    ("enséñame los ficheros", "ls", "listar"),
    ("lista los archivos de aquí", "ls", "listar"),
    ("ver el contenido de la carpeta actual", "ls", "listar"),
    ("qué hay aquí", "ls", "listar"),
    ("qué hay en esta carpeta", "ls", "listar"),
    ("¿qué archivos tengo?", "ls", "listar"),
    ("ver todo", "ls", "listar"),
    ("ver archivos y carpetas", "ls", "listar"),
    ("por favor, muéstrame lo que hay", "ls", "listar"),
    ("listar", "ls", "listar"),
    # listar en otra carpeta
    ("ver archivos de fotos", "ls fotos", "listar_en"),
    ("ver la carpeta fotos", "ls fotos", "listar_en"),
    ("qué hay dentro de proyecto", "ls proyecto", "listar_en"),
    ("ver lo que hay en la carpeta src", "ls src", "listar_en"),
    ("qué archivos hay en documentos", "ls ~/Documentos", "listar_en"),
    ("ver el contenido de la carpeta /etc", "ls /etc", "listar_en"),
    ("lista ~/proyectos", "ls ~/proyectos", "listar_en"),
    ("ver archivos de descargas/viejos", "ls ~/Descargas/viejos", "listar_en"),
    ("ver los archivos de casa", "ls ~", "listar_en"),
    ("ver archivos de fotos/", "ls fotos", "listar_en"),
    ("ver los archivos de texto", "ls *.txt", "listar_en"),
    # ocultos y detalles
    ("ver archivos ocultos", "ls -a", "ocultos"),
    ("muestra también los ocultos", "ls -a", "ocultos"),
    ("hay archivos ocultos", "ls -a", "ocultos"),
    ("ver archivos ocultos de proyecto", "ls -a proyecto", "ocultos"),
    ("ver archivos con detalles", "ls -l", "detalles"),
    ("lista larga", "ls -l", "detalles"),
    ("ver los archivos con toda la información", "ls -l", "detalles"),
    ("ver los archivos ocultos con detalles", "ls -la", "todo_detalles"),
    ("lista detallada incluyendo ocultos", "ls -la", "todo_detalles"),
    ("ver archivos con tamaños", "ls -lh", "tamanos"),
    ("cuánto ocupan los archivos de aquí", "ls -lh", "tamanos"),
    ("ver los archivos más nuevos", "ls -lt", "ordenar_fecha"),
    ("ordena los archivos por fecha", "ls -lt", "ordenar_fecha"),
    ("ver archivos ordenados por tamaño", "ls -lhS", "ordenar_tamano"),
    ("ver los archivos más pesados", "ls -lhS", "ordenar_tamano"),
    # carpetas, extensiones, árbol, contar
    ("ver solo las carpetas", "ls -d */", "listar_carpetas"),
    ("muestra únicamente los directorios", "ls -d */", "listar_carpetas"),
    ("qué carpetas hay en proyecto", "ls -d proyecto/*/", "listar_carpetas"),
    ("ver archivos .py", "ls *.py", "listar_extension"),
    ("ver archivos py", "ls *.py", "listar_extension"),
    ("ver los archivos con extensión .md", "ls *.md", "listar_extension"),
    ("ver todos los .jpg", "ls *.jpg", "listar_extension"),
    ("ver los .py", "ls *.py", "listar_extension"),
    ("qué archivos .txt hay", "ls *.txt", "listar_extension"),
    ("ver los archivos de tipo javascript", "ls *.js", "listar_extension"),
    ("ver los archivos .pdf de descargas", "ls ~/Descargas/*.pdf", "listar_extension"),
    ("ver el árbol", "ls -R", "arbol"),
    ("árbol de carpetas", "ls -R", "arbol"),
    ("ver todo con las subcarpetas", "ls -R", "arbol"),
    ("ver el árbol de proyecto", "ls -R proyecto", "arbol"),
    ("cuántos archivos hay", "ls | wc -l", "contar"),
    ("cuenta los archivos de aquí", "ls | wc -l", "contar"),
    ("número de archivos", "ls | wc -l", "contar"),
    ("cuántos archivos hay en descargas", "ls ~/Descargas | wc -l", "contar"),
    # dónde estoy
    ("dónde estoy", "pwd", "donde_estoy"),
    ("donde estoy?", "pwd", "donde_estoy"),
    ("en qué directorio estoy", "pwd", "donde_estoy"),
    ("ruta actual", "pwd", "donde_estoy"),
    ("cuál es la carpeta actual", "pwd", "donde_estoy"),
    ("qué carpeta es esta", "pwd", "donde_estoy"),
    ("dime dónde estoy", "pwd", "donde_estoy"),
    ("dime en qué carpeta estoy", "pwd", "donde_estoy"),
    ("muéstrame dónde estoy", "pwd", "donde_estoy"),
    # entrar
    ("entrar en fotos", "cd fotos", "entrar"),
    ("entra en la carpeta fotos", "cd fotos", "entrar"),
    ("entrar fotos", "cd fotos", "entrar"),
    ("accede a proyecto", "cd proyecto", "entrar"),
    ("ir a fotos", "cd fotos", "entrar"),
    ("vete a la carpeta src", "cd src", "entrar"),
    ("muévete a proyecto/src", "cd proyecto/src", "entrar"),
    ("me muevo a fotos", "cd fotos", "entrar"),
    ("nos movemos a la carpeta fotos", "cd fotos", "entrar"),
    ("me meto en fotos", "cd fotos", "entrar"),
    ("me voy a la carpeta src", "cd src", "entrar"),
    ("cambiar de carpeta a fotos", "cd fotos", "entrar"),
    ("ir a /etc", "cd /etc", "entrar"),
    ("ir a ~/proyectos", "cd ~/proyectos", "entrar"),
    ("ir a descargas", "cd ~/Descargas", "entrar"),
    ("ve al escritorio", "cd ~/Escritorio", "entrar"),
    ("entrar en documentos/trabajo", "cd ~/Documentos/trabajo", "entrar"),
    ("ir a downloads", "cd ~/Descargas", "entrar"),
    ('entrar en "Mis Fotos"', "cd 'Mis Fotos'", "entrar"),
    ("entrar en -raro", "cd ./-raro", "entrar"),
    ("abre la carpeta proyecto", "cd proyecto", "entrar"),
    # subir
    ("volver atrás", "cd ..", "subir"),
    ("volver", "cd ..", "subir"),
    ("atrás", "cd ..", "subir"),
    ("ir hacia arriba", "cd ..", "subir"),
    ("subir", "cd ..", "subir"),
    ("sube una carpeta", "cd ..", "subir"),
    ("salir de esta carpeta", "cd ..", "subir"),
    ("ir a la carpeta padre", "cd ..", "subir"),
    ("regresar", "cd ..", "subir"),
    ("subir tres niveles", "cd ../../..", "subir_niveles"),
    ("volver 2 carpetas atrás", "cd ../..", "subir_niveles"),
    ("ir atrás dos carpetas", "cd ../..", "subir_niveles"),
    # anterior, inicio, raíz
    ("volver a la carpeta anterior", "cd -", "anterior"),
    ("vuelve a donde estaba", "cd -", "anterior"),
    ("carpeta anterior", "cd -", "anterior"),
    ("ir a casa", "cd ~", "inicio"),
    ("vuelve a casa", "cd ~", "inicio"),
    ("ir a mi carpeta personal", "cd ~", "inicio"),
    ("ir al directorio home", "cd ~", "inicio"),
    ("ir a la raíz", "cd /", "raiz"),
    ("ve a la carpeta raíz", "cd /", "raiz"),
]


@pytest.mark.parametrize("frase, esperado, nombre", CASOS, ids=[c[0] for c in CASOS])
def test_frases(frase, esperado, nombre):
    assert regla_de(frase) == "navegacion." + nombre
    assert comando(frase) == esperado


# ---------------------------------------------------------------------------
# Lo que depende de lo que hay en el disco (con carpetas temporales)
# ---------------------------------------------------------------------------


def test_carpeta_local_gana_a_la_personal(tmp_path):
    (tmp_path / "descargas").mkdir()
    assert comando("entrar en descargas", en(tmp_path)) == "cd descargas"
    assert comando("ver archivos de descargas", en(tmp_path)) == "ls descargas"


def test_carpeta_personal_en_ingles_si_es_la_que_existe(tmp_path):
    casa = tmp_path / "casa"
    trabajo = tmp_path / "trabajo"
    (casa / "Downloads").mkdir(parents=True)
    trabajo.mkdir()
    contexto = ctx(cwd=str(trabajo), home=str(casa))
    assert comando("ir a descargas", contexto) == "cd ~/Downloads"
    # Si no existe ninguna, en Linux se usa la española.
    assert comando("ir al escritorio", contexto) == "cd ~/Escritorio"


def test_carpetas_personales_en_mac_y_termux():
    assert comando("ir a descargas", MAC) == "cd ~/Downloads"
    assert comando("ver archivos del escritorio", MAC) == "ls ~/Desktop"
    assert comando("ir a música", MAC) == "cd ~/Music"
    assert comando("ir a descargas", TERMUX) == "cd ~/storage/downloads"
    assert comando("ir a imágenes", TERMUX) == "cd ~/storage/pictures"


def test_que_hay_en_un_archivo_es_su_contenido(tmp_path):
    (tmp_path / "notas").write_text("hola\n")
    (tmp_path / "fotos").mkdir()
    assert comando("qué hay en notas", en(tmp_path)) == "cat notas"
    assert comando("qué hay en fotos", en(tmp_path)) == "ls fotos"
    # Aunque no exista, «notas.txt» tiene pinta de archivo.
    assert comando("qué hay en notas.txt") == "cat notas.txt"
    assert comando("ver las notas.txt") == "cat notas.txt"


def test_que_hay_en_un_comprimido_avisa():
    with pytest.raises(ErrorTraduccion, match="ver datos.zip sin descomprimir"):
        comando("qué hay dentro de datos.zip")


def test_corrige_mayusculas_y_tildes_si_no_hay_dudas(tmp_path):
    if not distingue_mayusculas(tmp_path):
        pytest.skip("este sistema de archivos no distingue mayúsculas")
    (tmp_path / "Proyectos").mkdir()
    (tmp_path / "Música").mkdir()
    contexto = en(tmp_path)
    assert comando("entrar en proyectos", contexto) == "cd Proyectos"
    assert comando("ver archivos de proyectos", contexto) == "ls Proyectos"
    assert comando("ver archivos ocultos de proyectos", contexto) == "ls -a Proyectos"
    assert comando("ver archivos de musica", contexto) == "ls Música"
    # Entre comillas se respeta lo escrito.
    assert comando('entrar en "proyectos"', contexto) == "cd proyectos"


def test_no_corrige_si_hay_dudas(tmp_path):
    if not distingue_mayusculas(tmp_path):
        pytest.skip("este sistema de archivos no distingue mayúsculas")
    (tmp_path / "Fotos").mkdir()
    (tmp_path / "fotos").mkdir()
    assert comando("entrar en FOTOS", en(tmp_path)) == "cd FOTOS"
    assert comando("entrar en fotos", en(tmp_path)) == "cd fotos"


def test_mayusculas_y_tildes_en_carpetas_personales():
    assert comando("ir a IMÁGENES") == "cd ~/Imágenes"
    assert comando("ir a musica") == "cd ~/Música"
    assert comando("ir a Vídeos") == "cd ~/Vídeos"


# ---------------------------------------------------------------------------
# Errores amables
# ---------------------------------------------------------------------------


def test_subir_demasiados_niveles():
    with pytest.raises(ErrorTraduccion):
        comando("subir 50 niveles")
    with pytest.raises(ErrorTraduccion):
        comando("subir cero niveles")


def test_entrar_en_python_explica_el_prefijo():
    with pytest.raises(ErrorTraduccion, match="python_"):
        comando("entrar en python")


def test_entrar_en_carpeta_llamada_python_si_existe(tmp_path):
    (tmp_path / "python").mkdir()
    assert comando("entrar en python", en(tmp_path)) == "cd python"


def test_extension_desconocida():
    with pytest.raises(ErrorTraduccion, match="extensión"):
        comando("ver archivos raros")


# ---------------------------------------------------------------------------
# No se queda con frases de otras categorías
# ---------------------------------------------------------------------------


def _mis_reglas_y(*otras):
    from transpilador.reglas import archivos

    return list(navegacion.REGLAS) + list(archivos.REGLAS) + list(otras)


def _falsa(id_regla, patron):
    return Regla(id=id_regla, patrones=[patron], comando="true", descripcion="regla falsa para la prueba")


@pytest.mark.parametrize(
    "frase, falsa",
    [
        ("ver los procesos", _falsa("sistema.procesos", "<ver> [<todo>] procesos")),
        ("ver las ramas", _falsa("git.ramas", "<ver> [<todo>] ramas")),
        ("ver los permisos de notas.txt", _falsa("permisos.ver", "<ver> permisos (de|del) {archivo}")),
        ("entrar por ssh a pi@casa", _falsa("red.ssh", "<entrar> por ssh a {destino}")),
        ("ir a la web ejemplo.com", _falsa("ejecutar.web", "<entrar> a [la] (web|pagina) {url}")),
        ("ver el contenido del zip datos.zip", _falsa("comprimir.ver", "<ver> contenido (de|del) zip {archivo}")),
        ("quitar el paquete vim", _falsa("paquetes.quitar", "<borrar> paquete {nombre}")),
        ("borrar la rama vieja", _falsa("git.borrar_rama", "<borrar> rama {rama}")),
    ],
)
def test_reglas_mas_concretas_de_otras_categorias_ganan(frase, falsa):
    encontrado = motor.buscar(frase, _mis_reglas_y(falsa))
    assert encontrado is not None and encontrado[0].id == falsa.id


@pytest.mark.parametrize(
    "frase, categoria",
    [
        ("ver los procesos", "sistema"),
        ("ver la memoria", "sistema"),
        ("borrar la pantalla", "sistema"),
        ("ver la ip", "red"),
        ("ver las ramas", "git"),
        ("ver los cambios", "git"),
        ("ver los permisos de notas.txt", "permisos"),
        ("ver el contenido de datos.zip", "comprimir"),
        ("ver los paquetes instalados", "paquetes"),
        ("abrir notas.txt", "ejecutar"),
        ("abrir fotos", "ejecutar"),
    ],
)
def test_si_otra_categoria_entiende_la_frase_gana_ella(frase, categoria):
    suyas = reglas_de(categoria)
    if motor.buscar(frase, suyas) is None:
        pytest.skip("la categoría %s todavía no entiende «%s»" % (categoria, frase))
    assert (regla_de(frase) or "").startswith(categoria + ".")


@pytest.mark.parametrize("frase", ["salir", "ayuda", "historial", "ls", "cd fotos", "abrir notas.txt"])
def test_no_entiende_lo_que_no_es_suyo(frase):
    regla = regla_de(frase) or ""
    assert not regla.startswith("navegacion."), regla


# ---------------------------------------------------------------------------
# Funciones de ayuda (también las usa reglas/archivos.py)
# ---------------------------------------------------------------------------


def test_ruta_absoluta():
    c = ctx()
    assert ruta_absoluta("fotos", c) == "/home/usuario/fotos"
    assert ruta_absoluta("~/fotos", c) == "/home/usuario/fotos"
    assert ruta_absoluta("../x", c) == "/home/x"
    assert ruta_absoluta("/etc", c) == "/etc"


def test_resolver_carpeta_devuelve_el_mismo_objeto_si_no_cambia():
    c = ctx()
    valor = Arg("proyecto")
    assert resolver_carpeta(valor, c) is valor
    for raro in ("/etc", "~/x", "./x", "$HOME", "-x"):
        arg = Arg(raro)
        assert resolver_carpeta(arg, c) is arg
    assert resolver_carpeta(Arg("descargas"), c) == "~/Descargas"
    assert resolver_carpeta(Arg("Escritorio/fotos/"), c) == "~/Escritorio/fotos"
    assert resolver_carpeta(Arg("casa"), c) == "~"


def test_resolver_carpeta_conserva_las_comillas():
    nuevo = resolver_carpeta(Arg("descargas/mis cosas", citado=True), ctx())
    assert nuevo.citado
    assert citar_ruta_usuario(nuevo) == "~/'Descargas/mis cosas'"


def test_citar_ruta_usuario():
    assert citar_ruta_usuario(Arg("fotos")) == "fotos"
    assert citar_ruta_usuario(Arg("mis cosas", citado=True)) == "'mis cosas'"
    assert citar_ruta_usuario(Arg("~/mis cosas", citado=True)) == "~/'mis cosas'"
    assert citar_ruta_usuario(Arg("~", citado=True)) == "~"
    assert citar_ruta_usuario(Arg("-raro")) == "./-raro"


def test_carpeta_personal():
    assert carpeta_personal("descargas", ctx()) == "~/Descargas"
    assert carpeta_personal("Downloads", ctx()) == "~/Descargas"
    assert carpeta_personal("vídeos", MAC) == "~/Movies"
    assert carpeta_personal("documentos", TERMUX) == "~/storage/shared/Documents"
    assert carpeta_personal("proyecto", ctx()) is None


def test_extension_buscada():
    assert extension_buscada(".py") == "py"
    assert extension_buscada("*.py") == "py"
    assert extension_buscada("py") == "py"
    assert extension_buscada("python") == "py"
    assert extension_buscada("texto") == "txt"
    assert extension_buscada("fotos") is None
    assert extension_buscada("notas.txt") is None
    assert es_extension_conocida(".py") and es_extension_conocida("pdf")
    assert not es_extension_conocida(".gitignore")


def test_es_archivo_y_sin_barra_final(tmp_path):
    (tmp_path / "datos").write_text("x")
    (tmp_path / "fotos.2024").mkdir()
    c = en(tmp_path)
    assert es_archivo("datos", c)
    assert not es_archivo("fotos.2024", c)
    assert es_archivo("notas.txt", c)
    assert not es_archivo("proyecto", c)
    assert sin_barra_final(Arg("fotos/")) == "fotos"
    assert sin_barra_final(Arg("/")) == "/"


# ---------------------------------------------------------------------------
# Reglas bien escritas
# ---------------------------------------------------------------------------


def test_descripciones_cortas_y_ejemplos():
    for regla in navegacion.REGLAS:
        assert len(regla.descripcion) <= 90, regla.id
        assert len(regla.ejemplos) >= 2, regla.id
        assert all(esperado is not None for _, esperado in regla.ejemplos), regla.id
        assert regla.id.startswith("navegacion."), regla.id


def test_nada_de_navegacion_es_peligroso():
    for regla in navegacion.REGLAS:
        assert not regla.peligroso, regla.id


def test_la_consola_ejecuta_cd_desde_espanol():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("entrar en fotos") == 0
    assert ejecutor.comandos == [("cd fotos", True)]
    assert salida.getvalue() == ""


def test_todas_las_reglas_de_navegacion_estan_cargadas():
    cargadas = {r.id for r in todas_las_reglas()}
    assert {r.id for r in navegacion.REGLAS} <= cargadas
