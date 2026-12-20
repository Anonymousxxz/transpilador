"""Pruebas del tutorial.

Se usa una consola con el ejecutor DE VERDAD dentro de ``tmp_path``. Casi todas
las respuestas son el comando de cada paso (``Paso.bash``, un dato interno que
nunca se enseña: quien ya sabe comandos puede escribirlos) o frases de reglas
de prueba propias, para no depender de las frases en español de las demás
categorías. Una prueba sigue al pie de la letra lo que sugiere el tutorial con
las reglas de verdad.

Lo más importante: el tutorial solo enseña español. Nunca sale el comando ni el
código en que se convierte una frase (ver :func:`codigo_en`).
"""

import io
import os
import re
import shlex
import shutil
import sys
import tempfile

import pytest

import transpilador
from transpilador import tutorial as modulo
from transpilador.consola import Consola
from transpilador.contexto import Contexto
from transpilador.motor import Regla
from transpilador.reglas import todas_las_reglas
from transpilador.tutorial import (
    CONSEJOS_GENERALES,
    PASOS,
    PREFIJO_CARPETA,
    PROGRAMA,
    ejecutar_tutorial,
    partir_comando,
)

from util import consola_de_prueba

N = len(PASOS)
RESPUESTAS_BASH = [paso.bash for paso in PASOS]
FRASES = [paso.frases[0] for paso in PASOS]
# Número de paso (desde 0) según su comando, para no depender del orden.
I = {paso.bash: i for i, paso in enumerate(PASOS)}
PWD, LS, MKDIR, CD, TOUCH = (I[c] for c in ("pwd", "ls", "mkdir proyectos", "cd proyectos", "touch hola.es"))
ECHO, CAT, EJECUTAR = (I[c] for c in ("echo 'muestra hola' > hola.es", "cat hola.es", "transpilador hola.es"))
PY_, SUBIR, RM = (I[c] for c in ("python_muestra hola", "cd ..", "rm -r proyectos"))

#: Comandos y código que el tutorial no puede enseñar nunca. «python_» sí
#: (es como se programa en español) y «Python», el nombre del lenguaje, también.
_CODIGO = re.compile(
    r"(?<![\w-])(?:pwd|ls|dir|mkdir|cd|touch|echo|printf|cat|less|more|head|tail|rm|rmdir|python3"
    r"|bash|sh|sudo|nano|vim?|nvim|transpilador)(?![\w-])"
    r"|print\s*\(|➜|&&|[|`$<>*]|(?<![\w-])--?[A-Za-z]|(?<![.\w])\.\.(?![.\w])|\s=\s"
)


def codigo_en(texto):
    """Los trozos de ``texto`` que son comandos o código (lista vacía si no hay)."""
    return [m.group(0) for m in _CODIGO.finditer(texto)]


REGLAS_DE_PRUEBA = [
    Regla(id="prueba.pwd", patrones=["donde estoy"], comando="pwd", descripcion="Dice dónde estás"),
    Regla(id="prueba.ls", patrones=["ver archivos"], comando="ls", descripcion="Lista lo que hay"),
    Regla(
        id="prueba.mkdir",
        patrones=["crear carpeta {nombre}"],
        comando="mkdir {nombre}",
        descripcion="Crea una carpeta",
        ejemplos=[("crear carpeta fotos", "mkdir fotos")],
    ),
    Regla(id="prueba.cd", patrones=["entrar en {ruta}"], comando="cd {ruta}", descripcion="Entra"),
    Regla(id="prueba.touch", patrones=["crear archivo {nombre}"], comando="touch {nombre}", descripcion="Crea"),
    Regla(
        id="prueba.echo",
        patrones=["escribe {texto} en {archivo}"],
        comando="echo {texto} > {archivo}",
        descripcion="Escribe",
    ),
    Regla(id="prueba.cat", patrones=["ver contenido de {archivo}"], comando="cat {archivo}", descripcion="Muestra"),
    Regla(id="prueba.ejecutar", patrones=["ejecuta {archivo}"], comando="transpilador {archivo}", descripcion="Ejecuta"),
    Regla(id="prueba.subir", patrones=["volver atras"], comando="cd ..", descripcion="Sube"),
    Regla(
        id="prueba.borrar",
        patrones=["borrar <carpeta> {nombre}"],
        comando="rm -r {nombre}",
        descripcion="Borra",
        peligroso=True,
        aviso="Vas a borrar {nombre}",
    ),
]


