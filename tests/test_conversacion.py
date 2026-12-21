"""Hablar con la consola: contesta siempre algo, cada frase empieza de cero y dice la verdad.

Todo lo que contesta sale de reglas escritas en el propio paquete: ni
internet, ni servicios de nadie. No guarda nada de lo que se le cuenta: solo
queda lo que se crea a propósito (los archivos, la carpeta en la que se está
y las variables).
"""

from __future__ import annotations

import io
import os
import random
import re
import socket
from typing import List, Optional, Tuple

import pytest

from transpilador.consola import Consola, SalirConsola
from transpilador.conversacion import Conversacion, es_pregunta, llano

NO_GUARDO = "No guardo nada de lo que me dices: cada frase empieza de cero.\n"
DE_CERO = "Cada frase empieza de cero: no me acuerdo de lo anterior"


def hablar(respuestas: Optional[List[str]] = None, conversa: bool = True) -> Tuple[Consola, io.StringIO]:
    """Una consola con la que se está hablando (como en el bucle), con la entrada y la salida en memoria."""
    pendientes = list(respuestas or [])

    def entrada(_prompt: str = "") -> str:
        if not pendientes:
            raise EOFError
        return pendientes.pop(0)

    salida = io.StringIO()
    consola = Consola(entrada=entrada, salida=salida, color=False)
    consola.conversa = conversa
    return consola, salida


def decir(consola: Consola, salida: io.StringIO, frase: str) -> str:
    """Lo que contesta la consola a una frase."""
    salida.seek(0)
    salida.truncate()
    consola.procesar(frase)
    return salida.getvalue()


def charla(*frases: str, **opciones) -> List[str]:
    """Lo que se contesta a cada frase, dichas una detrás de otra a la misma consola."""
    consola, salida = hablar(**opciones)
    return [decir(consola, salida, frase) for frase in frases]


# ---------------------------------------------------------------------------
# Hablar por hablar
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "hola", "¡Hola!", "buenas", "buenos días", "buenas tardes", "hola transpilador", "¿qué tal?", "¿cómo estás?",
        "gracias", "muchas gracias", "vale", "ok", "de acuerdo", "perfecto", "genial", "¿quién eres?", "¿qué eres?",
        "¿cómo te llamas?", "¿eres una IA?", "¿eres un robot?", "¿eres humano?", "¿quién te ha hecho?", "¿cómo funcionas?",
        "¿cuántos años tienes?", "¿dónde vives?", "¿usas internet?", "¿necesitas internet?", "¿tienes sentimientos?",
        "te quiero", "eres genial", "buen trabajo", "eres tonto", "no sirves para nada", "lo siento", "perdón",
        "jajaja", "cuéntame un chiste", "un chiste", "¿qué puedes hacer?", "¿para qué sirves?", "no entiendo",
        "no sé qué hacer", "estoy aburrido", "estoy triste", "sí", "no", "nada", "¿qué es un bucle?",
        "¿qué es una variable?", "¿para qué sirve una función?", "¿qué es programar?", "¿me espías?", "me llamo Ana",
    ],
)
def test_a_todo_esto_contesta_algo_y_no_es_un_error(frase):
    consola, salida = hablar()
    assert consola.procesar(frase) == 0
    texto = salida.getvalue()
    assert texto.strip()
    assert "No entiendo" not in texto and "Error" not in texto and "no existe" not in texto


def test_el_saludo_ensena_por_donde_empezar_y_es_siempre_el_mismo():
    primero, segundo = charla("hola", "hola")
    assert "muestra hola" in primero and "ayuda" in primero
    assert segundo == primero  # no se acuerda de haber saludado ya


def test_devuelve_el_saludo_que_se_le_da():
    assert charla("buenos días")[0].startswith("¡Buenos días!")
    assert charla("buenas noches")[0].startswith("¡Buenas noches!")


def test_dice_la_verdad_sobre_lo_que_es():
    quien, ia, humano, internet = charla("¿quién eres?", "¿eres una inteligencia artificial?", "¿eres una persona?", "¿usas internet?")
    assert "un programa" in quien and "No soy una persona" in quien
    assert "sin internet" in quien and "reglas" in quien
    assert "Cada frase la entiendo sola" in quien
    assert "inteligencia artificial propia" in ia and "No soy un modelo de lenguaje" in ia
    assert "créame un programa" in ia and "no me acuerdo de las anteriores" in ia
    assert humano.startswith("No, soy un programa")
    assert "No dependo de internet ni de ningún servicio" in internet


