"""Pruebas de las reglas de «Comprimir y descomprimir» (reglas/comprimir.py)."""

import pytest

from transpilador.motor import ErrorTraduccion

from util import comando, ctx, es_peligrosa, regla_de


@pytest.mark.parametrize(
    "frase, regla, esperado",
    [
        # zip (por defecto)
        ("comprime fotos", "comprimir.zip", "zip -r fotos.zip fotos"),
        ("comprimir la carpeta fotos/", "comprimir.zip", "zip -r fotos.zip fotos/"),
        ("comprime notas.txt", "comprimir.zip", "zip -r notas.zip notas.txt"),
        ("comprimir a.txt y b.txt", "comprimir.zip", "zip -r comprimido.zip a.txt b.txt"),
        ("comprimir *.txt", "comprimir.zip", "zip -r comprimido.zip *.txt"),
        ("comprimir ~/Documentos", "comprimir.zip", "zip -r Documentos.zip ~/Documentos"),
        ('comprime "mis fotos"', "comprimir.zip", "zip -r 'mis fotos.zip' 'mis fotos'"),
        ("comprime esta carpeta", "comprimir.zip", "zip -r usuario.zip ."),
        ("comprime todo lo de aquí", "comprimir.zip", "zip -r usuario.zip ."),
        ("haz un zip de proyecto", "comprimir.zip", "zip -r proyecto.zip proyecto"),
        ('comprime fotos en zip llamado "mis fotos"', "comprimir.zip", "zip -r 'mis fotos.zip' fotos"),
        ("comprimir fotos en la carpeta backup", "comprimir.zip", "zip -r backup/fotos.zip fotos"),
        ("¿Me comprimes la carpeta web, por favor?", "comprimir.zip", "zip -r web.zip web"),
        ("¿me descomprimes copia.tgz?", "comprimir.descomprimir", "tar -xf copia.tgz"),
        # tar.gz
        ("crea un tar.gz con web", "comprimir.tar_gz", "tar -czvf web.tar.gz web"),
        ("empaqueta web en tgz", "comprimir.tar_gz", "tar -czvf web.tar.gz web"),
        ("comprimir la carpeta actual en tar.gz", "comprimir.tar_gz", "tar -czvf usuario.tar.gz --exclude=usuario.tar.gz ."),
        ("comprime web en tar.gz en la carpeta copias", "comprimir.tar_gz", "tar -czvf copias/web.tar.gz web"),
        # con nombre: el formato sale de la extensión
        ("comprimir fotos en backup", "comprimir.con_nombre", "zip -r backup.zip fotos"),
        ("comprimir fotos como copia.tar.bz2", "comprimir.con_nombre", "tar -cjvf copia.tar.bz2 fotos"),
        ("comprimir fotos en fotos.tar", "comprimir.con_nombre", "tar -cvf fotos.tar fotos"),
        ("crear un comprimido llamado copia.tar.xz con documentos", "comprimir.con_nombre", "tar -cJvf copia.tar.xz documentos"),
        ("comprime fotos en FOTOS.ZIP", "comprimir.con_nombre", "zip -r FOTOS.ZIP fotos"),
        # contraseña y gzip
        ("comprimir fotos con contraseña", "comprimir.zip_contrasena", "zip -er fotos.zip fotos"),
        ("crea un zip con contraseña de secretos", "comprimir.zip_contrasena", "zip -er secretos.zip secretos"),
        ("comprime registro.log con gzip", "comprimir.gzip", "gzip -k registro.log"),
        # descomprimir según la extensión
        ("descomprime fotos.zip aquí", "comprimir.descomprimir", "unzip fotos.zip"),
        ("descomprime fotos.zip en esta carpeta", "comprimir.descomprimir", "unzip fotos.zip"),
        ("descomprime FOTOS.ZIP", "comprimir.descomprimir", "unzip FOTOS.ZIP"),
        ("extrae copia.tgz", "comprimir.descomprimir", "tar -xf copia.tgz"),
        ("descomprimir datos.tar.xz", "comprimir.descomprimir", "tar -xf datos.tar.xz"),
        ("descomprimir copia.tar.bz2", "comprimir.descomprimir", "tar -xf copia.tar.bz2"),
        ("desempaqueta copia.tar", "comprimir.descomprimir", "tar -xf copia.tar"),
        ("descomprimir notas.txt.bz2", "comprimir.descomprimir", "bunzip2 notas.txt.bz2"),
        ("descomprimir datos.xz", "comprimir.descomprimir", "unxz datos.xz"),
        ("saca todo del zip fotos.zip", "comprimir.descomprimir", "unzip fotos.zip"),
        ('descomprime "mis fotos.zip"', "comprimir.descomprimir", "unzip 'mis fotos.zip'"),
        # descomprimir en otra carpeta
        ("descomprimir programa.7z en programa", "comprimir.descomprimir_en", "7z x programa.7z -oprograma"),
        ("descomprimir libro.rar en libros", "comprimir.descomprimir_en", "unrar x libro.rar libros/"),
        ('descomprime "mis fotos.zip" en "fotos nuevas"', "comprimir.descomprimir_en", "unzip 'mis fotos.zip' -d 'fotos nuevas'"),
        ("descomprime web.tar.gz dentro de la carpeta /tmp/web", "comprimir.descomprimir_en", "mkdir -p /tmp/web && tar -xf web.tar.gz -C /tmp/web"),
        ('extrae libro.rar en "mis libros"', "comprimir.descomprimir_en", "unrar x libro.rar 'mis libros'/"),
        # ver lo que hay dentro
        ("ver los archivos de fotos.zip sin descomprimir", "comprimir.listar", "unzip -l fotos.zip"),
        ("lista el contenido del zip fotos.zip", "comprimir.listar", "unzip -l fotos.zip"),
        ("qué hay dentro del zip fotos.zip", "comprimir.listar", "unzip -l fotos.zip"),
        ("qué tiene copia.tar.gz sin abrirlo", "comprimir.listar", "tar -tf copia.tar.gz"),
        ("ver programa.7z sin descomprimir", "comprimir.listar", "7z l programa.7z"),
        ("ver libro.rar sin extraer", "comprimir.listar", "unrar l libro.rar"),
        ("ver notas.txt.gz sin descomprimir", "comprimir.listar", "gzip -l notas.txt.gz"),
    ],
)
def test_frases(frase, regla, esperado):
    assert regla_de(frase) == regla
    assert comando(frase) == esperado