class Guion:
    """Lo que "teclea" el usuario. Una respuesta puede ser texto, una excepción
    (se lanza) o una función ``f(consola) -> texto`` para mirar cómo están las
    cosas justo antes de contestar."""

    def __init__(self, respuestas):
        self.pendientes = list(respuestas)
        self.preguntas = []  # (prompt, carpeta actual) de cada lectura
        self.consola = None

    def __call__(self, prompt=""):
        self.preguntas.append((prompt, self.consola.ctx.cwd))
        if not self.pendientes:
            raise EOFError
        respuesta = self.pendientes.pop(0)
        if isinstance(respuesta, type) and issubclass(respuesta, BaseException):
            raise respuesta
        if callable(respuesta):
            respuesta = respuesta(self.consola)
        return respuesta


class Alumno(Guion):
    """Escribe siempre la última frase que ha sugerido el tutorial (y «s» al confirmar)."""

    def __call__(self, prompt=""):
        self.preguntas.append((prompt, self.consola.ctx.cwd))
        if len(self.preguntas) > 2 * N:
            raise EOFError  # se ha atascado en algún paso
        if "¿Continuar?" in prompt:
            return "s"
        return re.findall(r"^  Escribe:  (.+)$", texto_de(self.consola), re.MULTILINE)[-1]


FUENTES = os.path.dirname(os.path.dirname(os.path.abspath(transpilador.__file__)))


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    """Carpeta de inicio, carpeta temporal propia y variables de entorno a salvo.

    También deja en el PATH un lanzador de ``transpilador``, como si estuviera
    instalado: así el paso de ejecutar el programa también se puede contestar a
    mano (sin él, la consola no lo tomaría por un comando).
    """
    inicio = tmp_path / "inicio"
    inicio.mkdir()
    temporal = tmp_path / "tmp"
    temporal.mkdir()
    programas = tmp_path / "bin"
    programas.mkdir()
    lanzador = programas / "transpilador"
    lanzador.write_text(
        '#!/bin/sh\nPYTHONPATH=%s exec %s -m transpilador "$@"\n' % (shlex.quote(FUENTES), shlex.quote(sys.executable)),
        encoding="utf-8",
    )
    lanzador.chmod(0o755)
    monkeypatch.setenv("PATH", str(programas) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.chdir(inicio)
    monkeypatch.setattr(tempfile, "tempdir", str(temporal))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PWD", str(inicio))
    monkeypatch.setenv("OLDPWD", str(tmp_path))
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    return inicio, temporal


def crear_consola(inicio, respuestas, reglas=(), guion=Guion):
    """Consola con el ejecutor de verdad y SOLO las reglas que se le pasen.

    Sin las reglas de las demás categorías, las pruebas no cambian aunque
    alguien esté reescribiendo una frase (o la tenga a medias). Los pasos de
    programar usan siempre el Python en español de verdad.
    """
    guion = guion(respuestas)
    ctx = Contexto.para_pruebas(cwd=str(inicio), home=str(inicio.parent))
    consola = Consola(ctx=ctx, entrada=guion, salida=io.StringIO(), color=False)
    consola.reglas = list(reglas)
    guion.consola = consola
    return consola, guion


def texto_de(consola):
    return consola._salida.getvalue()


def restos(temporal):
    return [n for n in os.listdir(str(temporal)) if n.startswith(PREFIJO_CARPETA)]


def misma(a, b):
    return os.path.realpath(str(a)) == os.path.realpath(str(b))


def comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal):
    assert consola.ctx.cwd == str(inicio)
    assert misma(os.getcwd(), inicio)
    assert restos(temporal) == []
    consola.ejecutor.cerrar()


