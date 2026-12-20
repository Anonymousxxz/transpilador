import re

import pytest

from transpilador.consola import Consola, SalirConsola, parece_bash
from transpilador.motor import Regla

from util import consola_de_prueba


def test_frase_en_espanol_se_traduce_y_ejecuta():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("ver archivos") == 0
    assert ejecutor.comandos == [("ls", True)]
    assert salida.getvalue() == ""  # solo se ve el resultado, nunca el código


def test_bash_normal_pasa_tal_cual():
    consola, ejecutor, _ = consola_de_prueba()
    consola.procesar("ls -la")
    assert ejecutor.comandos == [("ls -la", False)]


def test_prefijo_bash_fuerza_bash():
    consola, ejecutor, _ = consola_de_prueba()
    consola.procesar("bash_ ver archivos")
    assert ejecutor.comandos == [("ver archivos", False)]


def test_nunca_se_ensena_el_codigo():
    consola, ejecutor, salida = consola_de_prueba()
    for frase in ("ver archivos", "entrar en fotos", "dónde estoy", "ver archivos"):
        assert consola.procesar(frase) == 0
    assert [c for c, _ in ejecutor.comandos] == ["ls", "cd fotos", "pwd", "ls"]
    assert salida.getvalue() == ""


@pytest.mark.parametrize("frase", ["modo experto", "modo aprendiz", "traduce entrar en fotos", "explica ls -la"])
def test_no_hay_ordenes_para_ver_el_codigo(frase):
    consola, ejecutor, salida = consola_de_prueba()
    consola.procesar(frase)
    assert ejecutor.comandos == []
    assert "cd fotos" not in salida.getvalue()
    assert "➜" not in salida.getvalue()


def test_historia_hace_todos_los_pasos():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("crea la carpeta web, entra en ella y crea index.html") == 0
    assert [c for c, _ in ejecutor.comandos] == ["mkdir web", "cd web", "touch index.html"]
    assert salida.getvalue() == ""


def test_historia_se_para_si_un_paso_falla():
    consola, ejecutor, salida = consola_de_prueba()
    ejecutor.codigo = 1
    assert consola.procesar("crea la carpeta web, entra en ella y crea index.html") == 1
    assert [c for c, _ in ejecutor.comandos] == ["mkdir web"]
    texto = salida.getvalue()
    assert "paso 1 de 3" in texto
    assert "«entra en ella»" in texto and "«crea index.html»" in texto
    assert "mkdir" not in texto


def test_historia_se_para_si_dices_que_no():
    consola, ejecutor, salida = consola_de_prueba(["n"])
    assert consola.procesar("crea notas.txt y luego bórralo") == 1
    assert [c for c, _ in ejecutor.comandos] == ["touch notas.txt"]
    assert "paso 2 de 2" in salida.getvalue()


def test_una_lista_no_es_una_historia():
    consola, ejecutor, _ = consola_de_prueba()
    assert consola.procesar("crea las carpetas fotos, música y vídeos") == 0
    assert len(ejecutor.comandos) == 1


def test_no_entendido_sugiere():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("verr archivos") == 127
    assert ejecutor.comandos == []
    assert "ver archivos" in salida.getvalue()


def test_errata_de_comando_bash_sugiere_la_frase_en_espanol():
    consola, _, salida = consola_de_prueba()
    consola.procesar("lss")
    assert "ver archivos" in salida.getvalue()
    assert "bash" not in salida.getvalue()


def test_salir():
    consola, _, _ = consola_de_prueba()
    for palabra in ("salir", "exit", "adiós"):
        with pytest.raises(SalirConsola):
            consola.procesar(palabra)


def test_pregunta_como_no_ejecuta():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("cómo se entra en la carpeta fotos") == 0
    assert ejecutor.comandos == []
    assert "entrar en" in salida.getvalue()  # frases en español para decirlo...
    assert "cd " not in salida.getvalue()  # ...y ni rastro del comando


@pytest.mark.parametrize(
    "pregunta, respuesta",
    [
        # Falta el nombre, así que no se podría hacer, pero sí explicar.
        ("cómo crear una carpeta", "crear carpeta fotos"),
        # Cosas dichas en general: «un programa» es desinstalar, no borrar un archivo.
        ("cómo borro un programa", "Desinstala"),
        ("cómo me muevo a otra carpeta", "entrar en fotos"),
        # Un comando de la terminal: la frase en español que hace lo mismo.
        ("cómo ls", "ver archivos"),
    ],
)
def test_pregunta_como_contesta_con_frases(pregunta, respuesta):
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar(pregunta) == 0
    assert ejecutor.comandos == []
    assert respuesta in salida.getvalue()
    assert not re.search(r"\b(ls|mkdir|cd|apt)\b", salida.getvalue())


