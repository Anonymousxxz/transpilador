"""Historias: varias órdenes en una línea, como quien cuenta algo."""

import pytest

from transpilador.historia import partir
from transpilador.reglas import todas_las_reglas

REGLAS = todas_las_reglas()


def frases(texto):
    pasos = partir(texto, REGLAS)
    return [p.frase for p in pasos] if pasos else None


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("crea la carpeta web, entra en ella y crea index.html", ["crea la carpeta web", "entra en web", "crea index.html"]),
        ("crea la carpeta web y entra", ["crea la carpeta web", "entra en web"]),
        ("Crear carpeta web. Entrar. Crear index.html.", ["Crear carpeta web", "Entrar en web", "Crear index.html"]),
        (
            "primero crea la carpeta web, luego entra y después crea index.html",
            ["crea la carpeta web", "entra en web", "crea index.html"],
        ),
        ("crea index.html y ábrelo", ["crea index.html", "abre index.html"]),
        ("renombra a.txt a b.txt y ábrelo", ["renombra a.txt a b.txt", "abre b.txt"]),
        ("copia notas.txt a fotos y entra en ella", ["copia notas.txt a fotos", "entra en fotos"]),
        ("crea la carpeta web y ahí crea index.html", ["crea la carpeta web", "crea index.html en web"]),
        ("crea la carpeta web, crea dentro index.html", ["crea la carpeta web", "crea index.html en web"]),
        ("crea la carpeta web. dentro. crea index.html", ["crea la carpeta web", "entra en web", "crea index.html"]),
        ("busca hola en notas.txt y cuenta las líneas", ["busca hola en notas.txt", "cuenta las líneas de notas.txt"]),
        ("crea script.sh y dale permisos de ejecución", ["crea script.sh", "dale permisos de ejecución a script.sh"]),
        (
            "entra en web, crea index.html, vuelve atrás y bórralo",
            ["entra en web", "crea index.html", "vuelve atrás", "borra web/index.html"],
        ),
        ("comprime fotos y bórrala", ["comprime fotos", "borra fotos"]),
    ],
)
def test_historias(texto, esperado):
    assert frases(texto) == esperado


@pytest.mark.parametrize(
    "texto",
    [
        "ver archivos",
        "crea las carpetas fotos, música y vídeos",  # varios nombres: una sola orden
        "copia a.txt, b.txt y c.txt a fotos",
        "ver archivos y carpetas",
        "escribe 'hola, qué tal y adiós' en notas.txt",  # entre comillas no se corta
        "crea las carpetas 'lee' y 'escribe'",
        "ls; cd fotos",  # comandos de la terminal: no es una historia
        "mueve corre.txt y salta.txt a fotos",
    ],
)
def test_no_son_historias(texto):
    assert partir(texto, REGLAS) is None


def test_cada_paso_dice_su_regla_y_lo_que_se_escribio():
    pasos = partir("crea la carpeta web, entra en ella y crea index.html", REGLAS)
    assert [p.regla for p in pasos] == ["archivos.crear_carpeta", "navegacion.entrar", "archivos.crear_archivo"]
    assert [p.original for p in pasos] == ["crea la carpeta web", "entra en ella", "crea index.html"]


def test_nombres_con_espacios_van_entre_comillas():
    assert frases('crea la carpeta "mis fotos" y entra en ella') == ['crea la carpeta "mis fotos"', 'entra en "mis fotos"']