def saltar_hasta(indice):
    return ["saltar"] * indice


def antes_de(respuesta, comprobar):
    """Responde ``respuesta`` después de ``comprobar(consola, carpeta_actual)``."""

    def responder(consola):
        comprobar(consola, os.path.realpath(consola.ctx.cwd))
        return respuesta

    return responder


def comprobaciones_por_paso(temporal, respuestas):
    """Envuelve las respuestas con lo que tiene que haber antes de cada paso."""
    visto = {}

    def al_empezar(consola, cwd):
        assert os.path.dirname(cwd) == os.path.realpath(str(temporal))
        assert os.path.basename(cwd).startswith(PREFIJO_CARPETA)
        assert sorted(os.listdir(cwd)) == ["fotos", "notas.txt"]
        assert misma(os.getcwd(), cwd)
        visto["practicas"] = cwd

    def hay_proyectos(consola, cwd):
        assert cwd == visto["practicas"]
        assert os.path.isdir(os.path.join(cwd, "proyectos"))

    def dentro_de_proyectos(consola, cwd):
        assert cwd == os.path.join(visto["practicas"], "proyectos")
        assert misma(os.getcwd(), cwd)

    def hola_con_programa(consola, cwd):
        with open(os.path.join(cwd, "hola.es"), encoding="utf-8") as archivo:
            assert archivo.read() == PROGRAMA + "\n"

    def de_vuelta(consola, cwd):
        assert cwd == visto["practicas"]
        assert os.path.isdir(os.path.join(cwd, "proyectos"))

    envueltas = list(respuestas)
    for indice, comprobar in ((PWD, al_empezar), (CD, hay_proyectos), (TOUCH, dentro_de_proyectos),
                              (CAT, hola_con_programa), (RM, de_vuelta)):
        envueltas[indice] = antes_de(envueltas[indice], comprobar)
    return envueltas, visto


# ---------------------------------------------------------------------------
# El tutorial entero
# ---------------------------------------------------------------------------