def test_pregunta_como_sin_respuesta_propone_frases():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("cómo hago una foto") == 127
    assert ejecutor.comandos == []
    assert "¿Quisiste decir...?" in salida.getvalue()


def test_ayuda_general_y_por_tema():
    consola, _, salida = consola_de_prueba()
    consola.procesar("ayuda")
    assert "navegacion" in salida.getvalue()
    consola.procesar("ayuda navegacion")
    assert "ver archivos" in salida.getvalue()
    consola.procesar("ayuda python")
    assert "python_" in salida.getvalue()


def _consola_con_regla_peligrosa(respuestas):
    consola, ejecutor, salida = consola_de_prueba(respuestas)
    consola.reglas = consola.reglas + [
        Regla(id="prueba.borrar", patrones=["destruir {x}"], comando="rm {x}", descripcion="d", peligroso=True, aviso="Vas a borrar {x}")
    ]
    return consola, ejecutor, salida


def test_peligroso_pide_confirmacion_y_cancela_por_defecto():
    consola, ejecutor, salida = _consola_con_regla_peligrosa([""])
    assert consola.procesar("destruir notas.txt") == 1
    assert ejecutor.comandos == []
    assert "Vas a borrar notas.txt" in salida.getvalue()


def test_peligroso_confirmado():
    consola, ejecutor, _ = _consola_con_regla_peligrosa(["s"])
    consola.procesar("destruir notas.txt")
    assert ejecutor.comandos == [("rm notas.txt", True)]


def test_catastrofico_en_bash_exige_si():
    consola, ejecutor, salida = consola_de_prueba(["s"])
    consola.procesar("rm -rf ~")
    assert ejecutor.comandos == []
    consola2, ejecutor2, _ = consola_de_prueba(["si"])
    consola2.procesar("rm -rf ~")
    assert ejecutor2.comandos == [("rm -rf ~", False)]


def test_python_con_prefijo():
    consola, _, salida = consola_de_prueba()
    assert consola.procesar("python_x vale 5") == 0
    assert consola.procesar("python_muestra x más 1") == 0
    assert salida.getvalue() == "6\n"  # el resultado, sin enseñar el código


def test_python_entre_parentesis():
    """«python_(lo que quieras poner)»: los paréntesis que rodean la orden sobran."""
    consola, _, salida = consola_de_prueba()
    assert consola.procesar("python_(x vale 5)") == 0
    assert consola.procesar("python_(muestra x más 1)") == 0
    assert consola.procesar("python_(muestra (1 más 2) por 3)") == 0  # estos sí cuentan
    assert salida.getvalue() == "6\n9\n"


def test_python_codigo_directo_tambien_vale():
    consola, _, salida = consola_de_prueba()
    consola.procesar("python_print(40 + 2)")
    assert salida.getvalue() == "42\n"


def test_modo_python_y_bloque():
    consola, _, salida = consola_de_prueba(["    muestra i", ""])
    consola.procesar("python_")
    assert consola.modo == "python"
    consola.procesar("para cada i en rango 1 a 3:")
    assert salida.getvalue().split()[-3:] == ["1", "2", "3"]
    consola.procesar("salir")
    assert consola.modo == "bash"


def test_python_error_en_espanol():
    consola, _, salida = consola_de_prueba()
    assert consola.procesar("python_muestra 1 entre 0") == 1
    assert "dividir entre cero" in salida.getvalue()
    assert "ZeroDivisionError" not in salida.getvalue()
    assert "Traceback" not in salida.getvalue()


def test_prompt(monkeypatch):
    monkeypatch.delenv("VIRTUAL_ENV", raising=False)
    consola, _, _ = consola_de_prueba()
    assert consola.prompt() == "(es) usuario@equipo:~$ "
    consola.ctx.cwd = "/home/usuario/fotos"
    assert consola.prompt() == "(es) usuario@equipo:~/fotos$ "
    consola.ctx.cwd = "/etc"
    assert consola.prompt() == "(es) usuario@equipo:/etc$ "
    monkeypatch.setenv("VIRTUAL_ENV", "/home/usuario/proyecto/.venv")
    assert consola.prompt() == "(.venv) (es) usuario@equipo:/etc$ "


@pytest.mark.parametrize("texto", ["ls -la", "cd ..", "./script.sh", "VAR=1 env", "for i in 1 2; do echo $i; done", "echo hola"])
def test_parece_bash(texto):
    assert parece_bash(texto)


@pytest.mark.parametrize("texto", ["ver archivos", "crear carpeta fotos", "dónde estoy"])
def test_no_parece_bash(texto):
    assert not parece_bash(texto)
