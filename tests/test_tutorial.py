"""El tutorial enseña a programar en español, paso a paso."""

import os
import re

import pytest

from transpilador.tutorial import PASOS, PREFIJO_CARPETA, PROGRAMA, Tutorial

from util import consola_de_prueba


def hacer_tutorial(respuestas, tmp_path, pasos=None):
    consola, salida = consola_de_prueba(respuestas)
    tutorial = Tutorial(consola, pasos=pasos, carpeta_base=str(tmp_path))
    codigo = tutorial.ejecutar()
    return tutorial, consola, salida.getvalue(), codigo


def test_el_tutorial_entero_con_las_frases_sugeridas(tmp_path):
    respuestas = [paso.frases[0] for paso in PASOS]
    tutorial, _, texto, codigo = hacer_tutorial(respuestas, tmp_path)
    assert codigo == 0
    assert tutorial.hechos == set(range(1, len(PASOS) + 1))
    assert not tutorial.saltados
    assert "¡Tutorial terminado!" in texto
    assert texto.count("¡Bien hecho!") == len(PASOS)
    assert "Paso %d de %d" % (len(PASOS), len(PASOS)) in texto


@pytest.mark.parametrize("numero", range(len(PASOS)))
def test_todas_las_formas_de_decir_cada_paso_valen(numero, tmp_path):
    """Cada frase de un paso lo supera (después de hacer los pasos anteriores)."""
    anteriores = [paso.frases[0] for paso in PASOS[:numero]]
    for frase in PASOS[numero].frases:
        respuestas = anteriores + [frase, "salir"]
        tutorial, _, texto, _ = hacer_tutorial(respuestas, tmp_path)
        assert numero + 1 in tutorial.hechos, "%s: %s" % (frase, texto[-600:])


def test_se_puede_decir_de_otra_manera(tmp_path):
    respuestas = ["Escribe Buenos días", "muestra 10 menos 3", "guarda 30 en edad", "muestra edad por 2", "salir"]
    tutorial, _, texto, _ = hacer_tutorial(respuestas, tmp_path)
    assert tutorial.hechos == {1, 2, 3, 4}
    assert "Buenos días\n" in texto and "\n7\n" in texto and "\n60\n" in texto


def test_lo_que_no_toca_no_se_hace(tmp_path):
    (tmp_path / "importante.txt").write_text("no me borres")
    respuestas = ["borra el archivo %s" % (tmp_path / "importante.txt"), "edad vale 3", "muestra hola", "salir"]
    tutorial, consola, texto, _ = hacer_tutorial(respuestas, tmp_path)
    assert (tmp_path / "importante.txt").exists()
    assert "En este paso toca mostrar algo" in texto
    assert tutorial.hechos == {1}
    assert "Prueba con: muestra hola" in texto


def test_una_frase_que_no_se_entiende_da_una_pista(tmp_path):
    tutorial, _, texto, _ = hacer_tutorial(["xyzzy plugh", "xyzzy plugh", "salir"], tmp_path)
    assert "No entiendo" in texto
    assert "Prueba con: muestra hola" in texto
    assert "'saltar'" in texto  # al segundo fallo se ofrece saltar
    assert not tutorial.hechos


def test_el_dato_tiene_que_llamarse_como_dice_el_paso(tmp_path):
    respuestas = [PASOS[0].frases[0], PASOS[1].frases[0], "anios vale 15", "edad vale quince años", "edad vale 15", "salir"]
    tutorial, _, texto, _ = hacer_tutorial(respuestas, tmp_path)
    assert "se tiene que llamar «edad»" in texto
    assert "tiene que ser un número" in texto
    assert 3 in tutorial.hechos