def test_siguiendo_lo_que_sugiere_con_las_reglas_de_verdad(entorno, capfd):
    """Lo que sugiere el tutorial funciona con las frases de verdad, y solo se ve español."""
    inicio, temporal = entorno
    consola, guion = crear_consola(inicio, [], todas_las_reglas(), guion=Alumno)
    assert ejecutar_tutorial(consola) == 0
    texto = texto_de(consola)
    assert texto.count("✔ ¡Bien hecho!") == N, texto
    assert len(guion.preguntas) == N + 1  # una frase por paso y el «s» al borrar
    assert codigo_en(texto) == [], texto
    assert texto.splitlines().count("hola") == 1  # lo que muestra python_muestra hola
    real = capfd.readouterr().out
    assert "fotos" in real and "notas.txt" in real  # ver archivos
    assert PROGRAMA in real.splitlines()  # ver el contenido de hola.es
    assert real.splitlines().count("hola") == 1  # ejecuta hola.es
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_con_frases_en_espanol_y_confirmacion_al_borrar(entorno, capfd):
    inicio, temporal = entorno
    # Al borrar: primero se cancela la confirmación (n) y después se confirma (s).
    respuestas = FRASES[:RM] + [FRASES[RM], "n", FRASES[RM], "s"] + FRASES[RM + 1:]
    consola, guion = crear_consola(inicio, respuestas, REGLAS_DE_PRUEBA)
    assert ejecutar_tutorial(consola) == 0
    texto = texto_de(consola)
    assert "Escribe:  dónde estoy\n" in texto
    assert 'Escribe:  escribe "muestra hola" en hola.es\n' in texto
    assert "Escribe:  python_muestra hola\n" in texto
    assert "Vas a borrar proyectos" in texto
    assert "Cancelado. No se ha hecho nada." in texto
    assert PASOS[RM].pista_fallo in texto
    assert texto.count("✔ ¡Bien hecho!") == N
    assert guion.pendientes == []
    # Ni rastro de los comandos ni del código en que se convierten las frases.
    for prohibido in ("mkdir", "cd ", "rm -r", "python3", "print(", "touch", "➜", "o en bash"):
        assert prohibido not in texto
    assert codigo_en(texto) == []  # y los demás («echo», «cat»...), como palabras sueltas
    for paso in PASOS:
        if not paso.python:
            assert paso.bash not in texto
    assert texto.splitlines().count("hola") == 1  # python_muestra hola: el resultado, no el código
    assert capfd.readouterr().out.splitlines().count("hola") == 1  # ejecuta hola.es
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_tutorial_completo_con_comandos_de_bash(entorno, capfd):
    """Quien ya sabe comandos puede escribirlos; el tutorial no lo dice ni los repite."""
    inicio, temporal = entorno
    respuestas, visto = comprobaciones_por_paso(temporal, RESPUESTAS_BASH)
    consola, guion = crear_consola(inicio, respuestas)
    assert ejecutar_tutorial(consola) == 0
    texto = texto_de(consola)
    assert texto.count("✔ ¡Bien hecho!") == N
    assert "Paso %d de %d" % (N, N) in texto
    resumen = texto.split("¡Tutorial terminado!")[1]
    for paso in PASOS:  # la tabla final: frases en español y para qué sirven
        assert "✔ " + paso.frases[0] in resumen
        assert paso.resumen in resumen
    assert "saltado" not in resumen
    for orden in ("ayuda", "cómo borro una carpeta", "ayuda python", "python_"):
        assert orden in resumen
    assert codigo_en(texto) == []
    assert len(guion.preguntas) == N  # una línea por paso, sin preguntas de más
    prompt = guion.preguntas[0][0]  # el de la consola, con el número de paso delante
    assert prompt.startswith("[1/%d] (es) usuario@equipo:" % N)
    assert prompt.endswith("/%s$ " % os.path.basename(visto["practicas"]))
    real = capfd.readouterr().out
    assert visto["practicas"] in real  # dónde estoy
    assert "fotos" in real and "notas.txt" in real  # ver archivos
    assert PROGRAMA in real.splitlines()  # ver el contenido de hola.es
    assert real.splitlines().count("hola") == 1  # ejecuta hola.es
    assert texto.splitlines().count("hola") == 1  # python_muestra hola
    assert not os.path.exists(visto["practicas"])
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_saltar_todos_los_pasos_deja_cada_paso_preparado(entorno):
    inicio, temporal = entorno
    respuestas, visto = comprobaciones_por_paso(temporal, ["saltar"] * N)
    consola, _ = crear_consola(inicio, respuestas)
    assert ejecutar_tutorial(consola) == 0
    texto = texto_de(consola)
    assert texto.count("Paso saltado.") == N
    assert texto.count("Paso saltado. Lo he hecho yo por ti.\n") == sum(1 for p in PASOS if p.hacer)
    assert codigo_en(texto) == []  # al saltar tampoco se enseña cómo se hacía
    assert "✔ ¡Bien hecho!" not in texto
    resumen = texto.split("¡Tutorial terminado!")[1]
    assert resumen.count("–") >= N and "te los has saltado" in resumen
    assert not os.path.exists(visto["practicas"])
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_desde_la_consola(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, ["salir"])
    assert consola.procesar("tutorial") == 0
    assert "Paso 1 de %d" % N in texto_de(consola)
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


