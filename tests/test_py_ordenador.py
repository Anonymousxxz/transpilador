"""El día a día con el ordenador, en español: buscar, comprimir, descargar, instalar..."""

import os
import subprocess
import zipfile

import pytest

from transpilador.python_es.peligros import peligros

from util import codigo_de, consola_de_prueba, ejecutar


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


# ---------------------------------------------------------------------------
# Crear y buscar
# ---------------------------------------------------------------------------


def test_crear_un_archivo_por_su_nombre(carpeta):
    assert ejecutar("crea index.html") == ""
    assert (carpeta / "index.html").read_text() == ""
    (carpeta / "index.html").write_text("ya tengo cosas")
    ejecutar("crea index.html")
    assert (carpeta / "index.html").read_text() == "ya tengo cosas"  # si existe, no lo toca


@pytest.mark.parametrize(
    "frase",
    [
        "busca hola en notas.txt",
        "busca la palabra hola en notas.txt",
        "busca el texto hola en el archivo notas.txt",
        "busca dónde pone hola en notas.txt",
        "encuentra HOLA en notas.txt",
    ],
)
def test_buscar_un_texto_en_un_archivo(carpeta, frase):
    (carpeta / "notas.txt").write_text("uno\nHola mundo\ntres\nadiós, hola\n", encoding="utf-8")
    assert ejecutar(frase) == "2: Hola mundo\n4: adiós, hola\n"


def test_buscar_lo_que_no_esta(carpeta):
    (carpeta / "notas.txt").write_text("uno\ndos\n", encoding="utf-8")
    assert ejecutar("busca tres en notas.txt") == "«tres» no aparece en notas.txt.\n"
    assert "No existe" in ejecutar("busca tres en nada.txt") or "No encuentro" in ejecutar("busca tres en nada.txt")


def test_buscar_lo_que_vale_una_variable(carpeta):
    (carpeta / "notas.txt").write_text("hola\nadiós\n", encoding="utf-8")
    assert ejecutar("palabra vale adiós\nbusca palabra en notas.txt") == "2: adiós\n"


def test_las_lineas_donde_aparece_un_texto(carpeta):
    (carpeta / "notas.txt").write_text("uno\nhola mundo\ntres\nadiós, hola\n", encoding="utf-8")
    assert ejecutar("muestra las líneas con hola de notas.txt") == "['hola mundo', 'adiós, hola']\n"
    assert ejecutar("encontradas vale las líneas que contienen mundo del archivo notas.txt\nmuestra cuántas hay en encontradas") in (
        "1\n",
    ) or ejecutar("encontradas vale las líneas que contienen mundo del archivo notas.txt\nmuestra la longitud de encontradas") == "1\n"


# ---------------------------------------------------------------------------
# Comprimir y descomprimir
# ---------------------------------------------------------------------------


def test_comprimir_y_descomprimir_una_carpeta(carpeta):
    (carpeta / "fotos" / "playa").mkdir(parents=True)
    (carpeta / "fotos" / "a.txt").write_text("aaa")
    (carpeta / "fotos" / "playa" / "b.txt").write_text("bbb")
    assert ejecutar("comprime la carpeta fotos") == ""
    with zipfile.ZipFile(carpeta / "fotos.zip") as comprimido:
        assert sorted(n for n in comprimido.namelist() if not n.endswith("/")) == ["fotos/a.txt", "fotos/playa/b.txt"]
    assert ejecutar("descomprime fotos.zip en la carpeta copia") == ""
    assert (carpeta / "copia" / "fotos" / "playa" / "b.txt").read_text() == "bbb"


def test_comprimir_con_otro_nombre_y_un_archivo_suelto(carpeta):
    (carpeta / "fotos").mkdir()
    (carpeta / "fotos" / "a.txt").write_text("aaa")
    (carpeta / "notas.txt").write_text("hola")
    ejecutar("comprime la carpeta fotos en viaje.zip")
    ejecutar("comprime notas.txt")
    assert zipfile.ZipFile(carpeta / "viaje.zip").namelist()
    assert zipfile.ZipFile(carpeta / "notas.zip").namelist() == ["notas.txt"]
    (carpeta / "notas.txt").unlink()
    ejecutar("descomprime notas.zip")
    assert (carpeta / "notas.txt").read_text() == "hola"


def test_comprimir_lo_que_no_existe_se_explica(carpeta):
    assert ejecutar("comprime la carpeta inventada") == "Error: No encuentro «inventada».\n"
    assert ejecutar("descomprime inventado.zip") == "Error: No encuentro el archivo «inventado.zip».\n"
    (carpeta / "falso.zip").write_text("esto no es un zip")
    assert "no es un archivo comprimido" in ejecutar("descomprime falso.zip")


