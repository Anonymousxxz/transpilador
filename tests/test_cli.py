"""La línea de comandos (``transpilador --ayuda``...) habla en español."""

import io

import pytest

from transpilador import cli
from transpilador.cli import crear_parser, main


def test_la_ayuda_esta_en_espanol(capsys):
    with pytest.raises(SystemExit) as salida:
        crear_parser().parse_args(["--ayuda"])
    assert salida.value.code == 0
    texto = capsys.readouterr().out
    assert texto.startswith("uso: transpilador")
    assert "opciones:" in texto
    assert "Fábrica de herramientas" in texto
    assert "--carpeta" in texto and "--sin-prueba" in texto
    for ingles in ("usage", "show this help", "optional arguments", "positional arguments", "options:"):
        assert ingles not in texto


def test_help_tambien_vale(capsys):
    with pytest.raises(SystemExit):
        crear_parser().parse_args(["--help"])
    assert "muestra esta ayuda" in capsys.readouterr().out


@pytest.mark.parametrize(
    "argumentos, mensaje",
    [
        (["--xyz"], "no conozco estas opciones: --xyz"),
        (["-c"], "le falta lo que va detrás"),
    ],
)
def test_los_errores_estan_en_espanol(capsys, argumentos, mensaje):
    with pytest.raises(SystemExit) as salida:
        crear_parser().parse_args(argumentos)
    assert salida.value.code == 2
    error = capsys.readouterr().err
    assert mensaje in error
    assert "transpilador --ayuda" in error
    assert "usage" not in error and "error:" not in error


def test_una_frase_directa_crea_la_herramienta(tmp_path, monkeypatch, capsys):
    """``transpilador organiza mis descargas por tipo``: crea esa herramienta en la carpeta de herramientas."""
    monkeypatch.setattr("sys.stdin", io.StringIO(""))  # sin nadie que conteste: se guarda sin preguntar
    opciones = crear_parser().parse_args(["organiza", "mis", "descargas", "por", "tipo"])
    assert opciones.frase == ["organiza", "mis", "descargas", "por", "tipo"]
    carpeta = tmp_path / "mis herramientas"
    assert main(["--sin-color", "--carpeta", str(carpeta), "organiza", "mis", "descargas", "por", "tipo"]) == 0
    texto = capsys.readouterr().out
    assert "Organizar descargas" in texto and "Guardada en" in texto
    assert sorted(p.name for p in carpeta.iterdir()) == ["organizar_descargas.py"]
    assert "def paso_1" in (carpeta / "organizar_descargas.py").read_text(encoding="utf-8")


def test_una_frase_que_no_se_entiende(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert main(["--sin-color", "--carpeta", str(tmp_path), "haz", "magia"]) == 1
    assert "Prueba a pedirlo así" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []


def test_la_carpeta_de_la_variable_de_entorno(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    monkeypatch.setenv("TRANSPILADOR_HERRAMIENTAS", str(tmp_path / "otra"))
    assert main(["--sin-color", "recuérdame", "beber", "agua", "cada", "hora"]) == 0
    assert [p.name for p in (tmp_path / "otra").iterdir()] == ["recordar_beber_agua.py"]


def test_la_consola_de_la_fabrica_por_la_entrada(tmp_path, monkeypatch, capsys):
    """Sin nada detrás, cada línea que llega es un pedido nuevo (y «salir» termina)."""
    monkeypatch.setattr("sys.stdin", io.StringIO("avísame si la batería baja del 20%\nlista\nsalir\nun reloj\n"))
    assert main(["--sin-color", "--carpeta", str(tmp_path)]) == 0
    texto = capsys.readouterr().out
    assert "Guardada en" in texto and "Tus herramientas" in texto
    assert [p.name for p in tmp_path.iterdir()] == ["vigilar_bateria.py"]


def test_una_frase_con_c(capsys):
    assert main(["--sin-color", "-c", "x vale 20, muestra x por 2"]) == 0
    assert capsys.readouterr().out == "40\n"
    assert main(["--sin-color", "-c", "muestra 1 entre 0"]) == 1
    assert "dividir entre cero" in capsys.readouterr().out


def test_un_programa_con_argumentos(tmp_path, capsys):
    programa = tmp_path / "saluda.es"
    programa.write_text("muestra Hola\nmuestra el primer argumento\n", encoding="utf-8")
    assert main([str(programa), "Ana"]) == 0
    assert capsys.readouterr().out == "Hola\nAna\n"


def test_un_programa_que_no_existe(tmp_path, capsys):
    assert main([str(tmp_path / "no_esta.es")]) == 2
    assert "No puedo abrir" in capsys.readouterr().err


def test_un_programa_que_falla(tmp_path, capsys):
    programa = tmp_path / "mal.es"
    programa.write_text("muestra hola\nmuestra 1 entre 0\n", encoding="utf-8")
    assert main([str(programa)]) == 1
    capturado = capsys.readouterr()
    assert capturado.out == "hola\n"
    assert "línea 2" in capturado.err


def test_un_programa_con_f(tmp_path, capsys):
    programa = tmp_path / "programa.txt"
    programa.write_text("repite 2 veces muestra hola\n", encoding="utf-8")
    assert main(["--sin-color", "-f", str(programa)]) == 0
    assert capsys.readouterr().out == "hola\nhola\n"


def test_un_programa_por_la_entrada(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("x vale 3\npara cada n de 1 a x:\n    muestra n\n"))
    assert main(["--sin-color", "-f", "-"]) == 0
    assert capsys.readouterr().out == "1\n2\n3\n"


def test_la_consola_del_espanol_telegrafico(monkeypatch, capsys):
    """``--consola`` abre la consola de antes (las frases se hacen, no se crean herramientas)."""
    monkeypatch.setattr("sys.stdin", io.StringIO("muestra 6 por 7\n"))
    assert main(["--sin-color", "--consola"]) == 0
    assert capsys.readouterr().out == "42\n"


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out.startswith("transpilador ")


def test_solo_un_programa_es_va_directo():
    assert cli._es_programa(["juego.es"])
    assert cli._es_programa(["juego.ES", "Ana"])
    assert not cli._es_programa(["muestra", "juego.es"])
    assert not cli._es_programa([])