# ---------------------------------------------------------------------------
# Salir antes de tiempo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("palabra", ["salir", "salir del tutorial", "exit", "Adiós", "terminar"])
def test_salir_a_mitad(entorno, palabra):
    inicio, temporal = entorno
    consola, guion = crear_consola(inicio, RESPUESTAS_BASH[:4] + [palabra, "pwd"])
    assert ejecutar_tutorial(consola) == 0
    texto = texto_de(consola)
    assert "Has salido del tutorial" in texto
    assert "Has practicado: %s." % ", ".join("«%s»" % f for f in FRASES[:4]) in texto
    assert "¡Tutorial terminado!" not in texto
    assert guion.pendientes == ["pwd"]  # no se sigue leyendo
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_salir_justo_antes_de_borrar(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, RESPUESTAS_BASH[:RM] + ["salir"])
    assert ejecutar_tutorial(consola) == 0
    lineas = [linea for linea in texto_de(consola).splitlines() if linea.startswith("Has practicado:")]
    assert len(lineas) == 1
    assert lineas[0].endswith(", «%s»." % FRASES[SUBIR])
    assert codigo_en(lineas[0]) == []  # lo practicado, en frases: nunca los comandos
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_ctrl_d_a_mitad(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, RESPUESTAS_BASH[:5])  # luego, EOFError
    assert ejecutar_tutorial(consola) == 0
    assert "Tutorial interrumpido." in texto_de(consola)
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_ctrl_c_a_mitad(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, RESPUESTAS_BASH[:2] + [KeyboardInterrupt])
    assert ejecutar_tutorial(consola) == 0
    assert "Tutorial interrumpido." in texto_de(consola)
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_el_estado_de_la_consola_se_restaura(entorno):
    inicio, temporal = entorno
    consola, guion = crear_consola(inicio, RESPUESTAS_BASH[:4] + ["salir"])
    consola.modo = "python"  # durante el tutorial se trabaja en la terminal normal
    consola.ejecutor.anterior = "/algun/sitio"
    assert ejecutar_tutorial(consola) == 0
    assert texto_de(consola).count("✔ ¡Bien hecho!") == 4
    assert guion.pendientes == []
    assert consola.modo == "python"
    assert consola.ejecutor.anterior == "/algun/sitio"  # «la carpeta anterior» no lleva a la borrada
    assert os.environ["OLDPWD"] == str(inicio.parent)
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_no_se_puede_crear_la_carpeta_de_practicas(entorno, monkeypatch):
    inicio, temporal = entorno

    def falla(*args, **kwargs):
        raise PermissionError(13, "Permiso denegado")

    monkeypatch.setattr(modulo.tempfile, "mkdtemp", falla)
    consola, guion = crear_consola(inicio, ["pwd"])
    consola.modo = "python"
    assert ejecutar_tutorial(consola) == 1
    assert "No puedo crear la carpeta de prácticas: Permiso denegado" in texto_de(consola)
    assert guion.preguntas == []
    assert consola.modo == "python"
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_con_el_ejecutor_falso_no_se_rompe(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    consola, ejecutor, salida = consola_de_prueba(["saltar"] * N)
    consola.reglas = []
    assert consola.procesar("tutorial") == 0
    assert "¡Tutorial terminado!" in salida.getvalue()
    assert ejecutor.comandos == []
    assert consola.ctx.cwd == "/home/usuario"
    assert misma(os.getcwd(), tmp_path)
    assert restos(tmp_path) == []


# ---------------------------------------------------------------------------
# Respuestas equivocadas: pista en español y otra oportunidad, sin hacer nada
# ---------------------------------------------------------------------------


def no_existe(nombre):
    def comprobar(consola, cwd):
        assert not os.path.exists(os.path.join(cwd, nombre))

    return comprobar


def test_comando_equivocado_no_se_ejecuta(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, ["mkdir otra", antes_de("pwd", no_existe("otra")), "salir"])
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert "Eso no es lo que toca ahora." in texto
    assert "Prueba con: dónde estoy" in texto
    assert texto.count("✔ ¡Bien hecho!") == 1
    assert codigo_en(texto) == []  # ni siquiera repite el comando que se ha escrito
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_frase_que_hace_otra_cosa(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, ["ver archivos", "salir"], reglas=REGLAS_DE_PRUEBA)
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert PASOS[PWD].otras["ls"] in texto
    assert "se traduce" not in texto
    assert codigo_en(texto) == []
    assert "✔ ¡Bien hecho!" not in texto
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_consejos_para_otros_comandos(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, ["ls", "sudo pwd", "pdw", "pwd && mkdir otra",
                                         antes_de("salir", no_existe("otra"))])
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert PASOS[PWD].otras["ls"] in texto
    assert CONSEJOS_GENERALES["sudo"] in texto
    assert "No he entendido esa frase." in texto  # una errata: no se sugiere ningún comando
    assert "una sola cosa cada vez" in texto
    assert "(o 'saltar' para pasar al siguiente paso)" in texto  # tras dos fallos
    assert codigo_en(texto) == []
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_sin_reglas_sigue_sugiriendo_la_frase_en_espanol(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, ["dónde estoy", "pwd", "salir"])  # sin reglas
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert "Escribe:  dónde estoy\n" in texto  # nunca el comando, aunque nada lo entienda
    assert "No he entendido esa frase." in texto
    assert texto.count("✔ ¡Bien hecho!") == 1
    assert codigo_en(texto) == []
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_entrar_en_otro_sitio_no_se_acepta(entorno):
    inicio, temporal = entorno

    def sigue_en_practicas(consola, cwd):
        assert os.path.basename(cwd).startswith(PREFIJO_CARPETA)

    respuestas = RESPUESTAS_BASH[:CD] + ["cd /", antes_de("cd ~", sigue_en_practicas),
                                         antes_de("cd proyectos", sigue_en_practicas), "salir"]
    consola, _ = crear_consola(inicio, respuestas)
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert texto.count(PASOS[CD].pista_objetivo) == 2
    assert texto.count("✔ ¡Bien hecho!") == CD + 1
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_volver_a_la_carpeta_anterior(entorno):
    inicio, temporal = entorno
    respuestas = list(RESPUESTAS_BASH)
    respuestas[SUBIR] = "cd -"
    consola, _ = crear_consola(inicio, respuestas)
    assert ejecutar_tutorial(consola) == 0
    assert texto_de(consola).count("✔ ¡Bien hecho!") == N
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_borrar_algo_fuera_de_la_carpeta_de_practicas_no_se_acepta(entorno):
    inicio, temporal = entorno
    importante = inicio / "proyectos"
    importante.mkdir()
    (importante / "importante.txt").write_text("no me borres", encoding="utf-8")
    respuestas = saltar_hasta(RM) + [
        "rm -r %s" % importante,
        "rm -r ~/inicio/proyectos",
        "rm -r proyectos fotos",
        "rm -r proyectos > /dev/null",
        "rmdir proyectos",
        "rm -r proyectos",
    ]
    consola, _ = crear_consola(inicio, respuestas)
    assert ejecutar_tutorial(consola) == 0
    texto = texto_de(consola)
    assert texto.count(PASOS[RM].pista_objetivo) == 4
    assert PASOS[RM].otras["rmdir"] in texto
    assert texto.count("✔ ¡Bien hecho!") == 1
    assert (importante / "importante.txt").read_text(encoding="utf-8") == "no me borres"
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_lo_correcto_que_sale_mal_da_una_pista(entorno):
    inicio, temporal = entorno
    respuestas = saltar_hasta(RM) + ["rm proyectos", "rm -r proyectos"]  # una carpeta no se borra así
    consola, _ = crear_consola(inicio, respuestas)
    assert ejecutar_tutorial(consola) == 0
    texto = texto_de(consola)
    assert PASOS[RM].pista_fallo in texto
    assert texto.count("✔ ¡Bien hecho!") == 1
    assert codigo_en(texto) == []
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_el_archivo_tiene_que_acabar_con_el_programa(entorno):
    inicio, temporal = entorno
    respuestas = saltar_hasta(ECHO) + ["echo hola > hola.es", "echo 'muestra hola' > otro.es",
                                       "echo 'muestra hola' > hola.es", "salir"]
    consola, _ = crear_consola(inicio, respuestas)
    ejecutar_tutorial(consola)
    texto = " ".join(texto_de(consola).split())  # las pistas largas se parten en varias líneas
    assert " ".join(PASOS[ECHO].pista_fallo.split()) in texto
    assert PASOS[ECHO].pista_objetivo in texto
    assert texto.count("✔ ¡Bien hecho!") == 1
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


@pytest.mark.parametrize(
    "contenido, vale",
    [
        (PROGRAMA + "\n", True),
        ("imprime hola\n", True),  # otra forma de decirlo
        ("muestra hola\nmuestra adiós\n", True),
        ("", False),
        ("hola\n", False),  # no muestra nada
        ("x vale 5\n", False),
        ("blabla bla\n", False),  # no se entiende
    ],
)
def test_que_cuenta_como_programa(tmp_path, contenido, vale):
    consola, _, _ = consola_de_prueba()
    tutorial = modulo.Tutorial(consola)
    tutorial.carpeta = str(tmp_path)
    (tmp_path / "proyectos").mkdir()
    (tmp_path / "proyectos" / "hola.es").write_text(contenido, encoding="utf-8")
    assert PASOS[ECHO].comprobar(tutorial) is vale


def test_paso_de_programar(entorno, capfd):
    inicio, temporal = entorno
    respuestas = saltar_hasta(PY_) + [
        "muestra hola",  # sin python_
        "python_",  # sin frase
        "python_x vale 5",  # no muestra nada
        "python_muestra (hola",  # a medias
        "python_repite 3 veces",  # abre un bloque: pediría más líneas
        "python_muestra hola",
        "salir",
    ]
    consola, _ = crear_consola(inicio, respuestas)
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert "empieza la línea con python_" in texto
    assert "justo después de python_" in texto
    assert "Eso no muestra nada" in texto
    assert "Falta cerrar" in texto
    assert "una sola línea" in texto
    assert "x" not in consola.python.ns  # lo que no tocaba no se ha hecho
    assert texto.count("✔ ¡Bien hecho!") == 1
    assert texto.splitlines().count("hola") == 1  # se ve lo que muestra...
    assert "print" not in texto and codigo_en(texto) == []  # ...y nunca el código
    assert capfd.readouterr().out == ""
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_paso_de_programar_entre_parentesis(entorno, capfd):
    """«python_(muestra hola)», como se escribiría con paréntesis, también vale."""
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, saltar_hasta(PY_) + ["python_(muestra hola)", "salir"])
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert texto.count("✔ ¡Bien hecho!") == 1
    assert texto.splitlines().count("hola") == 1
    assert capfd.readouterr().out == ""
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_python_en_un_paso_de_la_terminal(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, ["python_muestra hola", "salir"])
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert "python_ sirve para programar" in texto
    assert "hola" not in texto.splitlines()  # no se ha hecho
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