def test_los_chistes_salen_al_azar():
    consola, salida = hablar()
    random.seed(3)
    chistes = {decir(consola, salida, "cuéntame un chiste") for _ in range(30)}
    assert len(chistes) > 1


def test_otro_no_es_un_chiste_ni_nada():
    consola, salida = hablar()
    consola.procesar("cuéntame un chiste")
    assert consola.procesar("otro") == 1  # no sigue con lo de antes


def test_explica_palabras_de_programar():
    bucle, funcion, lista = charla("¿qué es un bucle?", "explícame qué es una función", "¿qué significa lista?")
    assert bucle.startswith("Un bucle repite")
    assert "repite 3 veces" in bucle  # con una frase para probarlo
    assert funcion.startswith("Una función es un trozo de programa")
    assert lista.startswith("Una lista guarda varias cosas")


def test_si_la_palabra_es_algo_suyo_contesta_el_programa():
    consola, salida = hablar()
    consola.procesar("lista vale [1, 2]")
    assert decir(consola, salida, "¿qué es lista?") == "[1, 2]\n"  # lo que hay en su lista, no qué es una lista
    consola.procesar("hola vale 5")
    assert decir(consola, salida, "hola") == "5\n"


def test_guardar_algo_que_se_llama_como_un_saludo_sigue_siendo_guardar():
    consola, salida = hablar()
    assert decir(consola, salida, "gracias vale 7") == "Guardado: gracias vale 7.\n"
    assert decir(consola, salida, "muestra gracias más 1") == "8\n"


def test_despedirse_cierra():
    for frase in ("adiós", "hasta luego", "hasta mañana", "nos vemos", "me voy"):
        consola, _ = hablar()
        with pytest.raises(SalirConsola):
            consola.procesar(frase)


def test_al_despedirse_no_se_acuerda_del_nombre():
    consola, salida = hablar(["me llamo Ana", "salir"])
    consola.bucle(banner=False)
    assert salida.getvalue().endswith("¡Hasta luego!\n")


def test_si_y_no_sueltos_no_son_errores():
    si, no = charla("sí", "no")
    assert si.startswith("Cada frase empieza de cero, así que no sé a qué dices que sí.")
    assert "no hago nada" in no


def test_una_queja_se_contesta_con_calma():
    (queja,) = charla("eres tonto")
    assert "no te haya entendido" in queja and "paso a paso" in queja


def test_llano_y_es_pregunta():
    assert llano("¿Quién eres?") == "quien eres"
    assert llano("  ¡Hola,   qué tal!  ") == "hola que tal"
    assert es_pregunta("¿es 17 primo?") and es_pregunta("cuánto es 2 más 2") and es_pregunta("por qué falla")
    assert not es_pregunta("muestra hola") and not es_pregunta("cuenta de 1 a 5")


# ---------------------------------------------------------------------------
# No guarda nada de lo que se le cuenta
# ---------------------------------------------------------------------------


def test_presentarse_se_contesta_pero_no_se_guarda():
    presentarse, pregunta, saludo, gracias = charla("me llamo ana", "¿cómo me llamo?", "hola", "gracias")
    assert presentarse == "Encantado, Ana.\n(%s)\n" % NO_GUARDO.strip()
    assert pregunta == NO_GUARDO
    assert saludo == charla("hola")[0]  # igual que sin haberse presentado
    assert gracias == "¡De nada!\n"


@pytest.mark.parametrize(
    "frase, nombre",
    [
        ("me llamo Luis", "Luis"),
        ("me llamo María José", "María José"),
        ("llámame Pepe", "Pepe"),
        ("puedes llamarme Lola", "Lola"),
        ("yo soy Marta", "Marta"),
        ("soy Íñigo", "Íñigo"),
        ("hola, me llamo Ana", "Ana"),
    ],
)
def test_maneras_de_decir_el_nombre(frase, nombre):
    consola, salida = hablar()
    assert consola.procesar(frase) == 0
    assert salida.getvalue().startswith("Encantado, %s.\n" % nombre)
    assert consola.python.variables() == {}


