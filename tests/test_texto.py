"""Pruebas de las reglas de «Trabajar con texto» (reglas/texto.py)."""

import re

import pytest

from transpilador.motor import ErrorTraduccion

from util import comando, ctx, es_peligrosa, regla_de


def _regla_y_comando(frase, contexto=None):
    return regla_de(frase), comando(frase, contexto)


@pytest.mark.parametrize(
    "frase, regla, esperado",
    [
        # buscar (grep -n)
        ("busca hola en notas.txt", "texto.buscar", "grep -n hola notas.txt"),
        ("encuentra la palabra adiós en carta.txt", "texto.buscar", "grep -n adiós carta.txt"),
        ('buscar "hola mundo" dentro del archivo notas.txt', "texto.buscar", "grep -n 'hola mundo' notas.txt"),
        ('buscar "voy en bus" en notas.txt', "texto.buscar", "grep -n 'voy en bus' notas.txt"),
        ("buscar hola mundo en notas.txt", "texto.buscar", "grep -n 'hola mundo' notas.txt"),
        ("dónde aparece error en registro.log", "texto.buscar", "grep -n error registro.log"),
        ("en qué línea está main en programa.py", "texto.buscar", "grep -n main programa.py"),
        ("ver las líneas de registro.log que contienen error", "texto.buscar", "grep -n error registro.log"),
        ("buscar import en todos los archivos .py", "texto.buscar", "grep -n import *.py"),
        ("buscar hola en los archivos txt", "texto.buscar", "grep -n hola *.txt"),
        ("¿Puedes buscar hola en notas.txt, por favor?", "texto.buscar", "grep -n hola notas.txt"),
        ("buscar el texto notas.txt en documentos", "texto.buscar", "grep -nF notas.txt documentos"),
        # mayúsculas
        ("busca hola sin distinguir mayúsculas y minúsculas en notas.txt", "texto.buscar_mayusculas", "grep -in hola notas.txt"),
        ("buscar Error en app.log da igual mayúsculas", "texto.buscar_mayusculas", "grep -in Error app.log"),
        # en todo / carpetas (grep -r)
        ("busca hola en todas partes", "texto.buscar_en_todo", "grep -rn hola ."),
        ("busca la palabra TODO en todos los ficheros", "texto.buscar_en_todo", "grep -rn TODO ."),
        ("buscar hola en la carpeta src", "texto.buscar_en_todo", "grep -rn hola src"),
        ("buscar hola dentro de los archivos de la carpeta src", "texto.buscar_en_todo", "grep -rn hola src"),
        ("busca clave en todos los archivos sin importar mayúsculas", "texto.buscar_en_todo_mayusculas", "grep -rin clave ."),
        # contar coincidencias
        ("cuántas veces sale la palabra hola en notas.txt", "texto.contar_apariciones", "grep -o hola notas.txt | wc -l"),
        ("dime cuántas veces aparece error en registro.log", "texto.contar_apariciones", "grep -o error registro.log | wc -l"),
        ("cuántas líneas contienen error en registro.log", "texto.contar_lineas_con", "grep -c error registro.log"),
        ("ver las líneas de notas.txt que no tienen hola", "texto.lineas_sin", "grep -v hola notas.txt"),
        # wc
        ("cuántas líneas hay en notas.txt", "texto.contar_lineas", "wc -l notas.txt"),
        ("dime cuántas líneas tiene notas.txt", "texto.contar_lineas", "wc -l notas.txt"),
        ("número de líneas de notas.txt", "texto.contar_lineas", "wc -l notas.txt"),
        ("contar las líneas de *.py", "texto.contar_lineas", "wc -l *.py"),
        ("cuenta las palabras de notas.txt", "texto.contar_palabras", "wc -w notas.txt"),
        ("cuántos caracteres tiene notas.txt", "texto.contar_caracteres", "wc -m notas.txt"),
        # head / tail / sed -n
        ("muéstrame las 3 primeras líneas de notas.txt", "texto.primeras_lineas", "head -n 3 notas.txt"),
        ("primeras líneas de notas.txt", "texto.primeras_lineas", "head notas.txt"),
        ("lee las primeras veinte líneas del archivo datos.csv", "texto.primeras_lineas", "head -n 20 datos.csv"),
        ("ver las últimas líneas de registro.log", "texto.ultimas_lineas", "tail registro.log"),
        ("las últimas cinco líneas de registro.log", "texto.ultimas_lineas", "tail -n 5 registro.log"),
        ("vigila registro.log", "texto.seguir", "tail -f registro.log"),
        ("ver lo que se escribe en registro.log", "texto.seguir", "tail -f registro.log"),
        ("qué pone en la línea 3 de notas.txt", "texto.linea_n", "sed -n '3p' notas.txt"),
        ("ver de la línea 10 a la 5 de notas.txt", "texto.lineas_rango", "sed -n '5,10p' notas.txt"),
        ("ver las líneas de notas.txt numeradas", "texto.numerar", "cat -n notas.txt"),
        # sort / uniq / diff
        ("ordena nombres.txt", "texto.ordenar", "sort nombres.txt"),
        ("ordenar nombres.txt por orden alfabético", "texto.ordenar", "sort nombres.txt"),
        ("ordenar las líneas de nombres.txt al revés", "texto.ordenar_inverso", "sort -r nombres.txt"),
        ("ordena numeros.txt numéricamente", "texto.ordenar_numeros", "sort -n numeros.txt"),
        ("ordena notas.txt de mayor a menor", "texto.ordenar_numeros_inverso", "sort -nr notas.txt"),
        ("quita los duplicados de lista.txt", "texto.quitar_repetidas", "sort -u lista.txt"),
        ("elimina las líneas duplicadas de lista.txt", "texto.quitar_repetidas", "sort -u lista.txt"),
        ("ver las líneas únicas de lista.txt", "texto.quitar_repetidas", "sort -u lista.txt"),
        ("compara a.txt y b.txt", "texto.comparar", "diff a.txt b.txt"),
        ("qué diferencias hay entre a.txt y b.txt", "texto.comparar", "diff a.txt b.txt"),
        ("en qué se diferencian a.txt y b.txt", "texto.comparar", "diff a.txt b.txt"),
        ("compara a.txt con b.txt uno al lado del otro", "texto.comparar_lado", "diff -y a.txt b.txt"),
        # escribir / añadir
        ("escribe hola en notas.txt", "texto.escribir", "echo hola > notas.txt"),
        ('pon "hola mundo" en saludo.txt', "texto.escribir", "echo 'hola mundo' > saludo.txt"),
        ('escribe "voy en bus" en notas.txt', "texto.escribir", "echo 'voy en bus' > notas.txt"),
        ("escribe en notas.txt: hola mundo", "texto.escribir", "echo 'hola mundo' > notas.txt"),
        ("escribe -n en opciones.txt", "texto.escribir", "printf '%s\\n' -n > opciones.txt"),
        ("escribe it's ok en x.txt", "texto.escribir", "echo 'it'\"'\"'s ok' > x.txt"),
        ("escribe hola $USER en saludo.txt", "texto.escribir", "echo 'hola $USER' > saludo.txt"),
        ("añade comprar pan a lista.txt", "texto.anadir", "echo 'comprar pan' >> lista.txt"),
        ("agrega una línea con adiós al final de notas.txt", "texto.anadir", "echo adiós >> notas.txt"),
        ("apunta en lista.txt comprar pan", "texto.anadir", "echo 'comprar pan' >> lista.txt"),
        ("añade al archivo lista.txt la línea leche", "texto.anadir", "echo leche >> lista.txt"),
        # echo
        ("imprime hola", "texto.mostrar", "echo hola"),
        ("imprime el archivo notas.txt", "texto.mostrar", "cat notas.txt"),
        ("escribe hola mundo en la terminal", "texto.mostrar", "echo 'hola mundo'"),
        # tr / columnas
        ("pon notas.txt en mayúsculas", "texto.mayusculas", "tr '[:lower:]' '[:upper:]' < notas.txt"),
        ("escribe hola en mayúsculas", "texto.mayusculas", "echo hola | tr '[:lower:]' '[:upper:]'"),
        ("pasa 3.14 a mayúsculas", "texto.mayusculas", "echo 3.14 | tr '[:lower:]' '[:upper:]'"),
        ("ver la columna 2 de datos.tsv", "texto.columna", "cut -f2 datos.tsv"),
        ("saca la columna 3 de datos.txt separada por comas", "texto.columna", "cut -d, -f3 datos.txt"),
        ("extrae la columna 1 de usuarios.txt separada por dos puntos", "texto.columna", "cut -d: -f1 usuarios.txt"),
    ],
)
def test_frases(frase, regla, esperado):
    assert _regla_y_comando(frase) == (regla, esperado)


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("cambia hola por adiós en notas.txt", "sed -i 's/hola/adiós/g' notas.txt"),
        ("en notas.txt cambia hola por adiós", "sed -i 's/hola/adiós/g' notas.txt"),
        ("reemplaza todos los hola por adiós en notas.txt", "sed -i 's/hola/adiós/g' notas.txt"),
        ("reemplaza la casa por el piso en x.txt", "sed -i 's/la casa/el piso/g' x.txt"),
        ('sustituye "uno por uno" por dos en x.txt', "sed -i 's/uno por uno/dos/g' x.txt"),
        ('reemplaza "pan con queso" por tortilla en menu.txt', "sed -i 's/pan con queso/tortilla/g' menu.txt"),
        ("reemplaza hola con adiós en notas.txt", "sed -i 's/hola/adiós/g' notas.txt"),
        # símbolos de sed escapados: / & \ . * [
        ("reemplazar a/b por c&d en x.txt", "sed -i 's/a\\/b/c\\&d/g' x.txt"),
        ("cambia a.b* por [x] en x.txt", "sed -i 's/a\\.b\\*/[x]/g' x.txt"),
        ("cambia C:\\dir por D:\\dir en rutas.txt", "sed -i 's/C:\\\\dir/D:\\\\dir/g' rutas.txt"),
        ("cambia it's por it is en x.txt", "sed -i 's/it'\"'\"'s/it is/g' x.txt"),
        # símbolos dichos con palabras
        ("reemplaza todas las comas por puntos en datos.csv", "sed -i 's/,/./g' datos.csv"),
        ("cambia las comas por ; en datos.csv", "sed -i 's/,/;/g' datos.csv"),
        ("cambia los espacios por guiones bajos en nombres.txt", "sed -i 's/ /_/g' nombres.txt"),
        ("cambia puntos por goles en partido.txt", "sed -i 's/puntos/goles/g' partido.txt"),
        ('cambia "comas" por puntos en x.txt', "sed -i 's/comas/puntos/g' x.txt"),
    ],
)
def test_reemplazar(frase, esperado):
    assert regla_de(frase) == "texto.reemplazar"
    assert comando(frase) == esperado
    assert es_peligrosa(frase)


