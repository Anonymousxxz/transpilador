"""Hablar con la consola: contesta siempre algo, se acuerda de lo dicho y dice la verdad.

Todo lo que contesta sale de reglas escritas en el propio paquete: ni
internet, ni servicios de nadie.
"""

from __future__ import annotations

import io
import json
import socket
from typing import List, Optional, Tuple

import pytest

from transpilador.consola import Consola, SalirConsola
from transpilador.conversacion import Conversacion, Memoria, archivo_de_memoria, es_pregunta, llano


def hablar(respuestas: Optional[List[str]] = None, memoria=None, conversa: bool = True) -> Tuple[Consola, io.StringIO]:
    """Una consola con la que se está hablando (como en el bucle), con la entrada y la salida en memoria."""
    pendientes = list(respuestas or [])

    def entrada(_prompt: str = "") -> str:
        if not pendientes:
            raise EOFError
        return pendientes.pop(0)

    salida = io.StringIO()
    consola = Consola(entrada=entrada, salida=salida, color=False, memoria=memoria)
    consola.conversa = conversa
    return consola, salida


def decir(consola: Consola, salida: io.StringIO, frase: str) -> str:
    """Lo que contesta la consola a una frase."""
    salida.seek(0)
    salida.truncate()
    consola.procesar(frase)
    return salida.getvalue()


def charla(*frases: str, **opciones) -> List[str]:
    """Lo que se contesta a cada frase de una conversación seguida."""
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
        "¿qué es una variable?", "¿para qué sirve una función?", "¿qué es programar?", "¿me espías?",
    ],
)
def test_a_todo_esto_contesta_algo_y_no_es_un_error(frase):
    consola, salida = hablar()
    assert consola.procesar(frase) == 0
    texto = salida.getvalue()
    assert texto.strip()
    assert "No entiendo" not in texto and "Error" not in texto and "no existe" not in texto


def test_el_primer_saludo_ensena_por_donde_empezar():
    primero, segundo = charla("hola", "hola")
    assert "muestra hola" in primero and "ayuda" in primero
    assert segundo != primero  # no repite siempre lo mismo


def test_devuelve_el_saludo_que_se_le_da():
    assert charla("buenos días")[0].startswith("¡Buenos días!")
    assert charla("buenas noches")[0].startswith("¡Buenas noches!")


def test_dice_la_verdad_sobre_lo_que_es():
    quien, ia, humano, internet = charla("¿quién eres?", "¿eres una inteligencia artificial?", "¿eres una persona?", "¿usas internet?")
    assert "un programa" in quien and "No soy una persona" in quien
    assert "sin internet" in quien and "reglas" in quien
    assert "inteligencia artificial propia" in ia and "No soy un modelo de lenguaje" in ia
    assert "créame un programa" in ia and "cuando diga" in ia
    assert humano.startswith("No, soy un programa")
    assert "No dependo de internet ni de ningún servicio" in internet


def test_los_chistes_van_cambiando():
    uno, otro, y_otro = charla("cuéntame un chiste", "otro", "otro más")
    assert len({uno, otro, y_otro}) == 3


def test_otro_sin_haber_contado_un_chiste_no_es_un_chiste():
    consola, salida = hablar()
    assert consola.procesar("otro") == 1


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


def test_al_despedirse_usa_el_nombre():
    consola, salida = hablar(["me llamo Ana", "salir"])
    consola.bucle(banner=False)
    assert salida.getvalue().endswith("¡Hasta luego, Ana!\n")


def test_si_y_no_sueltos_no_son_errores():
    si, no = charla("sí", "no")
    assert "no te había preguntado nada" in si
    assert "no hago nada" in no


def test_una_queja_se_contesta_con_calma():
    (queja,) = charla("eres tonto")
    assert "siento" in queja and "de otra manera" in queja


def test_llano_y_es_pregunta():
    assert llano("¿Quién eres?") == "quien eres"
    assert llano("  ¡Hola,   qué tal!  ") == "hola que tal"
    assert es_pregunta("¿es 17 primo?") and es_pregunta("cuánto es 2 más 2") and es_pregunta("por qué falla")
    assert not es_pregunta("muestra hola") and not es_pregunta("cuenta de 1 a 5")


# ---------------------------------------------------------------------------
# La memoria: el nombre y lo que se le enseña
# ---------------------------------------------------------------------------


def test_se_acuerda_del_nombre():
    presentarse, pregunta, saludo, gracias = charla("me llamo ana", "¿cómo me llamo?", "hola", "gracias")
    assert presentarse == "Encantado, Ana. Me acordaré de tu nombre.\n"
    assert pregunta == "Te llamas Ana.\n"
    assert saludo.startswith("¡Hola, Ana!")
    assert gracias == "¡De nada, Ana!\n"


