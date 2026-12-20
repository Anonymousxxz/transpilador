import pytest

from transpilador.normalizar import normalizar, preparar


def test_normalizar_quita_tildes_y_mayusculas():
    assert normalizar("Música ÁÉÍÓÚ Ñandú") == "musica aeiou nandu"


def test_normalizar_conserva_longitud():
    texto = "Canción “con” comillas — y ñ İ"
    assert len(normalizar(texto)) == len(texto)


@pytest.mark.parametrize(
    "entrada, esperado",
    [
        ("ver archivos", "ver archivos"),
        ("¿Dónde estoy?", "Dónde estoy"),
        ("  ver archivos  ", "ver archivos"),
        ("por favor, ver archivos", "ver archivos"),
        ("ver archivos por favor", "ver archivos"),
        ("¿Puedes ver los archivos, por favor?", "ver los archivos"),
        ("oye, quiero ver archivos", "ver archivos"),
        ("entrar en fotos.", "entrar en fotos"),
        ("cd ..", "cd .."),
        ("ir a ~/.config/.", "ir a ~/.config/."),
        ("ver archivos!!", "ver archivos"),
        ("hola", ""),
        ("Holanda", "Holanda"),
    ],
)
def test_preparar(entrada, esperado):
    assert preparar(entrada).original == esperado


def test_preparar_mantiene_alineados_original_y_normalizado():
    texto = preparar("Por favor, entra en «Mis Fotos»")
    assert len(texto.original) == len(texto.normalizado)
    assert texto.original == 'entra en "Mis Fotos"'
    assert texto.normalizado == 'entra en "mis fotos"'