def test_soy_nuevo_no_es_un_nombre():
    consola, salida = hablar()
    consola.procesar("soy nuevo")
    assert "poco a poco" in salida.getvalue() and "Encantado" not in salida.getvalue()


def test_me_llamo_y_algo_mas():
    consola, salida = hablar()
    assert decir(consola, salida, "hola, me llamo Luis y tengo 30 años") == "Encantado, Luis.\n(%s)\n" % NO_GUARDO.strip()
    assert consola.python.variables() == {}


def test_mi_nombre_es_se_guarda_como_una_variable():
    consola, salida = hablar()
    assert decir(consola, salida, "mi nombre es Ana") == "Guardado: nombre vale Ana.\n"
    assert decir(consola, salida, "muestra mi nombre") == "Ana\n"
    assert decir(consola, salida, "¿cuál es mi nombre?") == "Ana\n"  # su variable: lo contesta el programa
    assert decir(consola, salida, "olvida mi nombre") == "Borrado: nombre.\n"
    assert decir(consola, salida, "¿cuál es mi nombre?") == NO_GUARDO


@pytest.mark.parametrize(
    "frase",
    [
        "¿cómo me llamo?", "¿sabes quién soy?", "recuerda que la capital de Francia es París",
        "apunta que mi perro se llama Rex", "no olvides que tengo 30 años", "¿qué recuerdas?", "olvídalo todo",
        "olvida mi nombre",
    ],
)
def test_no_se_acuerda_de_nada_de_lo_que_se_le_cuenta(frase):
    consola, salida = hablar()
    assert consola.procesar(frase) == 1
    assert salida.getvalue() == NO_GUARDO


def test_lo_que_se_le_cuenta_no_vale_para_la_frase_siguiente():
    consola, salida = hablar()
    consola.procesar("recuerda que la capital de Francia es París")
    assert decir(consola, salida, "¿cuál es la capital de Francia?").startswith("Eso no lo sé")


def test_no_aprende_frases_nuevas():
    consola, salida = hablar()
    assert consola.procesar("cuando diga buenos días, haz muestra la hora") == 1
    assert salida.getvalue().startswith("No aprendo frases nuevas: cada frase empieza de cero")
    assert decir(consola, salida, "buenos días") == charla("buenos días")[0]  # el saludo de siempre


def test_olvidar_una_variable_sigue_siendo_cosa_del_programa():
    consola, salida = hablar()
    consola.procesar("total vale 5")
    assert decir(consola, salida, "olvida total") == "Borrado: total.\n"


def test_no_se_escribe_ningun_archivo(tmp_path, monkeypatch):
    casa, trabajo = tmp_path / "casa", tmp_path / "trabajo"
    casa.mkdir()
    trabajo.mkdir()
    monkeypatch.setenv("HOME", str(casa))
    monkeypatch.setenv("TRANSPILADOR_MEMORIA", str(tmp_path / "memoria.json"))  # aunque se pida, no hay memoria
    monkeypatch.chdir(trabajo)
    consola, salida = hablar()
    for frase in (
        "me llamo Ana", "recuerda que el wifi es abc123", "cuando diga hola, haz muestra la hora", "hola",
        "x vale 2", "muestra x por 3",
    ):
        consola.procesar(frase)
    assert list(casa.iterdir()) == [] and list(trabajo.iterdir()) == []
    assert not (tmp_path / "memoria.json").exists()


def test_una_pregunta_por_algo_suyo_la_contesta_el_programa():
    consola, salida = hablar()
    consola.procesar("total vale 5")
    assert decir(consola, salida, "¿cuánto vale total?") == "5\n"


def test_una_cuenta_se_contesta_aunque_antes_se_le_contara_algo():
    consola, salida = hablar()
    consola.procesar("recuerda que tengo 5 gatos y 3 perros")
    assert decir(consola, salida, "¿cuánto es 5 más 3?") == "8\n"


def test_la_conversacion_sola_sin_consola():
    conversacion = Conversacion("9.9")
    assert conversacion.contestar("muestra hola") is None
    assert conversacion.contestar("x vale 5") is None
    assert "la 9.9" in conversacion.contestar("¿qué versión eres?").lineas[0]
    respuesta = conversacion.contestar("recuerda que el agua hierve a 100 grados")
    assert respuesta.lineas == [NO_GUARDO.strip()] and respuesta.codigo == 1
    assert conversacion.contestar("hola").lineas == conversacion.contestar("hola").lineas
    assert conversacion.contestar("¿cuál es mi nombre?", ["nombre"]) is None  # su variable: cosa del programa