@pytest.mark.skipif(shutil.which("less") is None, reason="less no está instalado")
def test_visor_avisa_de_como_salir(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, saltar_hasta(CAT) + ["less hola.es", "salir"])
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert "escribe q para salir" in texto
    assert texto.count("✔ ¡Bien hecho!") == 1
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


# ---------------------------------------------------------------------------
# Ayudas dentro del tutorial
# ---------------------------------------------------------------------------


def test_pista_linea_vacia_y_cortesia(entorno):
    inicio, temporal = entorno
    consola, guion = crear_consola(inicio, ["", "pista", "?", "ok", "ayuda", "salir"])
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert texto.count("Escribe:") >= 6
    assert texto.count("dónde estoy") >= 6  # la pista es siempre una frase en español
    assert "También puedes escribir 'saltar'" in texto
    assert "✔ ¡Bien hecho!" not in texto
    assert codigo_en(texto) == []
    assert len(guion.preguntas) == 6
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_la_pista_da_otras_formas_de_decirlo(entorno):
    inicio, temporal = entorno
    consola, _ = crear_consola(inicio, saltar_hasta(PY_) + ["pista", "salir"])
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert "Escribe:  python_muestra hola" in texto
    assert "Otras formas de decirlo: «python_imprime hola», «python_escribe hola»" in texto
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