def test_pista_saltar_y_salir(tmp_path):
    respuestas = ["pista", "?", "", "saltar", "saltar", "saltar", "muestra edad más 1", "salir"]
    tutorial, _, texto, _ = hacer_tutorial(respuestas, tmp_path)
    assert texto.count("Escribe:  muestra hola") >= 3
    assert "Otras formas de decirlo" in texto
    assert tutorial.saltados == {1, 2, 3}
    assert "Lo he hecho yo por ti" in texto  # «edad» hace falta después
    assert tutorial.hechos == {4}
    assert "Has salido del tutorial" in texto
    assert "Has practicado: «muestra edad más 1»" in texto


def test_un_bloque_en_varias_lineas_tambien_vale(tmp_path):
    anteriores = [paso.frases[0] for paso in PASOS[:5]]
    respuestas = anteriores + ["repite 2 veces:", "    muestra hola", "", "salir"]
    tutorial, _, texto, _ = hacer_tutorial(respuestas, tmp_path)
    assert 6 in tutorial.hechos
    assert texto.count("hola\nhola\n") >= 1


def test_las_preguntas_se_contestan_sin_gastar_el_paso(tmp_path):
    respuestas = ["cómo ordeno una lista", "variables", "tutorial", "muestra hola", "salir"]
    tutorial, _, texto, _ = hacer_tutorial(respuestas, tmp_path)
    assert "ordena numeros" in texto
    assert "Todavía no has guardado nada" in texto
    assert "Ya estás en el tutorial" in texto
    assert tutorial.hechos == {1}


def test_fin_de_la_entrada_interrumpe(tmp_path):
    tutorial, _, texto, codigo = hacer_tutorial(["muestra hola"], tmp_path)
    assert codigo == 0
    assert "Tutorial interrumpido" in texto
    assert tutorial.hechos == {1}


def test_al_terminar_todo_queda_como_antes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba(["muestra hola", "muestra 1 más 1", "edad vale 99", "salir"])
    consola.procesar("edad vale 7")
    Tutorial(consola, carpeta_base=str(tmp_path)).ejecutar()
    assert os.getcwd() == str(tmp_path)
    assert not [n for n in os.listdir(tmp_path) if n.startswith(PREFIJO_CARPETA)]
    antes = len(salida.getvalue())
    consola.procesar("muestra edad")  # la memoria de antes, no la del tutorial
    assert salida.getvalue()[antes:] == "7\n"


def test_la_carpeta_de_practicas_tiene_el_programa(tmp_path):
    vistos = []

    class Espia(Tutorial):
        def _presentar(self):
            vistos.append(sorted(os.listdir(self.carpeta)))
            vistos.append(os.path.samefile(os.getcwd(), self.carpeta))
            super()._presentar()

    consola, _ = consola_de_prueba(["salir"])
    Espia(consola, carpeta_base=str(tmp_path)).ejecutar()
    assert vistos == [[PROGRAMA], True]


def test_desde_la_consola(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    consola, salida = consola_de_prueba(["muestra hola", "salir", "muestra fuera", "salir"])
    assert consola.bucle(banner=False) == 0  # sin «tutorial», no hay tutorial
    consola, salida = consola_de_prueba(["tutorial", "muestra hola", "salir", "muestra fuera", "salir"])
    consola.bucle(banner=False)
    texto = salida.getvalue()
    assert "Tutorial: aprende a programar en español" in texto
    assert texto.rstrip().endswith("fuera\n¡Hasta luego!".rstrip())


def test_el_tutorial_no_ensena_codigo(tmp_path):
    respuestas = [paso.frases[0] for paso in PASOS]
    _, _, texto, _ = hacer_tutorial(respuestas, tmp_path)
    assert not re.search(r"\b(print|def|import|range|len)\b\s*\(|==|_es\.|\bpython_", texto)


def test_si_no_se_puede_crear_la_carpeta_no_empieza(tmp_path):
    consola, salida = consola_de_prueba([])
    tutorial = Tutorial(consola, carpeta_base=str(tmp_path / "no" / "existe"))
    assert tutorial.ejecutar() == 1
    assert "No puedo crear la carpeta de prácticas" in salida.getvalue()