@pytest.mark.parametrize(
    "frase",
    [
        "descomprimir algo.docx",
        "comprimir fotos en fotos.rar",
        "comprimir fotos en fotos.gz",
        "descomprimir notas.txt.gz en otra",
        "ver copia.bz2 sin descomprimir",
        "comprime fotos con el en",  # palabras sueltas: no se ha entendido
    ],
)
def test_errores_con_explicacion(frase):
    with pytest.raises(ErrorTraduccion):
        comando(frase)


def test_extension_suelta_busca_el_unico_comprimido(tmp_path):
    c = ctx(cwd=str(tmp_path))
    with pytest.raises(ErrorTraduccion) as error:
        comando("descomprimir .zip", c)
    assert "No hay ningún archivo .zip" in str(error.value)
    (tmp_path / "fotos.zip").write_bytes(b"PK")
    assert comando("descomprimir .zip", c) == "unzip fotos.zip"
    (tmp_path / "otras.zip").write_bytes(b"PK")
    with pytest.raises(ErrorTraduccion) as error:
        comando("descomprimir .zip", c)
    assert "fotos.zip" in str(error.value) and "otras.zip" in str(error.value)
    (tmp_path / "copia.tar.gz").write_bytes(b"x")
    assert comando("descomprimir .tar.gz", c) == "tar -xf copia.tar.gz"


def test_carpetas_reales(tmp_path):
    (tmp_path / "Descargas").mkdir()
    (tmp_path / "mis.fotos").mkdir()
    c = ctx(cwd=str(tmp_path))
    # "en Descargas" con una carpeta que existe: el zip va dentro
    assert comando("comprimir notas.txt en Descargas", c) == "zip -r Descargas/notas.zip notas.txt"
    # una carpeta con punto en el nombre no pierde el "extensión"
    assert comando("comprime mis.fotos", c) == "zip -r mis.fotos.zip mis.fotos"
    with pytest.raises(ErrorTraduccion):
        comando("comprime mis.fotos con gzip", c)


def test_nada_es_peligroso():
    for frase in ("comprime fotos", "descomprimir fotos.zip", "ver fotos.zip sin descomprimir", "comprime notas.txt con gzip"):
        assert not es_peligrosa(frase)


@pytest.mark.parametrize(
    "frase",
    [
        "ver archivos",
        "ver el contenido de fotos.zip",
        "abrir fotos.zip",
        "borrar fotos.zip",
        "copiar fotos.zip a Descargas",
        "saca la columna 2 de datos.csv",
        "extrae la columna 1 de usuarios.txt separada por dos puntos",
    ],
)
def test_no_roba_frases_de_otras_categorias(frase):
    assert not (regla_de(frase) or "").startswith("comprimir.")