# ---------------------------------------------------------------------------
# Lo que no sabe, lo dice
# ---------------------------------------------------------------------------


def test_lo_que_no_sabe_del_mundo_lo_dice():
    consola, salida = hablar()
    assert consola.procesar("¿quién descubrió América?") == 1
    texto = salida.getvalue()
    assert texto.startswith("Eso no lo sé: no tengo enciclopedia ni internet")
    assert "ayuda" in texto
    assert "No entiendo" not in texto and "recuerda que" not in texto


def test_una_pregunta_sobre_su_programa_que_no_se_entiende_no_es_del_mundo():
    consola, salida = hablar()
    consola.procesar("lista vale [1, 2, 3]")
    respuesta = decir(consola, salida, "¿lista cuántos tiene que sean gordos y mayores?")
    assert respuesta.startswith("No he entendido la pregunta.")


def test_preguntar_por_un_nombre_que_no_existe():
    consola, salida = hablar()
    assert decir(consola, salida, "¿cuánto vale zeta?") == "Error: «zeta» no existe todavía. Créalo antes de usarlo.\n"
    assert decir(consola, salida, "¿cuál es el valor de zeta?") == "Error: «zeta» no existe todavía. Créalo antes de usarlo.\n"


def test_lo_que_no_conoce_y_toma_como_texto_lo_avisa_si_falla():
    consola, salida = hablar()
    respuesta = decir(consola, salida, "zeta más 1")
    assert "No se puede juntar un texto con un número" in respuesta
    assert "(No conozco «zeta»: lo he tomado como un texto." in respuesta


def test_como_se_escribe_un_numero_se_contesta():
    consola, salida = hablar()
    assert decir(consola, salida, "¿cómo se escribe 123?") == "ciento veintitrés\n"
    assert "Se puede decir así" in decir(consola, salida, "¿cómo se ordena una lista?")


# ---------------------------------------------------------------------------
# Contesta también a lo que no enseña nada
# ---------------------------------------------------------------------------


def test_dice_lo_que_ha_guardado_cambiado_y_borrado():
    consola, salida = hablar()
    assert decir(consola, salida, "x vale 2") == "Guardado: x vale 2.\n"
    assert decir(consola, salida, "suma 3 a x") == "Ahora x vale 5.\n"
    assert decir(consola, salida, "a vale 1, b vale verdadero") == "Guardado: a vale 1 y b vale verdadero.\n"
    assert decir(consola, salida, "lista vale [3, 1, 2]") == "Guardado: lista vale [3, 1, 2].\n"
    assert decir(consola, salida, "ordena lista") == "Ahora lista vale [1, 2, 3].\n"
    assert decir(consola, salida, "borra x") == "Borrado: x.\n"
    assert decir(consola, salida, "ordena lista") == "Hecho.\n"  # ya estaba ordenada: no cambia nada
    assert decir(consola, salida, "muestra a") == "1\n"  # lo que ya enseña algo no lleva nada más


def test_dice_lo_que_ha_aprendido():
    consola, salida = hablar()
    assert decir(consola, salida, "función saludar con nombre: muestra hola nombre") == "Aprendido: ya sé hacer «saludar».\n"
    assert decir(consola, salida, "saluda a Ana") == "hola Ana\n"


def test_los_nombres_de_varias_palabras_se_dicen_como_se_dijeron():
    consola, salida = hablar()
    assert decir(consola, salida, "la capital de Italia es Roma") == "Guardado: capital de italia vale Roma.\n"
    assert "capital de italia" in decir(consola, salida, "variables")


def test_fuera_de_la_conversacion_guardar_sigue_sin_decir_nada():
    consola, salida = hablar(conversa=False)
    assert decir(consola, salida, "x vale 2") == ""
    assert decir(consola, salida, "muestra x") == "2\n"


def test_en_el_bucle_se_conversa():
    consola, salida = hablar(["x vale 2", "muestra x", "salir"], conversa=False)
    consola.bucle(banner=False)
    assert salida.getvalue() == "Guardado: x vale 2.\n2\n¡Hasta luego!\n"


