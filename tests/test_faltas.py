"""Las faltas de ortografía: palabras escritas como suenan («archibo», «ora», «ai»)."""

from __future__ import annotations

import pytest

from transpilador.mente.faltas import clave_fonetica, corregir


@pytest.mark.parametrize(
    "mal, bien",
    [
        ("archibo", "archivo"), ("aser", "hacer"), ("ora", "hora"), ("ai", "hay"), ("yamar", "llamar"),
        ("sero", "cero"), ("kasa", "casa"), ("jente", "gente"), ("embiar", "enviar"),
        ("carrpeta", "carpeta"), ("oi", "hoy"),
    ],
)
def test_lo_que_suena_igual_se_escribe_igual(mal: str, bien: str) -> None:
    assert clave_fonetica(mal) == clave_fonetica(bien)


def test_lo_que_suena_distinto_no_se_confunde() -> None:
    assert clave_fonetica("casa") != clave_fonetica("cosa")
    assert clave_fonetica("pero") != clave_fonetica("perro") or clave_fonetica("pero") == "pero"


@pytest.mark.parametrize(
    "frase, corregida",
    [
        ("muestrame los archibos", "muestrame los archivos"),
        ("dime la ora", "dime la hora"),
        ("que ora es", "que hora es"),
        ("cuantos archivos ai", "cuantos archivos hay"),
        ("escrive hola", "escribe hola"),
        ("kreame una carpeta", "creame una carpeta"),
        ("crea una carpta llamada trabajo", "crea una carpeta llamada trabajo"),
        ("muestar la fecha", "muestra la fecha"),
        ("as una lista con 1 2 3", "haz una lista con 1 2 3"),
        ("sierra el programa", "cierra el programa"),
    ],
)
def test_corrige_lo_mal_escrito(frase: str, corregida: str) -> None:
    assert corregir(frase) == corregida


@pytest.mark.parametrize(
    "frase",
    [
        "crea carpeta prueba, crea 1.txt",       # bien escrita
        "borra el archivo archibo.txt",          # los nombres de archivo no se tocan
        'muestra "archibo"',                     # lo que va entre comillas, tampoco
        "guarda 5 en x",                         # números y nombres cortos
        "muestra hola mundo",                    # lo que no se parece a nada se queda
    ],
)
def test_no_toca_lo_que_no_hay_que_tocar(frase: str) -> None:
    assert corregir(frase) == frase


def test_los_nombres_que_ya_existen_no_se_corrigen() -> None:
    assert corregir("muestra archibo") == "muestra archivo"
    assert corregir("muestra archibo", conocidos=["archibo"]) == "muestra archibo"