# ---------------------------------------------------------------------------
# Borrar una carpeta entera
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "borra la carpeta fotos con todo lo que tiene",
        "borra la carpeta fotos con todo lo que tiene dentro",
        "borra la carpeta fotos entera",
        "elimina la carpeta fotos y todo su contenido",
    ],
)
def test_borrar_una_carpeta_con_lo_que_tiene(carpeta, frase):
    (carpeta / "fotos").mkdir()
    (carpeta / "fotos" / "a.txt").write_text("aaa")
    assert peligros(codigo_de(frase)) == ["borrar la carpeta «fotos» con todo lo que tiene dentro"]
    consola, salida = consola_de_prueba(["no"])
    consola.procesar(frase)
    assert (carpeta / "fotos" / "a.txt").exists()  # dijo que no
    consola, salida = consola_de_prueba(["sí"])
    consola.procesar(frase)
    assert not (carpeta / "fotos").exists()


def test_borrar_la_carpeta_sin_mas_no_borra_lo_de_dentro(carpeta):
    (carpeta / "fotos").mkdir()
    (carpeta / "fotos" / "a.txt").write_text("aaa")
    consola, salida = consola_de_prueba(["sí"])
    consola.procesar("borra la carpeta fotos")
    assert (carpeta / "fotos" / "a.txt").exists()
    assert "Error" in salida.getvalue()


def test_la_carpeta_personal_no_se_borra_entera(carpeta, monkeypatch):
    monkeypatch.setenv("HOME", str(carpeta / "casa"))
    (carpeta / "casa").mkdir()
    texto = ejecutar("borra la carpeta casa entera")
    assert "no la borro" in texto
    assert (carpeta / "casa").exists()


# ---------------------------------------------------------------------------
# El disco, internet y las librerías
# ---------------------------------------------------------------------------


def test_cuanto_espacio_queda(carpeta):
    texto = ejecutar("cuánto espacio queda")
    assert texto.endswith(" libres\n") and texto.split()[1] in ("GB", "MB", "KB", "bytes")
    assert int(ejecutar("muestra el espacio libre del disco entre 1 más 0").split(",")[0].split(".")[0]) > 0
    assert ejecutar("libre vale el espacio libre\nsi libre es mayor que 0 muestra queda sitio") == "queda sitio\n"


def test_descargar(carpeta):
    origen = carpeta / "servidor"
    origen.mkdir()
    (origen / "datos.csv").write_text("a,b\n1,2\n")
    direccion = (origen / "datos.csv").as_uri()
    assert ejecutar("descarga %s" % direccion) == ""
    assert (carpeta / "datos.csv").read_text() == "a,b\n1,2\n"
    assert ejecutar("descarga %s como copia.csv" % direccion) == ""
    assert (carpeta / "copia.csv").read_text() == "a,b\n1,2\n"
    assert ejecutar("texto vale el contenido de la página %s\nmuestra texto" % direccion) == "a,b\n1,2\n\n"
    assert ejecutar("dirección vale %s\ndescarga dirección como otra.csv" % direccion) == ""
    assert (carpeta / "otra.csv").exists()


def test_descargar_lo_que_no_existe_se_explica(carpeta):
    texto = ejecutar("descarga %s" % (carpeta / "no_esta.txt").as_uri())
    assert texto.startswith("Error: No he podido descargar")
    assert "Traceback" not in texto and "urlopen" not in texto


def test_una_direccion_escrita_tal_cual_es_un_texto():
    assert codigo_de("url vale https://ejemplo.com/datos.json?x=1") == "url = 'https://ejemplo.com/datos.json?x=1'"
    assert codigo_de("muestra https://ejemplo.com.") == "print('https://ejemplo.com')"
    assert codigo_de("descarga https://ejemplo.com/a.txt y muestra hecho").splitlines() == [
        "_es.descargar('https://ejemplo.com/a.txt')",
        "print('hecho')",
    ]


def test_instalar_una_libreria(monkeypatch):
    ordenes = []

    def falso(orden, **resto):
        ordenes.append(orden)
        return subprocess.CompletedProcess(orden, 0, b"", b"")

    monkeypatch.setattr(subprocess, "run", falso)
    texto = ejecutar("instala requests")
    assert ordenes and ordenes[0][1:4] == ["-m", "pip", "install"] and ordenes[0][-1] == "requests"
    assert texto == "Instalando requests...\nInstalada: requests. Ya puedes usarla con «importa requests».\n"
    assert codigo_de("instala la librería numpy") == "_es.instalar('numpy')"


def test_instalar_lo_que_no_existe_se_explica(monkeypatch):
    def falso(orden, **resto):
        return subprocess.CompletedProcess(orden, 1, b"ERROR: No matching distribution found for xyzzy", b"")

    monkeypatch.setattr(subprocess, "run", falso)
    texto = ejecutar("instala xyzzy")
    assert "No he podido instalar «xyzzy»" in texto
    assert "ERROR" not in texto and "distribution" not in texto


def test_no_se_instala_cualquier_cosa(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("no debe llamar al instalador"))
    assert "no parece el nombre de una librería" in ejecutar("instala '--index-url=http://malo'")