# ---------------------------------------------------------------------------
# Cada frase se entiende sola: «eso», «ordénala», «¿es primo?» no siguen con nada
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, que",
    [
        ("guarda eso en total", "eso"),
        ("muestra eso por 2", "eso"),
        ("muestra eso", "eso"),
        ("muestra el resultado anterior más 1", "el resultado anterior"),
        ("muestra lo anterior", "lo anterior"),
        ("¿eso es par?", "eso"),
        ("suma 2 a eso", "eso"),
        ("ordena eso", "eso"),
        ("x vale esto", "esto"),
        ("guarda esto como programa agenda", "esto"),
    ],
)
def test_eso_no_es_lo_ultimo_que_salio(frase, que):
    consola, salida = hablar()
    consola.procesar("5 más 3")
    assert decir(consola, salida, frase).splitlines() == [
        DE_CERO + ", así que no sé qué es «%s»." % que,
        "Dime entero lo que quieres que haga, por ejemplo: crea la carpeta fotos",
    ]
    assert consola.ultimo_codigo == 1
    assert consola.python.variables() == {}  # no se ha guardado el texto «eso» en ningún sitio


def test_si_tiene_algo_llamado_resultado_el_resultado_es_lo_suyo():
    consola, salida = hablar()
    consola.procesar("resultado vale 100")
    consola.procesar("5 más 3")
    assert decir(consola, salida, "muestra el resultado más 1") == "101\n"


def test_esto_dentro_de_una_frase_del_diccionario_no_es_lo_de_antes():
    consola, salida = hablar()
    assert decir(consola, salida, "repite esto 2 veces: muestra hola") == "hola\nhola\n"
    assert decir(consola, salida, 'muestra "eso"') == "eso\n"
    assert decir(consola, salida, "nota: esto es solo para acordarme") == ""


@pytest.mark.parametrize(
    "frase, pronombre",
    [("ordénala", "la"), ("muéstrala", "la"), ("añádele 9", "le"), ("súmale 3", "le"), ("bórralo", "lo"), ("muéstralo", "lo")],
)
def test_ordenes_con_el_pronombre_pegado_no_siguen_con_nada(frase, pronombre):
    consola, salida = hablar()
    consola.procesar("lista vale [3, 1, 2]")
    consola.procesar("total vale 10")
    assert consola.procesar(frase) == 1
    assert decir(consola, salida, frase).startswith(DE_CERO + ", así que no sé qué es «%s»." % pronombre)
    assert consola.python.variables() == {"lista": [3, 1, 2], "total": 10}


def test_preguntas_sueltas_no_siguen_con_lo_de_antes():
    consola, salida = hablar()
    consola.procesar("x vale 17")
    for frase in ("¿es primo?", "¿y el triple?", "¿cuántos elementos tiene?"):
        assert decir(consola, salida, frase).startswith("No he entendido la pregunta.")
    for frase in ("el doble", "más 1"):
        assert "No entiendo" in decir(consola, salida, frase)
    assert decir(consola, salida, "¿es 17 primo?") == "Sí.\n"  # dicho entero, sí


def test_una_orden_a_medias_no_sigue_con_lo_de_antes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar()
    consola.procesar("lista vale [1, 2]")
    consola.procesar("total vale 10")
    assert "le falta algo" in decir(consola, salida, "añade 5")
    assert "le falta algo" in decir(consola, salida, "guarda 5")  # no machaca «total»
    assert "le falta algo" in decir(consola, salida, "crea la carpeta")  # no crea una carpeta «total»
    assert consola.python.variables() == {"lista": [1, 2], "total": 10}
    assert list(tmp_path.iterdir()) == []


def test_a_una_orden_a_medias_se_le_dice_lo_que_falta_y_no_se_espera_respuesta():
    consola, salida = hablar()
    consola.procesar("x vale 5")
    assert consola.procesar("borra") == 1
    texto = salida.getvalue()
    assert "Entiendo «borra», pero a la frase le falta algo." in texto
    assert "Por ejemplo: borra" in texto
    assert "Borrado" not in decir(consola, salida, "la variable x")  # no es la respuesta a nada
    assert consola.python.variables() == {"x": 5}


