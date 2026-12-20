"""La línea de comandos (``transpilador --ayuda``...) habla en español."""

import pytest

from transpilador.cli import crear_parser


def test_la_ayuda_esta_en_espanol(capsys):
    with pytest.raises(SystemExit) as salida:
        crear_parser().parse_args(["--ayuda"])
    assert salida.value.code == 0
    texto = capsys.readouterr().out
    assert texto.startswith("uso: transpilador")
    assert "opciones:" in texto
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


def test_una_frase_directa():
    opciones = crear_parser().parse_args(["ver", "archivos"])
    assert opciones.frase == ["ver", "archivos"]
