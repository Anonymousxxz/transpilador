import os

import pytest

from transpilador.contexto import Contexto
from transpilador.ejecutor import Ejecutor, analizar_cd, resolver_sin_distinguir, riesgo_catastrofico


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    (tmp_path / "Documentos").mkdir()
    (tmp_path / "Música").mkdir()
    (tmp_path / "notas.txt").write_text("hola\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    mensajes = []
    ctx = Contexto.para_pruebas(cwd=str(tmp_path), home=str(tmp_path))
    ejecutor = Ejecutor(ctx, escribir=mensajes.append)
    yield ejecutor, ctx, tmp_path, mensajes
    ejecutor.cerrar()


@pytest.mark.parametrize(
    "comando, esperado",
    [
        ("cd", ["cd"]),
        ("cd fotos", ["cd", "fotos"]),
        ('cd "mis fotos"', ["cd", "mis fotos"]),
        ("cd -", ["cd", "-"]),
        ("cd a && ls", None),
        ("cd a; ls", None),
        ("cd $(pwd)", None),
        ("cd -P x", None),
        ("cd a b", None),
        ("ls", None),
        ("cdx", None),
    ],
)
def test_analizar_cd(comando, esperado):
    assert analizar_cd(comando) == esperado


def test_cd_y_volver(entorno):
    ejecutor, ctx, raiz, _ = entorno
    assert ejecutor.ejecutar("cd Documentos") == 0
    assert ctx.cwd == str(raiz / "Documentos")
    assert os.getcwd() == str(raiz / "Documentos")
    assert ejecutor.ejecutar("cd ..") == 0
    assert ctx.cwd == str(raiz)
    assert ejecutor.ejecutar("cd -") == 0
    assert ctx.cwd == str(raiz / "Documentos")
    assert ejecutor.ejecutar("cd") == 0
    assert ctx.cwd == str(raiz)


def test_cd_a_algo_que_no_existe(entorno):
    ejecutor, ctx, raiz, mensajes = entorno
    assert ejecutor.ejecutar("cd Documetos") == 1
    assert ctx.cwd == str(raiz)
    assert any("Documentos" in m for m in mensajes)


def test_cd_a_un_archivo(entorno):
    ejecutor, _, _, mensajes = entorno
    assert ejecutor.ejecutar("cd notas.txt") == 1
    assert any("archivo" in m for m in mensajes)


def test_cd_desde_espanol_corrige_mayusculas_y_tildes(entorno):
    ejecutor, ctx, raiz, mensajes = entorno
    assert ejecutor.ejecutar("cd musica", desde_espanol=True) == 0
    assert ctx.cwd == str(raiz / "Música")
    assert any("Música" in m for m in mensajes)


def test_cd_desde_bash_no_corrige(entorno):
    ejecutor, ctx, raiz, _ = entorno
    assert ejecutor.ejecutar("cd musica", desde_espanol=False) == 1
    assert ctx.cwd == str(raiz)


def test_cd_compuesto_se_recuerda(entorno):
    ejecutor, ctx, raiz, _ = entorno
    assert ejecutor.ejecutar("cd Documentos && true") == 0
    assert ctx.cwd == str(raiz / "Documentos")


def test_variables_exportadas_se_recuerdan(entorno, monkeypatch):
    ejecutor, _, raiz, _ = entorno
    monkeypatch.delenv("TP_PRUEBA", raising=False)
    assert ejecutor.ejecutar("export TP_PRUEBA=hola") == 0
    assert os.environ.get("TP_PRUEBA") == "hola"
    ejecutor.ejecutar('echo "$TP_PRUEBA" > salida.txt')
    assert (raiz / "salida.txt").read_text().strip() == "hola"
    assert ejecutor.ejecutar("unset TP_PRUEBA") == 0
    assert "TP_PRUEBA" not in os.environ


def test_codigo_de_salida(entorno):
    ejecutor, _, _, _ = entorno
    assert ejecutor.ejecutar("true") == 0
    assert ejecutor.ejecutar("exit 3") == 3


def test_se_ejecuta_en_la_carpeta_actual(entorno):
    ejecutor, _, raiz, _ = entorno
    ejecutor.ejecutar("cd Documentos")
    ejecutor.ejecutar("touch creado.txt")
    assert (raiz / "Documentos" / "creado.txt").exists()


def test_resolver_sin_distinguir(tmp_path):
    (tmp_path / "Música").mkdir()
    (tmp_path / "Música" / "Rock").mkdir()
    assert resolver_sin_distinguir(str(tmp_path / "musica" / "rock")) == str(tmp_path / "Música" / "Rock")
    assert resolver_sin_distinguir(str(tmp_path / "nada")) is None


@pytest.mark.parametrize(
    "comando",
    ["rm -rf /", "rm -rf ~", "sudo rm -rf / --no-preserve-root", "rm -fr ~/", "rm -rf *", "mkfs.ext4 /dev/sda1",
     "dd if=/dev/zero of=/dev/sda", ":(){ :|:& };:", "chmod -R 777 /"],
)
def test_catastroficos(comando):
    assert riesgo_catastrofico(comando)


@pytest.mark.parametrize("comando", ["rm notas.txt", "rm -r fotos", "ls /", "dd if=a of=/dev/null", "rm -rf build/"])
def test_no_catastroficos(comando):
    assert riesgo_catastrofico(comando) is None
