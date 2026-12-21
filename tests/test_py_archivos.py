"""Python en español: archivos, carpetas y el sistema.

Las frases se comparan con el Python que tienen que dar (como árbol, sin las
líneas de importar). Lo que toca el disco se ejecuta de verdad, siempre
dentro de una carpeta temporal de la prueba.
"""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path

import pytest

from test_python_es import CTX, DICCIONARIO, correr, traducir

from transpilador.python_es import Traductor
from transpilador.python_es.ayudas import Ayudas


def _normal(codigo: str) -> str:
    return ast.dump(ast.parse(codigo))


def _python(frase: str) -> str:
    """El Python de la frase; una cuenta suelta sin el ``_es.ver`` que la enseña."""
    obtenido = traducir(frase)
    if obtenido.startswith("_es.ver(") and "\n" not in obtenido:
        obtenido = obtenido[len("_es.ver("):-1]
    return obtenido


def _igual(frase: str, esperado: str) -> None:
    obtenido = _python(frase)
    assert _normal(obtenido) == _normal(esperado), obtenido


@pytest.fixture
def carpeta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Una carpeta temporal en la que se trabaja (al acabar se vuelve a la de antes)."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("no se debe pedir nada"))
    return tmp_path


LEER_NOTAS = "_es.leer_archivo('notas.txt').rstrip('\\n')"

# ---------------------------------------------------------------------------
# Leer
# ---------------------------------------------------------------------------

LEER = [
    ("texto vale contenido del archivo notas.txt", "texto = " + LEER_NOTAS),
    ("muestra lo que pone en notas.txt", "print(%s)" % LEER_NOTAS),
    ("frase vale el contenido de ruta", "frase = _es.leer_archivo(ruta).rstrip('\\n')"),
    ("muestra el contenido de notas.txt", "print(%s)" % LEER_NOTAS),
    ("lee el archivo notas.txt", "print(%s)" % LEER_NOTAS),
    ("muestra el archivo notas.txt", "print(%s)" % LEER_NOTAS),
    ("lee notas.txt", LEER_NOTAS),
    ("muestra las líneas de notas.txt", "print(_es.lineas_archivo('notas.txt'))"),
    ("muestra la primera línea de notas.txt", "print(_es.lineas_archivo('notas.txt')[0])"),
    ("muestra la última línea del archivo notas.txt", "print(_es.lineas_archivo('notas.txt')[-1])"),
    ("muestra la línea 3 de notas.txt", "print(_es.lineas_archivo('notas.txt')[2])"),
    ("muestra la línea n del archivo ruta", "print(_es.elemento(_es.lineas_archivo(ruta), n))"),
    ("muestra las primeras 5 líneas de notas.txt", "print(_es.lineas_archivo('notas.txt')[:5])"),
    ("muestra las últimas 2 líneas de notas.txt", "print(_es.lineas_archivo('notas.txt')[-2:])"),
    ("muestra cuántas líneas tiene notas.txt", "print(len(_es.lineas_archivo('notas.txt')))"),
    ("n vale cuántas palabras tiene el archivo notas.txt", "n = len(_es.leer_archivo('notas.txt').split())"),
    ("muestra cuántos caracteres tiene notas.txt", "print(len(%s))" % LEER_NOTAS),
    (
        "muestra la suma de los números de datos.txt",
        "print(sum([_es.numero(x) for x in _es.lineas_archivo('datos.txt') if x.strip()]))",
    ),
    ("lee ~/notas.txt", "_es.leer_archivo(os.path.expanduser('~/notas.txt')).rstrip('\\n')"),
    ("muestra las líneas de fotos/lista.txt", "print(_es.lineas_archivo('fotos/lista.txt'))"),
    ("muestra lo que pone en archivo.tar.gz", "print(_es.leer_archivo('archivo.tar.gz').rstrip('\\n'))"),
    ("muestra las palabras de notas.txt", "print(_es.leer_archivo('notas.txt').split())"),
    ("lista vale las palabras del archivo diario.txt", "lista = _es.leer_archivo('diario.txt').split()"),
    # «lee ...» con una línea de un archivo la enseña (no es pedir algo por teclado).
    ("lee la primera línea de notas.txt", "print(_es.lineas_archivo('notas.txt')[0])"),
    ("lee la línea 2 de salida.txt", "print(_es.lineas_archivo('salida.txt')[1])"),
    ("lee las últimas 3 líneas del archivo notas.txt", "print(_es.lineas_archivo('notas.txt')[-3:])"),
]


