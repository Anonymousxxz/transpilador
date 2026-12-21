"""Los ejemplos del README tienen que funcionar de verdad."""

import os
import re

import pytest

from util import consola_de_prueba, ejecutar

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _readme() -> str:
    with open(os.path.join(RAIZ, "README.md"), encoding="utf-8") as archivo:
        return archivo.read()


def _filas(marca: str):
    """Las celdas entre comillas invertidas de cada fila de la tabla ``marca``."""
    bloque = _readme().split("<!-- %s" % marca)[1].split("<!-- /%s -->" % marca)[0]
    filas = []
    for linea in bloque.splitlines():
        celdas = re.findall(r"`([^`]*)`", linea)
        if linea.startswith("|") and celdas:
            filas.append(celdas)
    return filas


def test_hay_ejemplos():
    assert len(_filas("ejemplos")) >= 10
    assert len(_filas("frases")) >= 5
    assert len(_filas("pasos")) >= 5


def test_los_ejemplos_del_readme_dan_lo_que_dice(tmp_path, monkeypatch):
    """Cada frase de la tabla, una detrás de otra, enseña justo lo que pone al lado."""
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    for frase, *esperado in _filas("ejemplos"):
        antes = len(salida.getvalue())
        assert consola.procesar(frase) == 0, frase
        assert salida.getvalue()[antes:].splitlines() == esperado, frase


def test_el_programa_para_ir_mas_lejos_da_lo_que_dice():
    bloque = _readme().split("<!-- avanzado")[1].split("<!-- /avanzado -->")[0]
    programa = bloque.split("```text\n")[1].split("```")[0]
    assert ejecutar(programa) == "notable\n"
    assert ejecutar(programa.replace("fibonacci de 6", "fibonacci de 5")) == "aprobado\n"
    assert len(ejecutar(programa + "muestra fibonacci de 300\n").splitlines()[-1]) > 60


def test_la_historia_da_lo_que_dice():
    bloque = _readme().split("<!-- historia")[1].split("<!-- /historia -->")[0]
    programa = bloque.split("```text\n")[1].split("```")[0]
    assert ejecutar(programa) == "Rex juega con Luna\nLuna saluda a Ana\n6\n"


def test_la_agenda_da_lo_que_dice():
    bloque = _readme().split("<!-- agenda")[1].split("<!-- /agenda -->")[0]
    programa = bloque.split("```text\n")[1].split("```")[0]
    assert ejecutar(programa).splitlines() == [
        "Ana: 600 11 22 33",
        "Luis: 600 44 55 66",
        "600 44 55 66",
        "Hasta luego",
        "Hasta luego",
    ]
    assert ejecutar(programa + "muestra la agenda y despídete\n").splitlines()[-3:] == [
        "Ana: 600 11 22 33",
        "Luis: 600 44 55 66",
        "Hasta luego",
    ]