def test_sed_en_mac_necesita_comillas_vacias():
    mac = ctx(sistema="mac")
    assert comando("cambia hola por adiós en notas.txt", mac) == "sed -i '' 's/hola/adiós/g' notas.txt"
    assert comando("borra las líneas que contienen error de app.log", mac) == "sed -i '' '/error/d' app.log"
    # Termux y Linux usan GNU sed
    assert comando("cambia a por b en x.txt", ctx(sistema="termux")) == "sed -i 's/a/b/g' x.txt"


def test_borrar_lineas():
    assert comando("borra las líneas que contienen la palabra debug de app.log") == "sed -i '/debug/d' app.log"
    assert comando("elimina las líneas con http://x de enlaces.txt") == "sed -i '/http:\\/\\/x/d' enlaces.txt"
    assert es_peligrosa("borrar las líneas que contienen error de registro.log")


def test_grep_texto_raro():
    # -e para que un texto que empieza por - no sea una opción; -F para buscar símbolos tal cual
    assert comando("buscar -v en ayuda.txt") == "grep -n -e -v ayuda.txt"
    assert comando("buscar a*b en x.txt") == "grep -nF 'a*b' x.txt"
    assert comando("buscar $HOME en config.txt") == "grep -nF '$HOME' config.txt"
    assert comando('buscar "it\'s" en x.txt') == "grep -n 'it'\"'\"'s' x.txt"
    assert comando('buscar hola en "mis notas.txt"') == "grep -n hola 'mis notas.txt'"
    assert comando("buscar hola en -raro.txt") == "grep -n hola ./-raro.txt"