@pytest.mark.parametrize("frase, esperado", LEER)
def test_leer(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


RECORRER = [
    ("para cada linea en las líneas del archivo notas.txt", "for linea in _es.lineas_archivo('notas.txt'):\n    pass"),
    (
        "para cada línea en las líneas de notas.txt muestra línea",
        "for linea in _es.lineas_archivo('notas.txt'):\n    print(linea)",
    ),
    (
        "para cada línea del archivo notas.txt muestra línea",
        "for linea in _es.lineas_archivo('notas.txt'):\n    print(linea)",
    ),
    ("para cada línea de notas.txt muestra línea", "for linea in _es.lineas_archivo('notas.txt'):\n    print(linea)"),
    ("lee notas.txt línea a línea", "for linea in _es.lineas_archivo('notas.txt'):\n    pass"),
    ("para cada palabra de notas.txt", "for palabra in _es.leer_archivo('notas.txt').split():\n    pass"),
    ("recorre las palabras de notas.txt", "for palabra in _es.leer_archivo('notas.txt').split():\n    pass"),
    # Una palabra del cuerpo no cambia lo que se recorre.
    ("para cada línea de notas.txt muestra palabra", "for linea in _es.lineas_archivo('notas.txt'):\n    print('palabra')"),
]


@pytest.mark.parametrize("frase, esperado", RECORRER)
def test_recorrer(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Abrir en un bloque
# ---------------------------------------------------------------------------

ABRIR = [
    ("abre notas.txt como f", "with open('notas.txt', encoding='utf-8') as f:\n    pass"),
    ("con el archivo notas.txt abierto como f", "with open('notas.txt', encoding='utf-8') as f:\n    pass"),
    (
        "abre notas.txt como f: muestra lee f",
        "with open('notas.txt', encoding='utf-8') as f:\n    print(f.read().rstrip('\\n'))",
    ),
    (
        "abre notas.txt como f: para cada línea de f muestra línea",
        "with open('notas.txt', encoding='utf-8') as f:\n    for linea in f.read().splitlines():\n        print(linea)",
    ),
    (
        "abre notas.txt como f: muestra la siguiente línea de f",
        "with open('notas.txt', encoding='utf-8') as f:\n    print(f.readline().rstrip('\\n'))",
    ),
    (
        "abre notas.txt como f: muestra lee una línea de f",
        "with open('notas.txt', encoding='utf-8') as f:\n    print(f.readline().rstrip('\\n'))",
    ),
    ("abre el archivo mis notas.txt como f", "with open('mis notas.txt', encoding='utf-8') as f:\n    pass"),
    ('abre "mi archivo.txt" como f', "with open('mi archivo.txt', encoding='utf-8') as f:\n    pass"),
    ("abre notas.txt", "with open('notas.txt', encoding='utf-8') as archivo:\n    pass"),
    ("abre datos.json", "with open('datos.json', encoding='utf-8') as archivo:\n    pass"),
    ("abre datos.json como f", "with open('datos.json', encoding='utf-8') as f:\n    pass"),
]


@pytest.mark.parametrize("frase, esperado", ABRIR)
def test_abrir(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Nombres de archivo hechos de palabras que ya significan algo
# («salida», «copia», «diario», «nada»...)
# ---------------------------------------------------------------------------

NOMBRES_CONOCIDOS = [
    ("abre salida.txt para escribir como f", "with open('salida.txt', 'w', encoding='utf-8') as f:\n    pass"),
    (
        "abre salida.txt para escribir como f: escribe hola en f",
        "with open('salida.txt', 'w', encoding='utf-8') as f:\n    print('hola', file=f)",
    ),
    ("abre diario.txt para añadir como f", "with open('diario.txt', 'a', encoding='utf-8') as f:\n    pass"),
    ("apunta hola a diario.txt", "_es.archivos_anadir('diario.txt', 'hola')"),
    ("copia notas.txt a copia.txt", "shutil.copy('notas.txt', 'copia.txt')"),
    ("muestra las líneas de salida.txt", "print(_es.lineas_archivo('salida.txt'))"),
    ("muestra las líneas de copia.txt", "print(_es.lineas_archivo('copia.txt'))"),
    ("texto vale el contenido de salida.txt", "texto = _es.leer_archivo('salida.txt').rstrip('\\n')"),
    ("muestra lo que pone en nada.txt", "print(_es.leer_archivo('nada.txt').rstrip('\\n'))"),
    ("borra copia.txt", "os.remove('copia.txt')"),
    ("borra salida.txt", "os.remove('salida.txt')"),
    ("borra nada.txt", "os.remove('nada.txt')"),
    ("borra verdadero.txt", "os.remove('verdadero.txt')"),
    ("muestra el fichero salida.txt", "print(_es.leer_archivo('salida.txt').rstrip('\\n'))"),
    ("escribe adiós en salida.txt", "_es.escribir_archivo('salida.txt', 'adiós')"),
    ("n vale el número de líneas del archivo diario.txt", "n = len(_es.lineas_archivo('diario.txt'))"),
    ("muestra cuánto ocupa salida.txt", "print(os.path.getsize('salida.txt'))"),
    ("cambia el nombre de salida.txt a copia.txt", "shutil.move('salida.txt', 'copia.txt')"),
    ("mueve salida.txt a la carpeta fotos", "shutil.move('salida.txt', 'fotos')"),
    ("x vale la extensión de salida.txt", "x = os.path.splitext('salida.txt')[1]"),
    ("muestra la línea 3 de salida.txt", "print(_es.lineas_archivo('salida.txt')[2])"),
    ("muestra las primeras 2 líneas de salida.txt", "print(_es.lineas_archivo('salida.txt')[:2])"),
    (
        "para cada línea en las líneas de copia.txt muestra línea",
        "for linea in _es.lineas_archivo('copia.txt'):\n    print(linea)",
    ),
    ("para cada línea de salida.txt muestra línea", "for linea in _es.lineas_archivo('salida.txt'):\n    print(linea)"),
    ("si existe salida.txt muestra hay", "if os.path.exists('salida.txt'):\n    print('hay')"),
    ("si salida.txt existe muestra hay", "if os.path.exists('salida.txt'):\n    print('hay')"),
    ("si copia.txt no existe", "if not os.path.exists('copia.txt'):\n    pass"),
    ("si salida.txt es un archivo", "if os.path.isfile('salida.txt'):\n    pass"),
    ("si el archivo copia.txt no existe muestra fuera", "if not os.path.exists('copia.txt'):\n    print('fuera')"),
    ("si no existe copia.txt muestra fuera", "if not os.path.exists('copia.txt'):\n    print('fuera')"),
]


@pytest.mark.parametrize("frase, esperado", NOMBRES_CONOCIDOS)
def test_nombres_hechos_de_palabras_conocidas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Escribir, comprobar, copiar, mover, borrar y partes de una ruta
# ---------------------------------------------------------------------------

RUTAS = [
    ("escribe hola en el archivo saludo.txt", "_es.escribir_archivo('saludo.txt', 'hola')"),
    ("guarda palabras en notas.txt", "_es.escribir_archivo('notas.txt', palabras)"),
    ("añade adiós al archivo saludo.txt", "_es.archivos_anadir('saludo.txt', 'adiós')"),
    ("escribe en notas.txt hola", "_es.escribir_archivo('notas.txt', 'hola')"),
    ("escribe x en notas.txt", "_es.escribir_archivo('notas.txt', x)"),
    ("añade una línea con adiós a notas.txt", "_es.archivos_anadir('notas.txt', 'adiós')"),
    ("apunta una línea que diga hola al archivo diario.txt", "_es.archivos_anadir('diario.txt', 'hola')"),
    ("muestra si existe notas.txt", "print(os.path.exists('notas.txt'))"),
    ("existe notas.txt", "os.path.exists('notas.txt')"),
    ("mientras no exista notas.txt", "while not os.path.exists('notas.txt'):\n    pass"),
    ("x vale 5 si existe notas.txt si no 3", "x = 5 if os.path.exists('notas.txt') else 3"),
    ("si la carpeta fotos existe muestra hay", "if os.path.exists('fotos'):\n    print('hay')"),
    ("si existe el archivo notas.txt", "if os.path.exists('notas.txt'):\n    pass"),
    ("si notas.txt no existe", "if not os.path.exists('notas.txt'):\n    pass"),
    ("si notas.txt existe", "if os.path.exists('notas.txt'):\n    pass"),
    ("si notas.txt es un archivo", "if os.path.isfile('notas.txt'):\n    pass"),
    ("si notas.txt no es un archivo", "if not os.path.isfile('notas.txt'):\n    pass"),
    ("si fotos es una carpeta", "if os.path.isdir('fotos'):\n    pass"),
    ("si ruta no es una carpeta", "if not os.path.isdir(ruta):\n    pass"),
    ("si el archivo ruta no existe muestra fuera", "if not os.path.exists(ruta):\n    print('fuera')"),
    ("muestra cuánto ocupa notas.txt", "print(os.path.getsize('notas.txt'))"),
    ("muestra el tamaño del archivo notas.txt", "print(os.path.getsize('notas.txt'))"),
    ("muestra el tamaño de foto.png", "print(os.path.getsize('foto.png'))"),
    ("crea el archivo notas.txt", "pathlib.Path('notas.txt').touch()"),
    ("vacía el archivo notas.txt", "pathlib.Path('notas.txt').write_text('')"),
    ("borra el archivo viejo.txt", "os.remove('viejo.txt')"),
    ("borra viejo.txt", "os.remove('viejo.txt')"),
    ("borra archivo.tar.gz", "os.remove('archivo.tar.gz')"),
    ("borra ~/notas.txt", "os.remove(os.path.expanduser('~/notas.txt'))"),
    ("borra ../x.txt", "os.remove('../x.txt')"),
    ("borra /tmp/x.txt", "os.remove('/tmp/x.txt')"),
    ("copia el archivo notas.txt a la carpeta fotos", "shutil.copy('notas.txt', 'fotos')"),
    ("copia notas.txt a la carpeta personal", "shutil.copy('notas.txt', os.path.expanduser('~'))"),
    ("copia la carpeta fotos a respaldo", "shutil.copytree('fotos', 'respaldo')"),
    ("renombra notas.txt a viejo.txt", "shutil.move('notas.txt', 'viejo.txt')"),
    ("renombra notas.txt a actual", "shutil.move('notas.txt', 'actual')"),
    ("mueve notas.txt a la carpeta fotos", "shutil.move('notas.txt', 'fotos')"),
    ("mueve notas.txt a la carpeta de arriba", "shutil.move('notas.txt', '..')"),
    ("muestra la extensión de ruta", "print(os.path.splitext(ruta)[1])"),
    ("muestra el nombre de ruta sin la carpeta", "print(os.path.basename(ruta))"),
    ("muestra el nombre de ruta sin extensión", "print(os.path.splitext(os.path.basename(ruta))[0])"),
    ("muestra ruta sin extensión", "print(os.path.splitext(ruta)[0])"),
    ("muestra la carpeta de ruta", "print(os.path.dirname(ruta))"),
    ("muestra la ruta de fotos y a.png", "print(os.path.join('fotos', 'a.png'))"),
    ("muestra la ruta completa de notas.txt", "print(os.path.abspath('notas.txt'))"),
]


@pytest.mark.parametrize("frase, esperado", RUTAS)
def test_rutas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Carpetas y sistema
# ---------------------------------------------------------------------------

LIMPIAR = "print('\\x1b[2J\\x1b[H', end='')"

SISTEMA = [
    ("muestra la carpeta actual", "print(os.getcwd())"),
    ("sitio vale la carpeta de trabajo", "sitio = os.getcwd()"),
    ("muestra en qué carpeta estoy", "print(os.getcwd())"),
    ("muestra la carpeta personal", "print(os.path.expanduser('~'))"),
    ("muestra la carpeta temporal", "print(tempfile.gettempdir())"),
    ("muestra los archivos de la carpeta fotos", "print(_es.nombres(os.listdir('fotos')))"),
    ("nombres vale los archivos de fotos", "nombres = _es.nombres(os.listdir('fotos'))"),
    ("muestra los archivos de aquí", "print(_es.nombres(os.listdir()))"),
    ("muestra los archivos de la carpeta actual", "print(_es.nombres(os.listdir()))"),
    ("muestra los archivos de esta carpeta", "print(_es.nombres(os.listdir()))"),
    ("muestra lo que hay en la carpeta fotos", "print(_es.nombres(os.listdir('fotos')))"),
    ("muestra qué hay en la carpeta fotos", "print(_es.nombres(os.listdir('fotos')))"),
    ("muestra el contenido de la carpeta fotos", "print(_es.nombres(os.listdir('fotos')))"),
    ("muestra archivos de fotos", "print(_es.nombres(os.listdir('fotos')))"),
    ("muestra las carpetas de la carpeta actual", "print(_es.nombres(x.name for x in os.scandir() if x.is_dir()))"),
    (
        "muestra los archivos .txt de la carpeta actual",
        "print(_es.nombres(x for x in os.listdir() if x.lower().endswith('.txt')))",
    ),
    ("muestra los archivos de la carpeta copia", "print(_es.nombres(os.listdir('copia')))"),
    (
        "para cada archivo en los archivos de la carpeta fotos muestra archivo",
        "for archivo in _es.nombres(os.listdir('fotos')):\n    print(archivo)",
    ),
    (
        "muestra los archivos .txt de la carpeta notas",
        "print(_es.nombres(x for x in os.listdir('notas') if x.lower().endswith('.txt')))",
    ),
    (
        "fotos vale los archivos con extensión png de la carpeta viaje",
        "fotos = _es.nombres(x for x in os.listdir('viaje') if x.lower().endswith('.png'))",
    ),
    ("muestra las carpetas de fotos", "print(_es.nombres(x.name for x in os.scandir('fotos') if x.is_dir()))"),
    (
        "muestra los archivos de la carpeta fotos y sus subcarpetas",
        "print(_es.nombres(x for x in pathlib.Path('fotos').rglob('*') if x.is_file()))",
    ),
    ("muestra cuántos archivos hay en la carpeta fotos", "print(len(os.listdir('fotos')))"),
    ("lista los archivos de la carpeta fotos", "print(*sorted(os.listdir('fotos')), sep='\\n')"),
    ("lista los archivos", "print(*sorted(os.listdir()), sep='\\n')"),
    ("entra en la carpeta fotos", "os.chdir('fotos')"),
    ("entra en fotos", "os.chdir('fotos')"),
    ("ve a la carpeta fotos", "os.chdir('fotos')"),
    ("cambia a la carpeta fotos", "os.chdir('fotos')"),
    ("ve a la carpeta personal", "os.chdir(os.path.expanduser('~'))"),
    ("entra en la carpeta de arriba", "os.chdir('..')"),
    ("sube una carpeta", "os.chdir('..')"),
    ("vuelve a la carpeta de arriba", "os.chdir('..')"),
    ("sal de la carpeta", "os.chdir('..')"),
    ("crea la carpeta fotos", "os.makedirs('fotos', exist_ok=True)"),
    ("haz una carpeta llamada copias", "os.makedirs('copias', exist_ok=True)"),
    ("crea la carpeta fotos/2024", "os.makedirs('fotos/2024', exist_ok=True)"),
    ("crea la carpeta temporal", "os.makedirs('temporal', exist_ok=True)"),
    ("crea la carpeta datos", "os.makedirs('datos', exist_ok=True)"),
    ("borra la carpeta fotos", "os.rmdir('fotos')"),
    ("elimina la carpeta vacía fotos", "os.rmdir('fotos')"),
    ("muestra la variable de entorno HOME", "print(os.environ.get('HOME', ''))"),
    ("idioma vale la variable de entorno LANG", "idioma = os.environ.get('LANG', '')"),
    ("muestra la variable de entorno nombre", "print(os.environ.get(nombre, ''))"),
    ("pon la variable de entorno MODO a prueba", "os.environ['MODO'] = 'prueba'"),
    ("pon la variable de entorno NIVEL a 3", "os.environ['NIVEL'] = '3'"),
    ("pon la variable de entorno NIVEL a x", "os.environ['NIVEL'] = str(x)"),
    ("entorno vale las variables de entorno", "entorno = dict(os.environ)"),
    ("muestra los argumentos del programa", "print(sys.argv[1:])"),
    ("muestra el primer argumento", "print(sys.argv[1])"),
    ("nombre vale el segundo argumento del programa", "nombre = sys.argv[2]"),
    ("muestra el argumento 3 del programa", "print(sys.argv[3])"),
    ("muestra cuántos argumentos hay", "print(len(sys.argv) - 1)"),
    ("sal del programa", "sys.exit()"),
    ("acaba el programa", "sys.exit()"),
    ("para el programa", "sys.exit()"),
    ("detén el programa", "sys.exit()"),
    ("acaba el programa con error", "sys.exit(1)"),
    ("para el programa con el código 3", "sys.exit(3)"),
    ("muestra el sistema operativo", "print(platform.system())"),
    ("muestra el usuario del sistema", "print(getpass.getuser())"),
    ("muestra el nombre del ordenador", "print(platform.node())"),
    ("muestra la versión de python", "print(platform.python_version())"),
    ("muestra cuántos procesadores tiene el ordenador", "print(os.cpu_count())"),
    ("limpia la terminal", LIMPIAR),
    ("limpia la consola", LIMPIAR),
    ("borra la consola", LIMPIAR),
]


@pytest.mark.parametrize("frase, esperado", SISTEMA)
def test_sistema(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# JSON y CSV
# ---------------------------------------------------------------------------

_JSON = "json.loads(pathlib.Path(%s).read_text(encoding='utf-8'))"
_CSV = "list(csv.reader(io.StringIO(pathlib.Path(%s).read_text(encoding='utf-8'))))"

DATOS = [
    ("datos vale carga datos.json", "datos = " + _JSON % "'datos.json'"),
    ("muestra los datos de config.json", "print(%s)" % (_JSON % "'config.json'")),
    ("datos vale carga el json de ruta", "datos = " + _JSON % "ruta"),
    ("carga datos.json", _JSON % "'datos.json'"),
    ("lee datos.json", _JSON % "'datos.json'"),
    ("carga datos.json en agenda", "agenda = " + _JSON % "'datos.json'"),
    (
        "guarda datos en datos.json",
        "pathlib.Path('datos.json').write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')",
    ),
    (
        "guarda persona como json en ficha.txt",
        "pathlib.Path('ficha.txt').write_text(json.dumps(persona, ensure_ascii=False, indent=2), encoding='utf-8')",
    ),
    ("muestra persona en formato json", "print(json.dumps(persona, ensure_ascii=False))"),
    ("muestra las filas de tabla.csv", "print(%s)" % (_CSV % "'tabla.csv'")),
    ("filas vale carga notas.csv", "filas = " + _CSV % "'notas.csv'"),
    (
        "gente vale los registros de alumnos.csv",
        "gente = list(csv.DictReader(io.StringIO(pathlib.Path('alumnos.csv').read_text(encoding='utf-8'))))",
    ),
    ("lee tabla.csv", _CSV % "'tabla.csv'"),
    ("carga tabla.csv en filas", "filas = " + _CSV % "'tabla.csv'"),
    (
        "para cada fila de tabla.csv muestra fila",
        "for fila in csv.reader(io.StringIO(pathlib.Path('tabla.csv').read_text(encoding='utf-8'))):\n    print(fila)",
    ),
    # «para cada línea» de un CSV: sus líneas de texto.
    ("para cada línea de tabla.csv muestra línea", "for linea in _es.lineas_archivo('tabla.csv'):\n    print(linea)"),
    ("guarda palabras en tabla.csv", "_es.archivos_guardar_csv('tabla.csv', palabras)"),
    ("muestra las líneas de tabla.csv", "print(_es.lineas_archivo('tabla.csv'))"),
    # El nombre entre comillas (con la extensión dentro).
    ('carga "datos.json"', _JSON % "'datos.json'"),
    ('datos vale carga "datos.json"', "datos = " + _JSON % "'datos.json'"),
    ('carga "mis datos.json" en agenda', "agenda = " + _JSON % "'mis datos.json'"),
    ('muestra los datos de "config.json"', "print(%s)" % (_JSON % "'config.json'")),
    (
        'guarda datos en "datos.json"',
        "pathlib.Path('datos.json').write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')",
    ),
    ('muestra las filas de "tabla.csv"', "print(%s)" % (_CSV % "'tabla.csv'")),
    ('carga "tabla.csv" en filas', "filas = " + _CSV % "'tabla.csv'"),
    (
        'para cada fila de "tabla.csv" muestra fila',
        "for fila in csv.reader(io.StringIO(pathlib.Path('tabla.csv').read_text(encoding='utf-8'))):\n    print(fila)",
    ),
    ('guarda palabras en "tabla.csv"', "_es.archivos_guardar_csv('tabla.csv', palabras)"),
    # Entre comillas pero con otra extensión: no es un JSON ni un CSV.
    ('lee "notas.txt"', "_es.leer_archivo('notas.txt').rstrip('\\n')"),
    ('guarda palabras en "notas.txt"', "_es.escribir_archivo('notas.txt', palabras)"),
    ('muestra "datos.json"', "print('datos.json')"),
]


@pytest.mark.parametrize("frase, esperado", DATOS)
def test_json_y_csv(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Lo que no es de archivos no se toca
# ---------------------------------------------------------------------------

AJENAS = [
    ("muestra el tamaño de lista", "print(len(lista))"),
    ("borra x", "del x"),
    ("borra lista", "del lista"),
    ("borra el elemento 2 de lista", "lista.pop(1)"),
    ("quita 3 de lista", "lista.remove(3)"),
    ("añade 5 a lista", "lista.append(5)"),
    ("otra vale copia de lista", "otra = lista.copy()"),
    ("muestra las líneas de texto", "print(texto.splitlines())"),
    ("muestra existe", "print('existe')"),
    ("para cada n en lista", "for n in lista:\n    pass"),
    ("para", "break"),
    ("sube x", "x += 1"),
    ("avanza 10\nlimpia la pantalla", "turtle.forward(10)\nturtle.clear()"),
    ("limpia la pantalla", LIMPIAR),
    ("si x es 5 muestra no existe", "if x == 5:\n    print('no existe')"),
    ("pide el nombre del usuario", "nombre_del_usuario = _es.pedir('Nombre del usuario: ')"),
    ("muestra las palabras de texto", "print(texto.split())"),
    ("lee x", "x = _es.pedir('X: ')"),
    ("lee la edad", "edad = _es.pedir('Edad: ')"),
    ("guarda 5 en x", "x = 5"),
    ("escribe hola", "print('hola')"),
]


@pytest.mark.parametrize("frase, esperado", AJENAS)
def test_frases_que_no_son_de_archivos(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_cargar_un_modulo_sigue_siendo_importarlo() -> None:
    codigo = Traductor(dict(CTX), DICCIONARIO).traducir("carga el módulo math").codigo.strip()
    assert codigo == "import math"


# ---------------------------------------------------------------------------
# De verdad, en una carpeta temporal
# ---------------------------------------------------------------------------


def test_escribir_anadir_y_leer(carpeta: Path) -> None:
    programa = """
escribe hola en salida.txt
apunta adiós a salida.txt
añade otra al archivo salida.txt
muestra lo que pone en salida.txt
muestra cuántas líneas tiene salida.txt
muestra la última línea de salida.txt
muestra cuántos caracteres tiene salida.txt
lee la primera línea de salida.txt
muestra las palabras de salida.txt
"""
    assert correr(programa) == ["hola", "adiós", "otra", "3", "otra", "15", "hola", "['hola', 'adiós', 'otra']"]
    assert (carpeta / "salida.txt").read_text(encoding="utf-8") == "hola\nadiós\notra\n"


def test_el_contenido_no_lleva_el_salto_de_linea_del_final(carpeta: Path) -> None:
    (carpeta / "clave.txt").write_text("secreto\n", encoding="utf-8")
    programa = """
clave vale el contenido de clave.txt
si clave es secreto muestra bien
si no muestra mal
"""
    assert correr(programa) == ["bien"]


def test_anadir_a_un_archivo_que_no_acaba_en_salto_de_linea(carpeta: Path) -> None:
    (carpeta / "diario.txt").write_text("lunes", encoding="utf-8")
    correr("apunta martes a diario.txt")
    assert (carpeta / "diario.txt").read_text(encoding="utf-8") == "lunes\nmartes\n"
    Ayudas().archivos_anadir("diario.txt", ["miércoles", 5])
    assert (carpeta / "diario.txt").read_text(encoding="utf-8") == "lunes\nmartes\nmiércoles\n5\n"


def test_abrir_en_un_bloque(carpeta: Path) -> None:
    programa = """
abre salida.txt para escribir como f
    escribe hola en f
    escribe adiós en f
abre salida.txt para añadir como f: escribe otra en f
abre salida.txt como f
    muestra la siguiente línea de f
    para cada línea de f
        muestra línea
"""
    assert correr(programa) == ["hola", "adiós", "otra"]
    assert (carpeta / "salida.txt").read_text(encoding="utf-8") == "hola\nadiós\notra\n"


def test_copiar_mover_y_borrar(carpeta: Path) -> None:
    (carpeta / "notas.txt").write_text("uno\ndos\n", encoding="utf-8")
    programa = """
copia notas.txt a copia.txt
si existe copia.txt muestra hay copia
renombra copia.txt a diario.txt
si no existe copia.txt muestra ya no
si diario.txt es un archivo muestra sí
crea la carpeta viejos
mueve diario.txt a la carpeta viejos
muestra los archivos de la carpeta viejos
borra viejos/diario.txt
borra la carpeta viejos
si no existe el archivo viejos muestra borrado
"""
    assert correr(programa) == ["hay copia", "ya no", "sí", "diario.txt", "borrado"]
    assert sorted(os.listdir(carpeta)) == ["notas.txt"]
    assert (carpeta / "notas.txt").read_text(encoding="utf-8") == "uno\ndos\n"


def test_borrar_una_carpeta_con_cosas_no_borra_nada(carpeta: Path) -> None:
    (carpeta / "fotos").mkdir()
    (carpeta / "fotos" / "a.png").write_text("x", encoding="utf-8")
    salida = correr("borra la carpeta fotos\nmuestra sigue")
    assert salida and salida[0].startswith("Error")
    assert (carpeta / "fotos" / "a.png").exists()


def test_carpetas(carpeta: Path) -> None:
    programa = """
crea la carpeta fotos/2024
crea la carpeta fotos
entra en la carpeta fotos
crea el archivo a.png
crea el archivo b.txt
muestra los archivos de aquí
lista los archivos
sube una carpeta
muestra las carpetas de fotos
muestra los archivos .png de la carpeta fotos
muestra cuántos archivos hay en la carpeta fotos
muestra los archivos de la carpeta fotos y sus subcarpetas
borra la carpeta fotos/2024
muestra los archivos de la carpeta fotos
"""
    # Los nombres de una carpeta salen uno debajo de otro, como en una terminal.
    assert correr(programa) == [
        "2024",
        "a.png",
        "b.txt",
        "2024",
        "a.png",
        "b.txt",
        "2024",
        "a.png",
        "3",
        os.path.join("fotos", "a.png"),
        os.path.join("fotos", "b.txt"),
        "a.png",
        "b.txt",
    ]
    assert Path.cwd() == carpeta


def test_carpeta_actual(carpeta: Path) -> None:
    (carpeta / "fotos").mkdir()
    salida = correr("entra en la carpeta fotos\nmuestra la carpeta actual\nsal de la carpeta\nmuestra la carpeta actual")
    assert [Path(x).resolve() for x in salida] == [(carpeta / "fotos").resolve(), carpeta.resolve()]


def test_json(carpeta: Path) -> None:
    programa = """
numeros vale [1, 2, 3]
guarda numeros en datos.json
otra vale carga datos.json
muestra la suma de otra
ficha vale {"nombre": "Ana", "ciudad": "Cádiz"}
guarda ficha en ficha.json
carga ficha.json en copia
muestra copia
"""
    assert correr(programa) == ["6", "{'nombre': 'Ana', 'ciudad': 'Cádiz'}"]
    assert json.loads((carpeta / "datos.json").read_text(encoding="utf-8")) == [1, 2, 3]
    assert "Cádiz" in (carpeta / "ficha.json").read_text(encoding="utf-8")


def test_json_y_csv_con_el_nombre_entre_comillas(carpeta: Path) -> None:
    programa = """
guarda [1, 2] en "mis datos.json"
carga "mis datos.json" en otra
muestra otra
guarda [["a", "b"], ["c", "d"]] en "mi tabla.csv"
para cada fila de "mi tabla.csv"
    muestra fila
"""
    assert correr(programa) == ["[1, 2]", "['a', 'b']", "['c', 'd']"]
    assert json.loads((carpeta / "mis datos.json").read_text(encoding="utf-8")) == [1, 2]


def test_csv(carpeta: Path) -> None:
    (carpeta / "tabla.csv").write_text('nombre,edad\nAna,20\n"Pérez, Luis",31\n', encoding="utf-8")
    programa = """
para cada fila de tabla.csv
    muestra fila
gente vale los registros de tabla.csv
muestra el primer elemento de gente
filas vale carga tabla.csv
guarda filas en copia.csv
"""
    assert correr(programa) == [
        "['nombre', 'edad']",
        "['Ana', '20']",
        "['Pérez, Luis', '31']",
        "{'nombre': 'Ana', 'edad': '20'}",
    ]
    assert (carpeta / "copia.csv").read_text(encoding="utf-8") == 'nombre,edad\nAna,20\n"Pérez, Luis",31\n'


def test_guardar_csv_de_diccionarios(carpeta: Path) -> None:
    ayudas = Ayudas()
    ayudas.archivos_guardar_csv("gente.csv", [{"nombre": "Ana", "edad": 20}, {"nombre": "Luis", "ciudad": "Vigo"}])
    filas = (carpeta / "gente.csv").read_text(encoding="utf-8").splitlines()
    assert filas == ["nombre,edad,ciudad", "Ana,20,", "Luis,,Vigo"]
    ayudas.archivos_guardar_csv("valores.csv", [True, None, 2.5])
    assert (carpeta / "valores.csv").read_text(encoding="utf-8").splitlines() == ["verdadero", '""', "2.5"]


def test_salir_del_programa(carpeta: Path) -> None:
    assert correr("muestra hola\nsal del programa\nmuestra adiós") == ["hola"]


def test_variables_de_entorno(carpeta: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRANSPILADOR_PRUEBA", "valor")
    monkeypatch.setenv("TRANSPILADOR_MODO", "antes")
    programa = """
muestra la variable de entorno TRANSPILADOR_PRUEBA
pon la variable de entorno TRANSPILADOR_MODO a prueba
muestra la variable de entorno TRANSPILADOR_MODO
muestra la variable de entorno TRANSPILADOR_NO_EXISTE
"""
    assert correr(programa) == ["valor", "prueba", ""]


def test_limpiar_la_terminal(carpeta: Path) -> None:
    assert correr("limpia la terminal\nmuestra hola") == ["\x1b[2J\x1b[Hhola"]
