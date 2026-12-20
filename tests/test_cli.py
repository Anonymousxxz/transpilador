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
    assert "Programa en español" in texto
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


def test_una_frase_directa(capsys):
    opciones = crear_parser().parse_args(["muestra", "2", "más", "2"])
    assert opciones.frase == ["muestra", "2", "más", "2"]
    assert main(["--sin-color", "muestra", "2", "más", "2"]) == 0
    assert capsys.readouterr().out == "4\n"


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
    assert main(["--sin-color"]) == 0
    assert capsys.readouterr().out == "1\n2\n3\n"


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out.startswith("transpilador ")


def test_solo_un_programa_es_va_directo():
    assert cli._es_programa(["juego.es"])
    assert cli._es_programa(["juego.ES", "Ana"])
    assert not cli._es_programa(["muestra", "juego.es"])
    assert not cli._es_programa([])
