"""La coma ordena los pasos: cada orden se hace cuando ha terminado la de antes.

«crea carpeta prueba, crea 1.txt» crea primero la carpeta y luego el archivo.
Aquí se prueba dónde se corta una línea en pasos (y cuándo una coma solo
junta cosas), «ella», «ahí» y «él», los bloques entre paréntesis y lo que se
dice cuando un paso falla. Los ejemplos de docs/DICCIONARIO.md se prueban en
test_docs.py.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from test_python_es import traducir
from util import consola_de_prueba, ejecutar

from transpilador.python_es import ErrorEspanol, SesionPython


def _python(frase: str) -> str:
    """El Python de la frase, sin variables de antes (sin las líneas de importar)."""
    return traducir(frase, {})


def _igual(frase: str, esperado: str) -> None:
    obtenido = _python(frase)
    assert ast.dump(ast.parse(obtenido)) == ast.dump(ast.parse(esperado)), obtenido


@pytest.fixture
def carpeta(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


# ---------------------------------------------------------------------------
# Dónde se corta una línea en pasos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("crea carpeta prueba, crea 1.txt", "os.makedirs('prueba', exist_ok=True)\npathlib.Path('1.txt').touch()"),
        ("muestra hola, muestra adiós", "print('hola')\nprint('adiós')"),
        ("muestra hola, luego muestra adiós", "print('hola')\nprint('adiós')"),
        ("muestra hola y después muestra adiós", "print('hola')\nprint('adiós')"),
        ("muestra hola; muestra adiós. muestra fin", "print('hola')\nprint('adiós')\nprint('fin')"),
        ("x vale 2, muestra x", "x = 2\nprint(x)"),
    ],
)
def test_la_coma_separa_pasos(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("muestra 1, 2 y 3", "print(1, 2, 3)"),
        (
            "crea 1.txt, 2.txt y 3.txt",
            "pathlib.Path('1.txt').touch()\npathlib.Path('2.txt').touch()\npathlib.Path('3.txt').touch()",
        ),
        (
            "crea las carpetas a, b y c",
            "os.makedirs('a', exist_ok=True)\nos.makedirs('b', exist_ok=True)\nos.makedirs('c', exist_ok=True)",
        ),
        (
            "crea las carpetas x, y, z",
            "os.makedirs('x', exist_ok=True)\nos.makedirs('y', exist_ok=True)\nos.makedirs('z', exist_ok=True)",
        ),
        ("borra los archivos a.txt y b.txt", "os.remove('a.txt')\nos.remove('b.txt')"),
        ("crea 2024.csv", "pathlib.Path('2024.csv').touch()"),
    ],
)
def test_una_coma_sin_orden_detras_junta_cosas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_el_si_no_es_del_si() -> None:
    _igual(
        "si x mayor que 3, muestra grande, si no, muestra pequeño",
        "if x > 3:\n    print('grande')\nelse:\n    print('pequeño')",
    )


def test_un_paso_que_no_se_entiende_no_se_junta_con_otro() -> None:
    """«mustra hola» no es el nombre de una carpeta más: es un paso que no se entiende."""
    with pytest.raises(ErrorEspanol) as fallo:
        _python("crea carpeta prueba, mustra hola, crea 1.txt")
    assert fallo.value.paso == 2
    assert fallo.value.texto_paso == "mustra hola"
    assert "muestra" in fallo.value.sugerencias


# ---------------------------------------------------------------------------
# «ella», «ahí», «él»: lo de antes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("crea la carpeta prueba, entra en ella", "os.makedirs('prueba', exist_ok=True)\nos.chdir('prueba')"),
        ("crea la carpeta prueba y entra", "os.makedirs('prueba', exist_ok=True)\nos.chdir('prueba')"),
        (
            "crea la carpeta prueba, entra en ella, crea 1.txt",
            "os.makedirs('prueba', exist_ok=True)\nos.chdir('prueba')\npathlib.Path('1.txt').touch()",
        ),
        (
            "crea la carpeta fotos, crea a.jpg ahí",
            "os.makedirs('fotos', exist_ok=True)\npathlib.Path(os.path.join('fotos', 'a.jpg')).touch()",
        ),
        (
            "crea notas.txt, escribe hola en él",
            "pathlib.Path('notas.txt').touch()\n_es.escribir_archivo('notas.txt', 'hola')",
        ),
    ],
)
def test_lo_de_antes(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


@pytest.mark.parametrize(
    "frase",
    [
        "crea 1.txt ahí",
        "entra en ella",
        # al salir de una carpeta, «ahí» ya no se sabe cuál es
        "crea la carpeta prueba, entra en ella, vuelve atrás, crea 1.txt ahí",
        "crea la carpeta prueba, entra en ella, sal de la carpeta, crea 1.txt ahí",
    ],
)
def test_ahi_sin_carpeta_de_antes_dice_lo_que_falta(frase: str) -> None:
    with pytest.raises(ErrorEspanol) as fallo:
        _python(frase)
    assert "No sé qué carpeta es" in " ".join(fallo.value.lineas())


def test_ahi_sin_carpeta_en_la_consola(carpeta: Path) -> None:
    consola, salida = consola_de_prueba()
    assert consola.procesar("crea 1.txt ahí") == 1
    assert salida.getvalue().startswith(
        "No sé qué carpeta es «ahí»: no se ha nombrado ninguna antes en la misma orden (cada línea empieza de cero)."
    )
    assert list(carpeta.iterdir()) == []


def test_en_la_consola_lo_de_antes_no_pasa_a_la_orden_siguiente(carpeta: Path) -> None:
    consola, salida = consola_de_prueba()
    assert consola.procesar("crea la carpeta prueba") == 0
    assert consola.procesar("entra en ella") == 1  # cada línea empieza de cero: ¿qué carpeta?
    assert "cada línea empieza de cero" in salida.getvalue()
    assert consola.procesar("crea la carpeta otra, entra en ella, crea notas.txt, escribe hola en él") == 0
    assert (carpeta / "otra" / "notas.txt").read_text(encoding="utf-8").strip() == "hola"


def test_lo_de_antes_sigue_en_la_linea_siguiente(carpeta: Path) -> None:
    assert ejecutar("crea la carpeta prueba\nentra en ella\ncrea 1.txt\n") == ""
    assert (carpeta / "prueba" / "1.txt").is_file()


# ---------------------------------------------------------------------------
# Dónde, nombres con {n} y recorrer carpetas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("crea 1.txt en la carpeta prueba", "pathlib.Path(os.path.join('prueba', '1.txt')).touch()"),
        ("crea la carpeta fotos en prueba", "os.makedirs(os.path.join('prueba', 'fotos'), exist_ok=True)"),
        (
            "para cada n de 1 a 3, crea el archivo {n}.txt",
            "for n in range(1, 4):\n    pathlib.Path(f'{_es.texto(n)}.txt').touch()",
        ),
        (
            "para cada archivo de la carpeta fotos, muestra archivo",
            "for archivo in _es.archivos_de('fotos'):\n    print(archivo)",
        ),
        (
            "para cada archivo .jpg, mueve archivo a fotos",
            "for archivo in _es.archivos_de(None, '.jpg'):\n    shutil.move(archivo, 'fotos')",
        ),
        ("reemplaza hola por adiós en a.txt", "_es.reemplazar_en_archivo('a.txt', 'hola', 'adiós')"),
    ],
)
def test_donde_y_cuales(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_los_archivos_salen_uno_en_cada_linea(carpeta: Path) -> None:
    assert ejecutar("muestra los archivos\n") == "(ninguno)\n"
    assert ejecutar("crea b.txt, crea a.txt, muestra los archivos\n") == "a.txt\nb.txt\n"


# ---------------------------------------------------------------------------
# Bloques entre paréntesis
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        (
            "x vale 0, bucle (suma 1 a x, para si x vale 3), muestra x",
            "x = 0\nwhile True:\n    x += 1\n    if x == 3:\n        break\nprint(x)",
        ),
        (
            "x vale 0, repite (suma 1 a x) hasta que x valga 3",
            "x = 0\nwhile True:\n    x += 1\n    if x == 3:\n        break",
        ),
        ("bucle (muestra hola) 3 veces", "for vuelta in range(1, 4):\n    print('hola')"),
        ("repite 3 veces (muestra hola), muestra fin", "for vuelta in range(1, 4):\n    print('hola')\nprint('fin')"),
        ("para cada n de 1 a 2 (muestra n), muestra fin", "for n in range(1, 3):\n    print(n)\nprint('fin')"),
        (
            "x vale 0, bucle (suma 1 a x, parar x mayor que 10), muestra x",
            "x = 0\nwhile True:\n    x += 1\n    if x > 10:\n        break\nprint(x)",
        ),
    ],
)
def test_bloques_entre_parentesis(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_sin_parentesis_el_bloque_llega_al_final_de_la_linea() -> None:
    _igual("para cada n de 1 a 2, muestra n, muestra fin", "for n in range(1, 3):\n    print(n)\n    print('fin')")


def test_repite_solo_no_es_un_bucle() -> None:
    assert _python("repite") == "_es.ver(repite)"


def test_parar_fuera_de_un_bucle() -> None:
    """No se llega a hacer nada: ni siquiera el paso 1."""
    assert ejecutar("x vale 3, para si x vale 3\n") == (
        "Error en el paso 2 de 2: «para» o «rompe» solo se pueden usar dentro de un bucle.\n"
        "  » para si x vale 3\n"
        "  (No se ha hecho ningún paso.)\n"
    )
    assert ejecutar("para si x vale 3\n") == "Error: «para» o «rompe» solo se pueden usar dentro de un bucle.\n"


# ---------------------------------------------------------------------------
# Cuando un paso falla al hacerse
# ---------------------------------------------------------------------------


def _salida(texto: str) -> str:
    trozos = []
    SesionPython(escribir=lambda linea: trozos.append(linea + "\n"), salida=trozos.append).ejecutar(texto)
    return "".join(trozos)


def test_dice_que_paso_falla_y_cuales_estan_hechos(carpeta: Path) -> None:
    assert _salida("crea carpeta prueba, entra en noexiste, crea 1.txt") == (
        "Error en el paso 2 de 3: No existe el archivo o carpeta «noexiste».\n"
        "  » entra en noexiste\n"
        "  (El paso 1 ya está hecho; los de después, no.)\n"
    )
    assert sorted(x.name for x in carpeta.iterdir()) == ["prueba"]


@pytest.mark.parametrize(
    "frase, hechos",
    [
        ("entra en noexiste, crea 1.txt", "(No se ha hecho ningún paso.)"),
        ("crea a.txt, crea b.txt, entra en noexiste", "(Los pasos 1 y 2 ya están hechos.)"),
        (
            "crea a.txt, crea b.txt, crea c.txt, entra en noexiste, crea d.txt",
            "(Los pasos del 1 al 3 ya están hechos; los de después, no.)",
        ),
    ],
)
def test_los_pasos_hechos(carpeta: Path, frase: str, hechos: str) -> None:
    assert _salida(frase).splitlines()[-1].strip() == hechos


def test_en_un_programa_dice_la_linea_y_el_paso(carpeta: Path) -> None:
    salida = _salida("muestra hola\ncrea carpeta prueba, entra en noexiste, crea 1.txt\n")
    assert salida.splitlines()[:2] == [
        "hola",
        "Error en la línea 2, paso 2 de 3: No existe el archivo o carpeta «noexiste».",
    ]


def test_una_falta_de_una_letra_en_un_paso_se_corrige_y_se_hacen_todos(carpeta: Path) -> None:
    consola, salida = consola_de_prueba()
    assert consola.procesar("crea carpeta prueba, mustra hola") == 0
    assert salida.getvalue() == "hola\n"
    assert [p.name for p in carpeta.iterdir()] == ["prueba"]


def test_la_consola_corrige_el_paso_que_falla(carpeta: Path) -> None:
    consola, salida = consola_de_prueba()
    assert consola.procesar("crea carpeta prueba, mstra hola") == 1
    assert salida.getvalue() == (
        "No entiendo «mstra» (en el paso 2).\n¿Querías decir «crea carpeta prueba, muestra hola»?\n"
    )
    assert list(carpeta.iterdir()) == []
    assert consola.procesar("sí") == 0  # no es la respuesta a nada: cada línea empieza de cero
    assert list(carpeta.iterdir()) == []