def test_buscar_en_una_carpeta_real_usa_r(tmp_path):
    (tmp_path / "src").mkdir()
    c = ctx(cwd=str(tmp_path))
    assert comando("buscar hola en src", c) == "grep -rn hola src"
    assert comando("buscar hola en notas.txt", c) == "grep -n hola notas.txt"


def test_buscar_un_nombre_de_archivo_en_una_carpeta_es_dudoso():
    with pytest.raises(ErrorTraduccion) as error:
        comando("buscar notas.txt en documentos")
    assert "buscar el archivo notas.txt en documentos" in str(error.value)
    with pytest.raises(ErrorTraduccion):
        comando("buscar foto.png en la carpeta fotos")
    # con un archivo como destino no hay duda: es texto
    assert comando("buscar index.html en leeme.md") == "grep -nF index.html leeme.md"


def test_escribir_solo_es_peligroso_si_el_archivo_tiene_algo(tmp_path):
    c = ctx(cwd=str(tmp_path))
    assert not es_peligrosa("escribe hola en notas.txt", c)
    (tmp_path / "vacio.txt").write_text("")
    assert not es_peligrosa("escribe hola en vacio.txt", c)
    (tmp_path / "notas.txt").write_text("algo importante\n")
    assert es_peligrosa("escribe hola en notas.txt", c)
    assert es_peligrosa("escribe en notas.txt: hola", c)
    # añadir nunca sobrescribe
    assert not es_peligrosa("añade hola a notas.txt", c)