@pytest.mark.parametrize(
    "frase, nombre",
    [
        ("me llamo Luis", "Luis"),
        ("Mi nombre es María José", "María José"),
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
    assert consola.charla.memoria.nombre == nombre


def test_soy_nuevo_no_es_un_nombre():
    consola, salida = hablar()
    consola.procesar("soy nuevo")
    assert consola.charla.memoria.nombre == ""
    assert "poco a poco" in salida.getvalue()


def test_mi_nombre_es_tambien_se_guarda_en_el_programa():
    consola, salida = hablar()
    assert decir(consola, salida, "mi nombre es Ana") == "Encantado, Ana. Me acordaré de tu nombre.\n"
    assert decir(consola, salida, "muestra mi nombre") == "Ana\n"


def test_sin_haber_dicho_el_nombre_lo_pide():
    (respuesta,) = charla("¿cómo me llamo?")
    assert "no me has dicho tu nombre" in respuesta and "me llamo" in respuesta


def test_recuerda_lo_que_se_le_ensena_y_lo_contesta():
    consola, salida = hablar()
    assert decir(consola, salida, "recuerda que la capital de Francia es París") == "Apuntado: La capital de Francia es París.\n"
    assert decir(consola, salida, "¿cuál es la capital de Francia?") == "La capital de Francia es París.\n"
    assert decir(consola, salida, "¿qué capital tiene Francia?") == "La capital de Francia es París.\n"


def test_lo_que_cuenta_de_si_misma_se_lo_dice_de_tu():
    consola, salida = hablar()
    assert decir(consola, salida, "Acuérdate de que mi cumpleaños es el 3 de mayo") == "Apuntado: Tu cumpleaños es el 3 de mayo.\n"
    assert decir(consola, salida, "apunta que mi perro se llama Rex") == "Apuntado: Tu perro se llama Rex.\n"
    assert decir(consola, salida, "no olvides que tengo 30 años") == "Apuntado: Tienes 30 años.\n"
    assert decir(consola, salida, "¿cuándo es mi cumpleaños?") == "Tu cumpleaños es el 3 de mayo.\n"
    assert decir(consola, salida, "¿cómo se llama mi perro?") == "Tu perro se llama Rex.\n"


def test_me_llamo_y_algo_mas():
    consola, salida = hablar()
    respuesta = decir(consola, salida, "hola, me llamo Luis y tengo 30 años")
    assert respuesta == "Encantado, Luis. Me acordaré de tu nombre.\nApuntado también: Tienes 30 años.\n"
    assert consola.charla.memoria.hechos == ["tengo 30 años"]


def test_lo_nuevo_sustituye_a_lo_viejo_de_lo_mismo():
    consola, salida = hablar()
    consola.procesar("recuerda que mi color favorito es el azul")
    consola.procesar("recuerda que mi color favorito es el verde")
    assert consola.charla.memoria.hechos == ["mi color favorito es el verde"]
    assert decir(consola, salida, "¿cuál es mi color favorito?") == "Tu color favorito es el verde.\n"


def test_dos_veces_lo_mismo_no_se_apunta_dos_veces():
    consola, salida = hablar()
    consola.procesar("recuerda que el wifi es abc123")
    assert decir(consola, salida, "recuerda que el wifi es abc123").startswith("Eso ya lo tenía apuntado")
    assert len(consola.charla.memoria.hechos) == 1


def test_que_recuerdas():
    consola, salida = hablar()
    assert "no me has enseñado nada" in decir(consola, salida, "¿qué recuerdas?")
    consola.procesar("me llamo Ana")
    consola.procesar("recuerda que la reunión es el lunes")
    consola.procesar("recuerda que mi gato se llama Misu")
    assert decir(consola, salida, "¿qué recuerdas?") == (
        "Te llamas Ana.\nMe has pedido que recuerde:\n  · La reunión es el lunes.\n  · Tu gato se llama Misu.\n"
    )


def test_olvidar_una_cosa():
    consola, salida = hablar()
    consola.procesar("recuerda que la reunión es el lunes")
    consola.procesar("recuerda que mi gato se llama Misu")
    assert decir(consola, salida, "olvida lo de la reunión") == "Olvidado: La reunión es el lunes.\n"
    assert consola.charla.memoria.hechos == ["mi gato se llama Misu"]
    assert decir(consola, salida, "olvida lo del coche") == "No tengo apuntado nada sobre eso.\n"


def test_olvidar_una_variable_sigue_siendo_cosa_del_programa():
    consola, salida = hablar()
    consola.procesar("recuerda que el total del mes es 300")
    consola.procesar("total vale 5")
    assert decir(consola, salida, "olvida total") == "Borrado: total.\n"
    assert consola.charla.memoria.hechos == ["el total del mes es 300"]


def test_olvidarlo_todo_pregunta_antes():
    consola, salida = hablar(["no"])
    consola.procesar("me llamo Ana")
    assert "no olvido nada" in decir(consola, salida, "olvídalo todo")
    assert consola.charla.memoria.nombre == "Ana"
    consola, salida = hablar(["sí"])
    consola.procesar("me llamo Ana")
    consola.procesar("recuerda que el wifi es abc123")
    assert "Olvidado" in decir(consola, salida, "olvídalo todo")
    assert consola.charla.memoria.nombre == "" and consola.charla.memoria.hechos == []


def test_olvidar_el_nombre():
    consola, salida = hablar()
    consola.procesar("me llamo Ana")
    assert decir(consola, salida, "olvida mi nombre") == "Hecho: ya no recuerdo tu nombre.\n"
    assert consola.charla.memoria.nombre == ""


def test_la_memoria_se_guarda_en_su_archivo_y_vuelve(tmp_path):
    archivo = tmp_path / "memoria.json"
    consola, salida = hablar(memoria=str(archivo))
    consola.procesar("me llamo Ana")
    consola.procesar("recuerda que la capital de Francia es París")
    assert json.loads(archivo.read_text(encoding="utf-8")) == {
        "nombre": "Ana",
        "hechos": ["la capital de Francia es París"],
    }
    assert not (tmp_path / "memoria.json.tmp").exists()
    otra, salida = hablar(memoria=str(archivo))  # otro día, otra consola
    assert decir(otra, salida, "¿cómo me llamo?") == "Te llamas Ana.\n"
    assert decir(otra, salida, "¿cuál es la capital de Francia?") == "La capital de Francia es París.\n"


def test_el_archivo_de_la_memoria_se_elige_con_una_variable_de_entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("TRANSPILADOR_MEMORIA", str(tmp_path / "otra.json"))
    assert archivo_de_memoria() == str(tmp_path / "otra.json")
    consola, _ = hablar()
    consola.procesar("me llamo Ana")
    assert (tmp_path / "otra.json").exists()
    monkeypatch.setenv("TRANSPILADOR_MEMORIA", "")
    assert archivo_de_memoria() is None  # vacía: no se guarda en ningún sitio
    monkeypatch.delenv("TRANSPILADOR_MEMORIA")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert archivo_de_memoria() == str(tmp_path / ".transpilador_memoria.json")


def test_un_archivo_de_memoria_roto_no_rompe_nada(tmp_path):
    archivo = tmp_path / "memoria.json"
    archivo.write_text("esto no es { json", encoding="utf-8")
    consola, salida = hablar(memoria=str(archivo))
    assert decir(consola, salida, "hola").startswith("¡Hola!")
    archivo.write_text('["una", "lista"]', encoding="utf-8")
    assert Memoria(str(archivo)).hechos == []
    archivo.write_text('{"nombre": 7, "hechos": ["vale", 3, ""]}', encoding="utf-8")
    memoria = Memoria(str(archivo))
    assert memoria.nombre == "" and memoria.hechos == ["vale"]


def test_si_no_se_puede_escribir_el_archivo_lo_dice_y_sigue(tmp_path):
    consola, salida = hablar(memoria=str(tmp_path / "no" / "existe" / "memoria.json"))
    respuesta = decir(consola, salida, "me llamo Ana")
    assert "Encantado, Ana" in respuesta and "No he podido guardarlo" in respuesta
    assert decir(consola, salida, "¿cómo me llamo?") == "Te llamas Ana.\n"


def test_ejecutar_programas_no_toca_la_memoria(tmp_path):
    archivo = tmp_path / "memoria.json"
    consola, salida = hablar(memoria=str(archivo), conversa=False)
    consola.procesar("x vale 2")
    consola.procesar("muestra x por 3")
    programa = tmp_path / "p.es"
    programa.write_text("muestra 1 más 1\n", encoding="utf-8")
    consola.ejecutar_archivo(str(programa))
    assert not archivo.exists()


def test_una_pregunta_por_algo_suyo_la_contesta_el_programa_no_la_memoria():
    consola, salida = hablar()
    consola.procesar("recuerda que el total del mes es 300")
    consola.procesar("total vale 5")
    assert decir(consola, salida, "¿cuánto vale total?") == "5\n"
    assert decir(consola, salida, "¿cuál es el total del mes?") == "El total del mes es 300.\n"


def test_una_cuenta_no_se_contesta_con_un_recuerdo():
    consola, salida = hablar()
    consola.procesar("recuerda que tengo 5 gatos y 3 perros")
    assert decir(consola, salida, "¿cuánto es 5 más 3?") == "8\n"


def test_la_conversacion_sola_sin_consola():
    conversacion = Conversacion(Memoria(None), "9.9")
    assert conversacion.contestar("muestra hola") is None
    assert conversacion.contestar("x vale 5") is None
    assert "la 9.9" in conversacion.contestar("¿qué versión eres?").lineas[0]
    assert conversacion.contestar("recuerda que el agua hierve a 100 grados").lineas == ["Apuntado: El agua hierve a 100 grados."]
    assert conversacion.lo_recordado("¿a cuántos grados hierve el agua?").lineas == ["El agua hierve a 100 grados."]
    assert conversacion.lo_recordado("muestra el agua") is None  # no es una pregunta


# ---------------------------------------------------------------------------
# Lo que no sabe, lo dice
# ---------------------------------------------------------------------------


def test_lo_que_no_sabe_del_mundo_lo_dice_y_propone_ensenarselo():
    consola, salida = hablar()
    assert consola.procesar("¿quién descubrió América?") == 1
    texto = salida.getvalue()
    assert texto.startswith("Eso no lo sé: no tengo enciclopedia ni internet")
    assert "recuerda que" in texto
    assert "No entiendo" not in texto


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
# De qué se está hablando: «eso», «ordénala», «¿es primo?»
# ---------------------------------------------------------------------------


def test_eso_es_lo_ultimo_que_salio():
    consola, salida = hablar()
    assert decir(consola, salida, "5 más 3") == "8\n"
    assert decir(consola, salida, "guarda eso en total") == "Guardado: total vale 8.\n"
    assert decir(consola, salida, "muestra eso por 2") == "16\n"
    assert decir(consola, salida, "muestra el resultado anterior más 1") == "17\n"
    assert decir(consola, salida, "¿eso es par?") == "No.\n"
    assert "eso" not in consola.python.variables()  # «eso» no se queda entre lo guardado
    assert "eso" not in decir(consola, salida, "variables")


def test_sin_nada_anterior_eso_es_solo_una_palabra():
    consola, salida = hablar()
    assert decir(consola, salida, "muestra eso") == "eso\n"


def test_si_tiene_algo_llamado_resultado_el_resultado_es_lo_suyo():
    consola, salida = hablar()
    consola.procesar("resultado vale 100")
    consola.procesar("5 más 3")
    assert decir(consola, salida, "muestra el resultado más 1") == "101\n"


def test_preguntas_seguidas_sin_repetir_de_que_se_habla():
    consola, salida = hablar()
    consola.procesar("x vale 17")
    assert decir(consola, salida, "¿es primo?") == "(Entiendo: ¿x es primo?)\nSí.\n"
    assert decir(consola, salida, "el doble") == "(Entiendo: el doble de x)\n34\n"
    assert decir(consola, salida, "¿y el triple?") == "(Entiendo: ¿el triple de x?)\n51\n"
    assert decir(consola, salida, "por 2") == "(Entiendo: eso por 2)\n102\n"
    assert decir(consola, salida, "más 1") == "(Entiendo: eso más 1)\n103\n"


def test_se_prueba_con_la_variable_o_con_lo_ultimo_que_salio():
    consola, salida = hablar()
    consola.procesar("lista vale [3, 1, 2]")
    assert decir(consola, salida, "¿cuántos elementos tiene?") == "(Entiendo: ¿cuántos elementos tiene lista?)\n3\n"
    assert decir(consola, salida, "¿cuál es el mayor?") == "(Entiendo: ¿cuál es el mayor de lista?)\n3\n"
    assert decir(consola, salida, "¿y el menor?") == "(Entiendo: ¿el menor de lista?)\n1\n"


def test_ordenes_con_el_pronombre_pegado():
    consola, salida = hablar()
    consola.procesar("lista vale [3, 1, 2]")
    assert decir(consola, salida, "ordénala") == "(Entiendo: ordena lista)\nAhora lista vale [1, 2, 3].\n"
    assert decir(consola, salida, "muéstrala") == "(Entiendo: muestra lista)\n[1, 2, 3]\n"
    assert decir(consola, salida, "añádele 9") == "(Entiendo: añade 9 a lista)\nAhora lista vale [1, 2, 3, 9].\n"
    consola.procesar("total vale 10")
    assert decir(consola, salida, "súmale 3") == "(Entiendo: suma 3 a total)\nAhora total vale 13.\n"
    assert decir(consola, salida, "multiplícalo por 2") == "(Entiendo: multiplica total por 2)\nAhora total vale 26.\n"
    assert decir(consola, salida, "bórralo") == "(Entiendo: borra total)\nBorrado: total.\n"


def test_el_pronombre_tambien_vale_para_lo_ultimo_que_salio():
    consola, salida = hablar()
    consola.procesar("5 más 3")
    assert decir(consola, salida, "súmale 2") == "(Entiendo: suma 2 a eso)\n10\n"
    assert decir(consola, salida, "multiplícalo por 2") == "(Entiendo: multiplica eso por 2)\n20\n"


def test_una_orden_a_medias_sigue_con_aquello_de_lo_que_se_habla():
    consola, salida = hablar()
    consola.procesar("lista vale [1, 2]")
    assert decir(consola, salida, "añade 5") == "(Entiendo: añade 5 a lista)\nAhora lista vale [1, 2, 5].\n"
    consola.procesar("total vale 10")
    assert decir(consola, salida, "suma 3") == "(Entiendo: suma 3 a total)\nAhora total vale 13.\n"


def test_por_adivinar_no_se_pisa_nada_ni_se_toca_el_disco(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar()
    consola.procesar("total vale 10")
    assert "le falta algo" in decir(consola, salida, "guarda 5")  # no machaca «total»
    assert consola.python.variables()["total"] == 10
    assert "le falta algo" in decir(consola, salida, "crea la carpeta")  # no crea una carpeta «total»
    assert list(tmp_path.iterdir()) == []


def test_un_pronombre_sin_haber_hablado_de_nada_se_pregunta():
    consola, salida = hablar()
    assert consola.procesar("muéstralo") == 1
    assert salida.getvalue().startswith("¿A qué te refieres con «lo»?")


def test_sin_conversar_no_se_dice_como_se_ha_entendido():
    consola, salida = hablar(conversa=False)
    consola.procesar("x vale 17")
    assert decir(consola, salida, "¿es primo?") == "Sí.\n"


# ---------------------------------------------------------------------------
# Repetir, deshacer y preguntar por qué
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("frase", ["otra vez", "repite", "de nuevo", "repítelo", "hazlo otra vez", "lo mismo"])
def test_repetir_lo_ultimo(frase):
    consola, salida = hablar()
    consola.procesar("x vale 1")
    consola.procesar("suma 1 a x")
    assert decir(consola, salida, frase) == "(Repito: suma 1 a x)\nAhora x vale 3.\n"


def test_repetir_sin_haber_hecho_nada():
    consola, salida = hablar()
    assert consola.procesar("otra vez") == 1
    assert "no hay nada que repetir" in salida.getvalue()


def test_repite_con_veces_sigue_siendo_un_bucle():
    consola, salida = hablar()
    assert decir(consola, salida, "repite 2 veces muestra hola") == "hola\nhola\n"


@pytest.mark.parametrize("frase", ["deshaz", "deshacer", "deshazlo", "deshaz eso", "anula eso", "da marcha atrás"])
def test_deshacer_lo_ultimo(frase):
    consola, salida = hablar()
    consola.procesar("lista vale [1, 2]")
    consola.procesar("añade 3 a lista")
    assert decir(consola, salida, frase) == "Deshecho: «añade 3 a lista». Lo que tenías guardado vuelve a estar como antes.\n"
    assert consola.python.variables()["lista"] == [1, 2]


def test_deshacer_varias_veces_va_hacia_atras():
    consola, salida = hablar()
    consola.procesar("x vale 1")
    consola.procesar("x vale 2")
    consola.procesar("y vale x más 5")
    consola.procesar("borra x")
    consola.procesar("muestra y")  # no cambia nada: no cuenta
    assert "«borra x»" in decir(consola, salida, "deshaz")
    assert consola.python.variables() == {"x": 2, "y": 7}
    assert "«y vale x más 5»" in decir(consola, salida, "deshaz")
    assert consola.python.variables() == {"x": 2}
    assert "«x vale 2»" in decir(consola, salida, "deshaz")
    assert consola.python.variables() == {"x": 1}
    assert "«x vale 1»" in decir(consola, salida, "deshaz")
    assert consola.python.variables() == {}
    assert decir(consola, salida, "deshaz") == "No hay nada que deshacer: todavía no has cambiado nada.\n"


def test_despues_de_deshacer_se_puede_seguir_y_volver_a_deshacer():
    consola, salida = hablar()
    consola.procesar("lista vale [1]")
    consola.procesar("añade 2 a lista")
    consola.procesar("deshaz")
    consola.procesar("añade 7 a lista")
    assert consola.python.variables()["lista"] == [1, 7]
    consola.procesar("deshaz")
    assert consola.python.variables()["lista"] == [1]


def test_deshacer_tambien_quita_una_funcion_recien_aprendida():
    consola, salida = hablar()
    consola.procesar("función doble con n: devuelve n por 2")
    assert "doble" in consola.python.variables()
    consola.procesar("deshaz")
    assert "doble" not in consola.python.variables()


def test_lo_del_disco_no_se_puede_deshacer_y_lo_dice(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar()
    consola.procesar("crea la carpeta fotos")
    respuesta = decir(consola, salida, "deshaz")
    assert "eso no lo puedo deshacer" in respuesta
    assert (tmp_path / "fotos").is_dir()


def test_vuelve_atras_sigue_siendo_salir_a_la_carpeta_de_arriba(tmp_path, monkeypatch):
    (tmp_path / "dentro").mkdir()
    monkeypatch.chdir(tmp_path / "dentro")
    consola, salida = hablar()
    consola.procesar("x vale 1")
    consola.procesar("vuelve atrás")
    assert "Deshecho" not in salida.getvalue()
    assert consola.python.variables()["x"] == 1
    import os

    assert os.path.samefile(os.getcwd(), str(tmp_path))


def test_deshacer_con_la_tortuga_en_marcha_es_cosa_de_la_tortuga():
    consola, salida = hablar()
    consola.python.ns["turtle"] = object()  # como si ya se estuviera dibujando
    consola.procesar("x vale 1")
    consola.procesar("deshaz")
    assert "Deshecho" not in salida.getvalue()
    assert consola.python.variables()["x"] == 1


def test_por_que_explica_el_ultimo_fallo():
    consola, salida = hablar()
    assert "No ha fallado nada" in decir(consola, salida, "¿por qué?")
    consola.procesar("muestra 1 entre 0")
    respuesta = decir(consola, salida, "¿por qué?")
    assert respuesta.startswith("Dijiste: muestra 1 entre 0\n")
    assert "No se puede dividir entre cero" in respuesta
    assert "Comprueba antes el divisor" in respuesta
    consola.procesar("muestra zeta por 2 más total")
    consola.procesar("¿cuánto vale zeta?")
    assert "un nombre que aún no has creado" in decir(consola, salida, "¿por qué ha fallado?")
    consola.procesar("muestra 5")
    assert decir(consola, salida, "¿por qué?") == "No ha fallado nada: lo último («muestra 5») salió bien.\n"


def test_por_que_de_lo_que_no_sabe():
    consola, salida = hablar()
    consola.procesar("¿quién pintó las Meninas?")
    respuesta = decir(consola, salida, "¿por qué?")
    assert "no es programar" in respuesta and "recuerda que" in respuesta


# ---------------------------------------------------------------------------
# Cuando no entiende, pregunta
# ---------------------------------------------------------------------------


def test_una_errata_se_propone_corregida_y_con_un_si_se_hace():
    consola, salida = hablar()
    assert consola.procesar("mustra hola") == 1
    assert salida.getvalue() == "No entiendo «mustra».\n¿Querías decir «muestra hola»?\n(Contesta «sí» y lo hago.)\n"
    assert decir(consola, salida, "sí") == "hola\n"
    assert "no te había preguntado nada" in decir(consola, salida, "sí")  # la pregunta ya está contestada


def test_a_la_propuesta_se_puede_decir_que_no():
    consola, salida = hablar()
    consola.procesar("mustra hola")
    assert decir(consola, salida, "no") == "Vale, no hago nada. Dímelo de otra manera.\n"


def test_si_no_se_contesta_a_la_propuesta_se_sigue_con_lo_que_se_diga():
    consola, salida = hablar()
    consola.procesar("mustra hola")
    assert decir(consola, salida, "muestra 5") == "5\n"
    assert "no te había preguntado nada" in decir(consola, salida, "sí")


def test_a_una_orden_a_medias_se_le_pregunta_lo_que_falta():
    consola, salida = hablar()
    consola.procesar("x vale 5")
    consola.procesar("muestra x")
    assert consola.procesar("borra") == 1
    texto = salida.getvalue()
    assert "Entiendo «borra», pero a la frase le falta algo." in texto
    assert "Por ejemplo: borra" in texto
    assert decir(consola, salida, "la variable x") == "(Entiendo: borra la variable x)\nBorrado: x.\n"


def test_lo_que_falta_puede_ser_solo_el_nombre():
    consola, salida = hablar()
    consola.procesar("lista vale [3, 1, 2]")
    consola.procesar("muestra 0")
    consola.tema = ""  # como si ya no se hablara de ella
    consola.eso = 0
    assert "le falta algo" in decir(consola, salida, "ordena")
    assert decir(consola, salida, "lista") == "(Entiendo: ordena lista)\nAhora lista vale [1, 2, 3].\n"


def test_si_en_vez_de_lo_que_falta_se_da_otra_orden_se_hace_esa():
    consola, salida = hablar()
    consola.procesar("borra")
    assert decir(consola, salida, "muestra 7") == "7\n"


def test_lo_que_no_se_parece_a_nada_se_dice_como_siempre():
    consola, salida = hablar()
    assert consola.procesar("xyzzy plugh") == 1
    assert "No entiendo esta frase." in salida.getvalue() and "ayuda" in salida.getvalue()


def test_sin_conversar_la_propuesta_es_solo_una_pista():
    consola, salida = hablar(conversa=False)
    assert consola.procesar("mustra hola") == 1
    assert salida.getvalue() == "No entiendo «mustra».\n¿Querías decir «muestra hola»?\n"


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
        "¿quién descubrió América?", "x vale 17", "¿es primo?", "el doble", "otra vez", "deshaz", "¿por qué?",
        "mustra hola", "sí", "cuéntame un chiste", "¿qué es un bucle?", "¿qué día es hoy?",
    ):
        consola.procesar(frase)
    assert "Encantado, Ana" in salida.getvalue()


# ---------------------------------------------------------------------------
# La conversación es un programa: verlo, guardarlo y empezar de cero
# ---------------------------------------------------------------------------


def test_que_llevamos_ensena_las_ordenes_que_han_salido_bien():
    consola, salida = hablar()
    assert "Todavía no hemos hecho nada" in decir(consola, salida, "¿qué llevamos?")
    consola.procesar("x vale 17")
    consola.procesar("hola")  # hablar por hablar no es parte del programa
    consola.procesar("muestra x entre 0")  # ni lo que falla
    consola.procesar("¿es primo?")
    consola.procesar("xyzzy plugh")
    assert decir(consola, salida, "¿qué llevamos?") == (
        "Esto es lo que llevamos (2 órdenes):\n"
        "  1. x vale 17\n"
        "  2. ¿x es primo?\n"
        "(Es un programa. Para guardarlo y poder repetirlo: guarda esto como programa agenda)\n"
    )


@pytest.mark.parametrize(
    "frase", ["¿qué hemos hecho?", "qué llevamos hecho", "muéstrame el programa", "resumen", "repasa lo que hemos hecho"]
)
def test_maneras_de_preguntar_por_lo_que_se_lleva(frase):
    consola, salida = hablar()
    consola.procesar("x vale 1")
    assert decir(consola, salida, frase).startswith("Esto es lo que llevamos (una orden):\n  1. x vale 1\n")


def test_en_el_programa_se_apunta_lo_que_se_entendio():
    consola, salida = hablar()
    for frase in ("lista vale [3, 1]", "añádele 2", "ordénala", "mustra lista", "sí", "borra", "la variable lista"):
        consola.procesar(frase)
    assert consola.hechas == [
        "lista vale [3, 1]",
        "añade 2 a lista",
        "ordena lista",
        "muestra lista",
        "borra la variable lista",
    ]


def test_en_el_programa_eso_se_escribe_con_lo_que_valia():
    consola, salida = hablar()
    for frase in ("5 más 3", "guarda eso en total", "muestra el resultado anterior por 2", "súmale 1"):
        consola.procesar(frase)
    assert consola.hechas == [
        "5 más 3",
        "guarda 8 en total",
        "muestra 8 por 2",
        "eso vale 16\nsuma 1 a eso\nmuestra eso",
    ]
    consola.procesar("nombre vale Ana")
    consola.procesar("muestra nombre")
    consola.procesar("muestra eso en mayúsculas")
    assert consola.hechas[-1] == 'muestra "Ana" en mayúsculas'


def test_esto_es_eso_cuando_no_es_nada_del_programa():
    consola, salida = hablar()
    consola.procesar("5 más 3")
    assert decir(consola, salida, "guarda esto en total") == "Guardado: total vale 8.\n"
    assert decir(consola, salida, "muestra esto por 2") == "16\n"
    assert consola.hechas == ["5 más 3", "guarda 8 en total", "muestra 8 por 2"]
    assert decir(consola, salida, "repite esto 2 veces: muestra hola") == "hola\nhola\n"  # ahí «esto» es del diccionario


def test_guardar_la_conversacion_como_programa_y_volver_a_hacerla(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar()
    dicho = [
        "x vale 17", "¿es primo?", "el doble", "guarda eso en total", "5 más 3", "súmale 2",
        "lista vale [3, 1, 2]", "ordénala", "muestra la lista", "función saludar con nombre: muestra hola nombre",
        "saluda a Ana", "hola", "cuéntame un chiste", "muestra x entre 0",
    ]
    for frase in dicho:
        consola.procesar(frase)
    hablado = salida.getvalue()
    respuesta = decir(consola, salida, "guarda esto como programa prueba")
    assert respuesta == "Guardado en prueba.es: 11 órdenes.\nPara volver a hacerlo todo, cuando quieras: ejecuta prueba.es\n"
    programa = (tmp_path / "prueba.es").read_text(encoding="utf-8")
    assert programa.splitlines()[:3] == [
        "# Programa guardado desde una conversación con el Transpilador.",
        "# Para volver a hacerlo todo: ejecuta prueba.es",
        "",
    ]
    assert "hola\n" not in programa and "chiste" not in programa and "entre 0" not in programa
    # Ejecutado desde cero, enseña lo mismo que enseñó la conversación.
    otra, salida_otra = hablar(conversa=False)
    assert otra.ejecutar_archivo(str(tmp_path / "prueba.es")) == 0
    assert salida_otra.getvalue() == "Sí.\n34\n8\n10\n[1, 2, 3]\nhola Ana\n"
    for linea in salida_otra.getvalue().splitlines():
        assert linea in hablado


@pytest.mark.parametrize(
    "frase, archivo",
    [
        ("guarda esto como programa agenda", "agenda.es"),
        ("guarda todo esto como un programa llamado Mi Agenda", "Mi_Agenda.es"),
        ("convierte esto en un programa llamado cuentas", "cuentas.es"),
        ("guarda esto en cuentas.es", "cuentas.es"),
        ("guarda la conversación en charla", "charla.es"),
        ("guarda la conversación en charla.es", "charla.es"),
        ("guarda lo que hemos hecho como programa repaso", "repaso.es"),
        ("guarda el programa como juego", "juego.es"),
        ("Guárdame la sesión en un archivo llamado sesión de hoy", "sesión_de_hoy.es"),
    ],
)
def test_maneras_de_guardar_el_programa(frase, archivo, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar()
    consola.procesar("muestra 2 por 3")
    assert consola.procesar(frase) == 0, salida.getvalue()
    assert (tmp_path / archivo).read_text(encoding="utf-8").endswith("\nmuestra 2 por 3\n")


def test_guardar_sin_nombre_o_sin_nada_que_guardar(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar()
    assert "no hay nada que guardar" in decir(consola, salida, "guarda esto como programa agenda")
    consola.procesar("muestra 1")
    assert "¿Con qué nombre lo guardo?" in decir(consola, salida, "guarda la conversación")
    assert "¿Con qué nombre lo guardo?" in decir(consola, salida, "guarda esto como programa")
    assert "no me sirve como nombre" in decir(consola, salida, "guarda el programa como ../fuera")
    assert list(tmp_path.iterdir()) == []


def test_no_se_pisa_un_programa_que_ya_existe_sin_preguntar(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "agenda.es").write_text("muestra lo de antes\n", encoding="utf-8")
    consola, salida = hablar(["no"])
    consola.procesar("muestra 1")
    assert consola.procesar("guarda esto como programa agenda") == 1
    assert "no lo toco" in salida.getvalue()
    assert (tmp_path / "agenda.es").read_text(encoding="utf-8") == "muestra lo de antes\n"
    consola, salida = hablar(["sí"])
    consola.procesar("muestra 1")
    assert consola.procesar("guarda esto como programa agenda") == 0
    assert (tmp_path / "agenda.es").read_text(encoding="utf-8").endswith("muestra 1\n")


def test_guardar_un_dato_en_una_variable_sigue_siendo_guardar_un_dato(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar()
    consola.procesar("5 más 3")
    assert decir(consola, salida, "guarda esto en total") == "Guardado: total vale 8.\n"
    consola.procesar("programa vale 5")
    assert decir(consola, salida, "muestra el programa") == "5\n"  # su variable, no la lista de órdenes
    assert decir(consola, salida, "guarda el programa en otro") == "Guardado: otro vale 5.\n"
    assert list(tmp_path.iterdir()) == []


def test_al_deshacer_el_programa_tambien_vuelve_atras():
    consola, salida = hablar()
    for frase in ("x vale 1", "muestra x", "x vale 2", "muestra x", "deshaz"):
        consola.procesar(frase)
    assert consola.hechas == ["x vale 1", "muestra x"]
    consola.procesar("mi nombre es Ana")
    assert consola.hechas[-1] == "mi nombre es Ana"
    assert "«mi nombre es Ana»" in decir(consola, salida, "deshaz")
    assert consola.hechas == ["x vale 1", "muestra x"] and "nombre" not in consola.python.variables()


def test_empezar_de_cero_pregunta_y_borra_lo_guardado_pero_no_lo_recordado():
    consola, salida = hablar(["no", "sí"])
    assert decir(consola, salida, "empieza de cero") == "Ya estamos en cero: todavía no has guardado nada.\n"
    consola.procesar("me llamo Ana")
    consola.procesar("x vale 1")
    consola.procesar("lista vale [1, 2]")
    assert "lo dejo todo como está" in decir(consola, salida, "empieza de cero")
    assert consola.python.variables()["x"] == 1
    respuesta = decir(consola, salida, "empecemos de cero")
    assert "Hecho: empezamos de cero." in respuesta and "sigue apuntado" in respuesta
    assert consola.python.variables() == {} and consola.hechas == []
    assert "no has guardado nada" in decir(consola, salida, "variables")
    assert "No hay nada que deshacer" in decir(consola, salida, "deshaz")
    assert decir(consola, salida, "¿cómo me llamo?") == "Te llamas Ana.\n"
    assert decir(consola, salida, "x vale 5") == "Guardado: x vale 5.\n"


def test_al_deshacer_dice_si_tambien_quita_lo_que_vino_despues():
    consola, salida = hablar()
    for frase in ("x vale 5", "muestra x", "x más 1"):
        consola.procesar(frase)
    respuesta = decir(consola, salida, "deshaz")
    assert respuesta.splitlines() == [
        "Deshecho: «x vale 5». Lo que tenías guardado vuelve a estar como antes.",
        "(Del programa que llevamos quito también lo que dijiste después de esa orden.)",
    ]
    assert consola.hechas == []
    consola.procesar("x vale 5")
    assert decir(consola, salida, "deshaz").splitlines() == [  # sin nada detrás, no hay nada más que contar
        "Deshecho: «x vale 5». Lo que tenías guardado vuelve a estar como antes.",
    ]


# ---------------------------------------------------------------------------
# La ayuda cuenta que se puede hablar, y no miente
# ---------------------------------------------------------------------------


def _lo_que_la_ayuda_dice_que_se_puede_decir(ayuda: str) -> List[str]:
    trozo = ayuda.split("Se puede ir hablando:\n")[1].split("  Si no te entiendo")[0]
    frases: List[str] = []
    for linea in trozo.splitlines():
        if linea.strip():
            frases += linea.strip().split("  ")[0].split(" · ")
    return frases


def test_lo_que_la_ayuda_dice_que_se_puede_decir_funciona(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = hablar(["sí"], memoria=str(tmp_path / "memoria.json"))
    frases = _lo_que_la_ayuda_dice_que_se_puede_decir(decir(consola, salida, "ayuda"))
    assert len(frases) >= 12
    # Lo que hay que haber dicho antes para que cada frase tenga de qué hablar.
    antes = {"ordénala": "numeros vale [3, 1, 2]", "súmale 3": "cuenta vale 10", "¿por qué?": "muestra 1 entre 0"}
    contestado = {}
    for frase in frases:
        if frase in antes:
            consola.procesar(antes[frase])
        salida.seek(0)
        salida.truncate()
        assert consola.procesar(frase) == 0, "%s: %s" % (frase, salida.getvalue())
        contestado[frase] = salida.getvalue()
        assert "No entiendo" not in contestado[frase] and "No he entendido" not in contestado[frase], frase
    assert contestado["¿cuánto es 12 por 12?"] == "144\n"
    assert contestado["guarda eso en total"] == "Guardado: total vale 144.\n"
    assert contestado["ordénala"] == "(Entiendo: ordena numeros)\nAhora numeros vale [1, 2, 3].\n"
    assert contestado["súmale 3"] == "(Entiendo: suma 3 a cuenta)\nAhora cuenta vale 13.\n"
    assert contestado["el doble"] == "(Entiendo: el doble de cuenta)\n26\n"
    assert contestado["otra vez"] == "(Repito: el doble de cuenta)\n26\n"
    assert contestado["deshaz"].startswith("Deshecho: «suma 3 a cuenta».")
    assert "No se puede dividir entre cero" in contestado["¿por qué?"]
    assert contestado["recuerda que el wifi es abc123"] == "Apuntado: El wifi es abc123.\n"
    assert "El wifi es abc123." in contestado["¿qué recuerdas?"]
    assert "Esto es lo que llevamos" in contestado["¿qué llevamos?"]
    assert contestado["guarda esto como programa agenda"].startswith("Guardado en agenda.es:")
    assert (tmp_path / "agenda.es").exists()
    assert "Hecho: empezamos de cero." in contestado["empieza de cero"]
    assert consola.python.variables() == {}


def test_la_ayuda_dice_la_verdad_sobre_lo_que_es():
    consola, salida = hablar()
    ayuda = decir(consola, salida, "ayuda")
    assert "Soy una inteligencia artificial" in ayuda and "no uso modelos de nadie y funciono sin internet." in ayuda


def test_la_bienvenida_invita_a_preguntar():
    consola, salida = hablar()
    consola.bienvenida()
    assert "O pregúntame algo: ¿cuánto es 12 por 12?" in salida.getvalue()
    assert decir(consola, salida, "¿cuánto es 12 por 12?") == "144\n"
