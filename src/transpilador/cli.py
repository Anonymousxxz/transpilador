"""Punto de entrada de la línea de comandos: ``transpilador``."""

from __future__ import annotations

import argparse
import os
import re
import sys
from typing import Any, List, Optional

from . import __version__

#: Los avisos de argparse vienen en inglés: estos son los que pueden salir aquí.
_MENSAJES = [
    (re.compile(r"unrecognized arguments: (.*)"), "no conozco estas opciones: {0}"),
    (re.compile(r"argument ([^:]+): expected one argument"), "a {0} le falta lo que va detrás"),
    (re.compile(r"ambiguous option: (\S+) could match (.*)"), "{0} puede ser varias opciones: {1}"),
]


class _Formato(argparse.RawDescriptionHelpFormatter):
    """La ayuda en español: «uso:» en vez de «usage:»."""

    def add_usage(self, usage: Any, actions: Any, groups: Any, prefix: Optional[str] = None) -> None:
        super().add_usage(usage, actions, groups, "uso: " if prefix is None else prefix)


class _Parser(argparse.ArgumentParser):
    """Como ArgumentParser, pero los errores salen en español."""

    def error(self, message: str) -> Any:  # pragma: no cover - argparse sale con exit
        for patron, plantilla in _MENSAJES:
            encontrado = patron.fullmatch(message)
            if encontrado:
                message = plantilla.format(*encontrado.groups())
                break
        self.print_usage(sys.stderr)
        self.exit(2, "%s: %s. Escribe «transpilador --ayuda» para ver las opciones.\n" % (self.prog, message))


def crear_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="transpilador",
        description="Habla con tu terminal en español. Sin argumentos abre la consola interactiva.",
        epilog=(
            "Ejemplos:\n"
            "  transpilador                         abre la consola\n"
            "  transpilador ver archivos            hace lo que dice la frase y termina\n"
            "  transpilador juego.es                ejecuta un programa escrito en español\n"
            "  transpilador -f pasos.txt            hace las frases de un archivo, una por línea"
        ),
        formatter_class=_Formato,
        add_help=False,
    )
    frase = parser.add_argument_group("frase")
    frase.add_argument("frase", nargs=argparse.REMAINDER, help="frase que hacer directamente (opcional)")
    opciones = parser.add_argument_group("opciones")
    opciones.add_argument("-h", "--ayuda", "--help", action="help", help="muestra esta ayuda y termina")
    opciones.add_argument("-c", "--comando", metavar="FRASE", help="hace una sola frase y termina")
    opciones.add_argument("-f", "--archivo", metavar="ARCHIVO", help="hace las frases de un archivo (o un programa .es)")
    opciones.add_argument("--sin-color", action="store_true", help="no usar colores")
    opciones.add_argument("--sin-banner", action="store_true", help="no mostrar el cartel de bienvenida")
    opciones.add_argument(
        "-v", "--version", action="version", version="transpilador %s" % __version__, help="muestra la versión y termina"
    )
    return parser


def _es_programa(argumentos: List[str]) -> bool:
    """``transpilador juego.es``: un solo argumento que es un programa en español."""
    return len(argumentos) == 1 and argumentos[0].lower().endswith(".es") and os.path.isfile(argumentos[0])


def main(argv: Optional[List[str]] = None) -> int:
    args = crear_parser().parse_args(argv)

    if _es_programa(args.frase):
        from .python_es import ejecutar_archivo

        try:
            return ejecutar_archivo(args.frase[0], escribir=lambda texto: print(texto, file=sys.stderr))
        except KeyboardInterrupt:
            print()
            return 130

    from .consola import Consola  # importación tardía: --help y --version van más rápido

    consola = Consola(color=False if args.sin_color else None)
    try:
        if args.comando is not None:
            return consola.ejecutar_una(args.comando)
        if args.archivo:
            return consola.ejecutar_archivo(args.archivo)
        if args.frase:
            return consola.ejecutar_una(" ".join(args.frase))
        return consola.bucle(banner=not args.sin_banner)
    except KeyboardInterrupt:
        print()
        return 130


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