def test_ordenes_de_la_consola_dentro_del_tutorial(entorno):
    inicio, temporal = entorno
    respuestas = ["tutorial", "historial", "traduce crear carpeta proyectos", "modo experto",
                  "cómo crear carpeta proyectos", antes_de("salir", no_existe("proyectos"))]
    consola, _ = crear_consola(inicio, respuestas, reglas=REGLAS_DE_PRUEBA)
    ejecutar_tutorial(consola)
    texto = texto_de(consola)
    assert "Ya estás en el tutorial" in texto
    assert "Dilo así:" in texto and "crear carpeta fotos" in texto  # «cómo»: frases, sin hacerlo
    assert texto.count("No he entendido esa frase.") == 2  # ya no hay órdenes para ver el código
    assert codigo_en(texto) == []
    comprobar_que_todo_vuelve_a_estar_como_antes(consola, inicio, temporal)


# ---------------------------------------------------------------------------
# Piezas sueltas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "comando, palabras, destinos",
    [
        ("pwd", ["pwd"], []),
        ("echo 'muestra hola' > hola.es", ["echo", "muestra hola"], ["hola.es"]),
        ("echo hola>>notas.txt", ["echo", "hola"], ["notas.txt"]),
        ("rm -r 'mis cosas/'", ["rm", "-r", "mis cosas/"], []),
        ("ls 2>/dev/null", ["ls", "2"], ["/dev/null"]),
    ],
)
def test_partir_comando(comando, palabras, destinos):
    assert partir_comando(comando) == (palabras, destinos)