def test_las_carpetas_nombradas_no_pasan_a_la_frase_siguiente(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar()
    consola.procesar("crea la carpeta prueba")
    respuesta = decir(consola, salida, "crea 1.txt ahí")
    assert "No sé qué carpeta es «ahí»" in respuesta and "cada línea empieza de cero" in respuesta
    assert consola.procesar("entra en ella") == 1
    assert os.path.samefile(os.getcwd(), str(tmp_path))
    assert decir(consola, salida, "crea la carpeta otra, crea 2.txt ahí") == "Hecho.\n"  # en la misma frase, sí
    assert (tmp_path / "otra" / "2.txt").is_file()
    assert not (tmp_path / "prueba" / "1.txt").exists()


def test_la_carpeta_en_la_que_se_esta_y_las_variables_si_se_quedan(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar()
    for frase in ("crea la carpeta fotos", "entra en fotos", "crea 1.txt", "x vale 5"):
        consola.procesar(frase)
    assert (tmp_path / "fotos" / "1.txt").is_file()
    assert decir(consola, salida, "muestra x más 1") == "6\n"


# ---------------------------------------------------------------------------
# Lo anterior no existe: repetir, deshacer, preguntar por qué...
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "otra vez", "repite", "de nuevo", "repítelo", "hazlo otra vez", "lo mismo", "deshaz", "deshacer", "deshazlo",
        "anula eso", "da marcha atrás", "¿por qué?", "¿por qué ha fallado?", "¿qué llevamos?", "¿qué hemos hecho?",
        "guarda esto como programa", "pruébalo", "ejecútalo", "apréndelo",
    ],
)
def test_lo_que_habla_de_lo_anterior_se_contesta_que_no_se_recuerda(frase):
    consola, salida = hablar()
    consola.procesar("x vale 1")
    consola.procesar("suma 1 a x")
    assert decir(consola, salida, frase).startswith(DE_CERO)
    assert consola.ultimo_codigo == 1
    assert consola.python.variables() == {"x": 2}


def test_repite_con_veces_sigue_siendo_un_bucle():
    consola, salida = hablar()
    assert decir(consola, salida, "repite 2 veces muestra hola") == "hola\nhola\n"


def test_vuelve_atras_sigue_siendo_salir_a_la_carpeta_de_arriba(tmp_path, monkeypatch):
    (tmp_path / "dentro").mkdir()
    monkeypatch.chdir(tmp_path / "dentro")
    consola, salida = hablar()
    consola.procesar("x vale 1")
    consola.procesar("vuelve atrás")
    assert DE_CERO not in salida.getvalue()
    assert consola.python.variables()["x"] == 1
    assert os.path.samefile(os.getcwd(), str(tmp_path))


# ---------------------------------------------------------------------------
# Cuando no entiende, lo dice (y no se queda esperando una respuesta)
# ---------------------------------------------------------------------------


def test_una_falta_que_suena_igual_o_de_una_letra_se_corrige_y_se_hace():
    consola, salida = hablar()
    assert consola.procesar("mustra hola") == 0
    assert salida.getvalue() == "(Entiendo: muestra hola)\nhola\n"
    consola, salida = hablar()
    assert consola.procesar("dime la ora") == 0
    assert salida.getvalue().startswith("(Entiendo: dime la hora)\n")


def test_una_errata_se_propone_corregida_pero_no_se_espera_un_si():
    consola, salida = hablar()
    assert consola.procesar("mstra hola") == 1
    assert salida.getvalue() == "No entiendo «mstra».\n¿Querías decir «muestra hola»?\n"
    respuesta = decir(consola, salida, "sí")
    assert respuesta.startswith("Cada frase empieza de cero, así que no sé a qué dices que sí.")
    assert "hola\n" not in respuesta


def test_a_la_propuesta_decir_que_no_tampoco_es_contestar():
    consola, salida = hablar()
    consola.procesar("mstra hola")
    assert decir(consola, salida, "no") == "De acuerdo, no hago nada.\n"


def test_lo_que_no_se_parece_a_nada_se_dice_como_siempre():
    consola, salida = hablar()
    assert consola.procesar("xyzzy plugh") == 1
    assert "No entiendo esta frase." in salida.getvalue() and "ayuda" in salida.getvalue()