def test_aviso_de_escribir_dice_el_archivo(tmp_path):
    from util import traducir

    (tmp_path / "notas.txt").write_text("x")
    coincidencia = traducir("escribe hola en notas.txt", ctx(cwd=str(tmp_path)))
    assert "notas.txt" in coincidencia.aviso


def test_no_se_escribe_en_una_carpeta(tmp_path):
    (tmp_path / "fotos").mkdir()
    c = ctx(cwd=str(tmp_path))
    with pytest.raises(ErrorTraduccion):
        comando("escribe hola en fotos", c)
    with pytest.raises(ErrorTraduccion):
        comando("añade hola a fotos", c)


def test_tr_con_archivo_que_existe_sin_extension(tmp_path):
    (tmp_path / "LEEME").write_text("hola")
    c = ctx(cwd=str(tmp_path))
    assert comando("pasa LEEME a minúsculas", c) == "tr '[:upper:]' '[:lower:]' < LEEME"
    assert comando("pasa hola a mayúsculas", c) == "echo hola | tr '[:lower:]' '[:upper:]'"


def test_errores_claros():
    with pytest.raises(ErrorTraduccion):
        comando("ver la línea 0 de notas.txt")
    with pytest.raises(ErrorTraduccion):
        comando("ver la columna 0 de datos.csv")
    with pytest.raises(ErrorTraduccion):
        comando("saca la columna 3 de datos.txt separada por xyz")