def test_el_programa_en_varios_archivos_da_lo_que_dice(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    bloque = _readme().split("<!-- varios")[1].split("<!-- /varios -->")[0]
    utilidades, principal = [trozo.split("```")[0] for trozo in bloque.split("```text\n")[1:]]
    (tmp_path / "utilidades.es").write_text(utilidades, encoding="utf-8")
    assert ejecutar(principal) == "42\n21\n"
    assert ejecutar("usa utilidades\nmuestra doble de 4") == "8\n"
    assert ejecutar("importa doble de utilidades\nmuestra doble de 5") == "10\n"


def test_las_frases_del_dia_a_dia_funcionan(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "juego.es").write_text("muestra jugando\n", encoding="utf-8")
    consola, salida = consola_de_prueba()
    for (frase, *_resto) in _filas("frases"):
        if frase.startswith("ejecuta"):
            monkeypatch.chdir(tmp_path)
        assert consola.procesar(frase) == 0, "%s: %s" % (frase, salida.getvalue())
    texto = salida.getvalue()
    assert "Error" not in texto and "No entiendo" not in texto
    assert (tmp_path / "proyectos" / "copia.txt").read_text(encoding="utf-8").strip() == "hola"
    assert texto.rstrip().endswith("jugando")


def test_los_pasos_hacen_lo_que_dicen(tmp_path, monkeypatch):
    """La tabla de «Paso a paso», una frase detrás de otra en la misma consola."""
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    for (frase, *_resto) in _filas("pasos"):
        assert consola.procesar(frase) == 0, "%s: %s" % (frase, salida.getvalue())
    assert salida.getvalue() == "fotos/1.txt\nfotos/2.txt\nfotos/3.txt\nfotos/4.txt\n5\n"
    assert sorted(x.name for x in tmp_path.iterdir()) == ["1.txt", "dia1", "dia2", "dia3", "fotos", "prueba"]
    assert sorted(x.name for x in (tmp_path / "fotos").iterdir()) == ["1.txt", "2.txt", "3.txt", "4.txt"]


@pytest.mark.parametrize("despues_de", ["Si un paso falla", "En una sola línea, sin paréntesis"])
def test_las_sesiones_de_los_pasos_son_verdad(tmp_path, monkeypatch, despues_de):
    """Las sesiones de ejemplo de «Paso a paso» y de los bloques: lo que se escribe da lo que se ve."""
    monkeypatch.chdir(tmp_path)
    sesion = _readme().split(despues_de, 1)[1].split("```text", 1)[1].split("```", 1)[0].strip().splitlines()
    consola, salida = consola_de_prueba()
    esperado = []
    for linea in sesion:
        if linea.startswith("(es) ~> "):
            consola.procesar(linea[len("(es) ~> "):])
        else:
            esperado.append(linea)
    assert salida.getvalue().splitlines() == esperado


def test_el_ejemplo_del_principio_es_verdad(tmp_path, monkeypatch):
    """La sesión de ejemplo de arriba del todo: lo que se escribe da lo que se ve."""
    monkeypatch.chdir(tmp_path)
    sesion = _readme().split("```text")[1].split("```")[0].strip().splitlines()
    consola, salida = consola_de_prueba()
    consola.conversa = True  # como cuando se abre el transpilador y se va escribiendo
    esperado = []
    for linea in sesion:
        if linea.startswith("(es) ~> "):
            assert consola.procesar(linea[len("(es) ~> "):]) == 0, linea
        else:
            esperado.append(linea)
    assert salida.getvalue().splitlines() == esperado


def test_el_programa_de_ejemplo_del_readme_es_el_del_archivo():
    # El programa es el bloque que va justo después de nombrar el archivo de ejemplo.
    despues = _readme().split("[ejemplos/adivina.es](ejemplos/adivina.es)", 1)[1]
    programa = despues.split("```text", 1)[1].split("```", 1)[0].strip()
    assert len(programa.splitlines()) > 5
    with open(os.path.join(RAIZ, "ejemplos", "adivina.es"), encoding="utf-8") as archivo:
        assert programa in archivo.read()


@pytest.mark.parametrize("marca", ["ejemplos", "frases", "pasos"])
def test_las_tablas_no_ensenan_codigo(marca):
    """Las tablas solo tienen español: nada de Python ni de órdenes de la terminal."""
    bloque = _readme().split("<!-- %s" % marca)[1].split("<!-- /%s -->" % marca)[0]
    for codigo in (r"\bls\b", r"\bcd\b", r"\bpwd\b", r"\bmkdir\b", r"\bprint\(", r"\bpython3\b", r"\bdef\b", "➜", "=="):
        assert not re.search(codigo, bloque), codigo


def test_el_readme_no_habla_de_bash():
    texto = _readme().lower()
    assert "python_" not in texto
    assert "bash_" not in texto
    assert "diccionario_terminal" not in texto


def test_la_charla_da_lo_que_dice(tmp_path, monkeypatch):
    """La conversación del README, dicha tal cual, contesta justo lo que pone."""
    monkeypatch.chdir(tmp_path)
    bloque = _readme().split("<!-- conversacion")[1].split("<!-- /conversacion -->")[0]
    charla = bloque.split("```text\n")[1].split("```")[0]
    turnos = []
    for linea in charla.splitlines():
        if linea.startswith("(es) ~> "):
            turnos.append((linea[len("(es) ~> "):], []))
        else:
            turnos[-1][1].append(linea)
    assert len(turnos) >= 10
    consola, salida = consola_de_prueba()
    consola.conversa = True  # como en la consola de verdad, donde se está hablando
    for frase, esperado in turnos:
        antes = len(salida.getvalue())
        consola.procesar(frase)
        assert salida.getvalue()[antes:].splitlines() == esperado, frase
    assert (tmp_path / "cuentas.es").read_text(encoding="utf-8").splitlines()[3:] == [
        "x vale 17", "¿x es primo?", "el doble de x", "guarda 34 en total", "muestra total", "lista vale [3, 1, 2]", "ordena lista",
    ]


def _sesion(marca: str):
    """Los turnos de una sesión del README: ``[(frase, [líneas que salen])]``."""
    bloque = _readme().split("<!-- %s" % marca)[1].split("<!-- /%s -->" % marca)[0]
    turnos = []
    for linea in bloque.split("```text\n")[1].split("```")[0].splitlines():
        if linea.startswith("(es) ~> "):
            turnos.append((linea[len("(es) ~> "):], []))
        else:
            turnos[-1][1].append(linea)
    return turnos


def test_la_sesion_de_la_ia_da_lo_que_dice(tmp_path, monkeypatch):
    """Crear programas, entender frases libres y aprender: la sesión del README, dicha tal cual."""
    monkeypatch.chdir(tmp_path)
    turnos = _sesion("ia")
    assert len(turnos) >= 10
    consola, salida = consola_de_prueba()
    consola.conversa = True
    for frase, esperado in turnos:
        antes = len(salida.getvalue())
        consola.procesar(frase)
        assert salida.getvalue()[antes:].splitlines() == esperado, frase
    assert sorted(os.listdir(tmp_path)) == ["ahorcado.py", "carpetas.py", "contar.py", "fotos", "trabajo"]


@pytest.mark.parametrize("frase, archivo", [tuple(fila) for fila in _filas("crear")])
def test_cada_forma_de_pedir_un_programa_crea_su_archivo(frase, archivo, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    assert consola.procesar(frase) == 0, salida.getvalue()
    assert salida.getvalue().startswith("He creado ")
    assert (tmp_path / archivo).is_file()
    compile((tmp_path / archivo).read_text(encoding="utf-8"), archivo, "exec")