def test_sin_conversar_la_propuesta_es_la_misma():
    consola, salida = hablar(conversa=False)
    assert consola.procesar("mstra hola") == 1
    assert salida.getvalue() == "No entiendo «mstra».\n¿Querías decir «muestra hola»?\n"


# ---------------------------------------------------------------------------
# Nada de esto sale del ordenador
# ---------------------------------------------------------------------------


def test_conversar_no_abre_ninguna_conexion(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError("la conversación no debe usar la red")

    monkeypatch.setattr(socket, "socket", prohibido)
    monkeypatch.setattr(socket, "create_connection", prohibido)
    monkeypatch.setattr(socket, "getaddrinfo", prohibido)
    consola, salida = hablar()
    for frase in (
        "hola", "me llamo Ana", "¿quién eres?", "recuerda que el wifi es abc123", "¿cuál es el wifi?",
        "¿quién descubrió América?", "x vale 17", "¿x es primo?", "otra vez", "deshaz", "¿por qué?",
        "mustra hola", "sí", "cuéntame un chiste", "¿qué es un bucle?", "¿qué día es hoy?",
    ):
        consola.procesar(frase)
    assert "Encantado, Ana" in salida.getvalue()


# ---------------------------------------------------------------------------
# Empezar de cero: borrar las variables
# ---------------------------------------------------------------------------


def test_empezar_de_cero_pregunta_y_borra_las_variables():
    consola, salida = hablar(["no", "sí"])
    assert decir(consola, salida, "empieza de cero") == "Ya estamos en cero: no hay nada guardado.\n"
    consola.procesar("x vale 1")
    consola.procesar("lista vale [1, 2]")
    assert "lo dejo todo como está" in decir(consola, salida, "empieza de cero")
    assert consola.python.variables()["x"] == 1
    assert "Hecho: empezamos de cero." in decir(consola, salida, "empecemos de cero")
    assert consola.python.variables() == {}
    assert decir(consola, salida, "x vale 5") == "Guardado: x vale 5.\n"


# ---------------------------------------------------------------------------
# La ayuda cuenta que cada frase empieza de cero, y no miente
# ---------------------------------------------------------------------------


def _lo_que_la_ayuda_dice_que_se_puede_decir(ayuda: str) -> List[str]:
    trozo = ayuda.split("Cada frase empieza de cero:\n")[1].split("  Si no te entiendo")[0]
    frases: List[str] = []
    for linea in trozo.splitlines():
        partes = re.split(r"\s{2,}", linea.strip())
        if len(partes) >= 2:  # una fila de la tabla: la frase y lo que pasa
            frases.append(partes[0])
    return frases


def test_lo_que_la_ayuda_dice_que_se_puede_decir_funciona(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar(["sí"])
    frases = _lo_que_la_ayuda_dice_que_se_puede_decir(decir(consola, salida, "ayuda"))
    assert len(frases) >= 5
    contestado = {}
    for frase in frases:
        salida.seek(0)
        salida.truncate()
        assert consola.procesar(frase) == 0, "%s: %s" % (frase, salida.getvalue())
        contestado[frase] = salida.getvalue()
        assert "No entiendo" not in contestado[frase] and "No he entendido" not in contestado[frase], frase
    assert contestado["¿cuánto es 12 por 12?"] == "144\n"
    assert (tmp_path / "prueba" / "1.txt").is_file()
    assert contestado["créame un programa que cuente del 1 al 10"].startswith("He creado contar.py")
    assert (tmp_path / "contar.py").is_file()
    assert contestado["total vale 5"] == "Guardado: total vale 5.\n"
    assert "Hecho: empezamos de cero." in contestado["empieza de cero"]
    assert consola.python.variables() == {}


def test_la_ayuda_dice_la_verdad_sobre_lo_que_es():
    consola, salida = hablar()
    ayuda = decir(consola, salida, "ayuda")
    assert "Soy una inteligencia artificial" in ayuda and "no uso modelos de nadie y funciono sin internet." in ayuda
    assert "No me acuerdo de lo anterior" in ayuda


def test_la_bienvenida_invita_a_preguntar():
    consola, salida = hablar()
    consola.bienvenida()
    assert "O pregúntame algo: ¿cuánto es 12 por 12?" in salida.getvalue()
    assert decir(consola, salida, "¿cuánto es 12 por 12?") == "144\n"