@pytest.mark.parametrize(
    "frase, regla",
    [
        ('buscar "" en notas.txt', "texto.buscar"),
        ('cambia "" por x en notas.txt', "texto.reemplazar"),
        ('borra las líneas que contienen "" de notas.txt', "texto.borrar_lineas"),
    ],
)
def test_los_errores_proponen_frases_que_se_entienden(frase, regla):
    """El ejemplo que da el mensaje es una frase en español que funciona, nunca un comando."""
    with pytest.raises(ErrorTraduccion) as error:
        comando(frase)
    propuesta = str(error.value).split("por ejemplo: ")[1]
    assert regla_de(propuesta) == regla
    assert comando(propuesta)


def test_el_error_del_separador_propone_separadores_que_se_entienden():
    with pytest.raises(ErrorTraduccion) as error:
        comando("saca la columna 3 de datos.txt separada por xyz")
    propuestos = str(error.value).split("Prueba con: ")[1].rstrip(".")
    separadores = re.split(r", | o ", propuestos)
    assert "dos puntos" in separadores
    for separador in separadores:
        frase = "saca la columna 3 de datos.txt separada por " + separador
        assert regla_de(frase) == "texto.columna"
        assert comando(frase)


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("pon hola en notas.txt", "echo hola > notas.txt"),
        ("pon la frase hola en notas.txt", "echo hola > notas.txt"),
        ("pon hola al final de notas.txt", "echo hola >> notas.txt"),
        ("pon hola en pantalla", "echo hola"),
        ('añade "un alias" a .bashrc', "echo 'un alias' >> .bashrc"),
        ('pon "el volumen" en x.txt', "echo 'el volumen' > x.txt"),
        ("añade la frase el perro ladra a x.txt", "echo 'el perro ladra' >> x.txt"),
        ("escribe la casa es roja en notas.txt", "echo 'la casa es roja' > notas.txt"),  # «escribe» es literal
        ("apunta comprar pan en lista.txt", "echo 'comprar pan' >> lista.txt"),
    ],
)
def test_poner_y_anadir_texto(frase, esperado):
    assert comando(frase) == esperado


@pytest.mark.parametrize(
    "frase",
    [
        "pon un alias en .bashrc",
        "añade un alias en .bashrc",
        "añade la variable PATH a .bashrc",
        "guarda la fecha de hoy en fecha.txt",
        "pon el volumen en 50",
        "imprime la ruta actual",
        "pon este texto en x.txt",
    ],
)
def test_con_un_articulo_delante_pide_comillas(frase):
    """«pon un alias en .bashrc» describe algo: no se escribe la frase tal cual."""
    with pytest.raises(ErrorTraduccion) as error:
        comando(frase)
    assert "comillas" in str(error.value)


def test_peligrosos_y_no_peligrosos():
    assert not es_peligrosa("buscar hola en notas.txt")
    assert not es_peligrosa("ordena nombres.txt")
    assert not es_peligrosa("quita los duplicados de lista.txt")  # solo enseña el resultado
    assert es_peligrosa("cambia hola por adiós en notas.txt")


@pytest.mark.parametrize(
    "frase",
    [
        # navegación
        "ver archivos",
        "qué hay en la carpeta fotos",
        "ordenar los archivos por tamaño",
        # archivos
        "ver notas.txt",
        "buscar archivos .txt en Descargas",
        "busca el archivo notas.txt en documentos",
        "borrar notas.txt",
        "crear archivo notas.txt",
        "escribir en notas.txt",
        # otras categorías
        "añade /usr/local/bin al PATH",
        "pon en marcha el servidor",
        "hacer ejecutable script.sh",
        "descomprimir fotos.zip",
    ],
)
def test_no_roba_frases_de_otras_categorias(frase):
    assert not (regla_de(frase) or "").startswith("texto.")


def test_nombres_que_empiezan_por_guion_no_son_opciones():
    assert comando("ordena -lista.txt") == "sort ./-lista.txt"
    assert comando("contar las líneas de -a.txt y b.txt") == "wc -l ./-a.txt b.txt"
    assert comando("comparar -viejo.txt con nuevo.txt") == "diff ./-viejo.txt nuevo.txt"
    assert comando('ordena "mi lista.txt"') == "sort 'mi lista.txt'"