@pytest.mark.parametrize(
    "comando, motivo",
    [
        ("pwd; ls", "una sola cosa"),
        ("ls && rm -r x", "una sola cosa"),
        ("ls | wc -l", "una sola cosa"),
        ("sleep 5 &", "una sola cosa"),
        ("echo $(rm x)", "una sola cosa"),
        ("echo `rm x`", "una sola cosa"),
        ("echo 'sin cerrar", "comillas"),
        ('echo print("hola") > hola.py', "paréntesis"),
    ],
)
def test_partir_comando_rechaza(comando, motivo):
    with pytest.raises(ValueError, match=motivo) as error:
        partir_comando(comando)
    assert codigo_en(str(error.value)) == []  # el motivo también, en español


def test_pasos_bien_hechos():
    ancho = max(len(frase) for paso in PASOS for frase in paso.frases)
    for paso in PASOS:
        assert paso.titulo and paso.explicacion and paso.frases and paso.exito and paso.resumen, paso.titulo
        if paso.python:
            assert paso.bash.startswith("python_") and all(f.startswith("python_") for f in paso.frases)
        else:
            assert paso.bash.split()[0] in paso.programas, paso.titulo
        if paso.objetivo is not None:
            assert paso.pista_objetivo, paso.titulo
        for frase in paso.frases:
            # La tabla final cabe en una terminal de 80 columnas, se sugiera la frase que se sugiera.
            assert len("  ✔ %s  %s" % (frase.ljust(ancho), paso.resumen)) <= 80, frase


def _textos_del_tutorial():
    for paso in PASOS:
        textos = [paso.titulo, paso.exito, paso.resumen, paso.pista_objetivo, paso.pista_fallo]
        textos += list(paso.explicacion) + list(paso.otras.values()) + list(paso.frases)
        for texto in textos:
            yield paso.titulo, texto
    for clave, texto in CONSEJOS_GENERALES.items():
        yield clave, texto


TEXTOS = list(_textos_del_tutorial())


@pytest.mark.parametrize("donde, texto", TEXTOS, ids=["%s: %s" % (d, t[:30]) for d, t in TEXTOS])
def test_los_textos_del_tutorial_no_ensenan_codigo(donde, texto):
    assert codigo_en(texto) == [], "%s: %r enseña código" % (donde, texto)


def test_el_detector_de_codigo_funciona():
    for texto in ("mkdir proyectos", "cd ..", "rm -r proyectos", "python3 hola.py", 'print("hola")',
                  "echo 'x' > hola.es", "(o en bash: pwd)", "touch hola.es", "➜ ls", "(– = paso saltado)"):
        assert codigo_en(texto), texto
    for texto in ("crear carpeta proyectos", "python_muestra hola", "modo Python", "ayuda python",
                  "~/tmp/transpilador-tutorial-x1_b", "notas.txt", "fotos, programas...", "[s/N]"):
        assert not codigo_en(texto), texto
