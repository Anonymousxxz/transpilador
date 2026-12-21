"""La IA propia: entender lo que se pide, crear programas de Python y aprender de la persona.

Todo es código nuestro, sin modelos ni servicios de nadie. Aquí se prueba que
cada programa que sabe crear funciona solo (``python3 archivo.py``, sin el
transpilador), que se entienden las frases libres y que lo que se enseña se
aprende.
"""

import ast
import json
import os
import signal
import socket
import stat
import subprocess
import sys
import time
import warnings

import pytest

from transpilador.conversacion import Memoria
from transpilador.mente.catalogo import PLANTILLAS, buscar_plantilla, cifras, juegos_que_se_saben, llano, plantilla
from transpilador.mente.crear import (
    Pedido,
    Pregunta,
    Programa,
    entender_pedido,
    escribir_programa,
    nombre_de_archivo,
    programa_de_lineas,
    programa_para,
    ruta_libre,
)
from transpilador.mente.describir import describir, verbo_de
from transpilador.mente.entender import ensenanza, interpretar, reescrituras, se_puede_hacer
from transpilador.mente.exportar import NoSePuedeExportar, programa_python
from transpilador.python_es import Traductor

from util import consola_de_prueba


def correr(ruta, *argv, entrada="", cwd=None, espera=60):
    """Ejecuta un programa creado como lo haría la persona: ``python3 archivo.py``, sin el transpilador.

    Con ``-I`` Python no mira ni ``PYTHONPATH`` ni la carpeta de las pruebas:
    si el programa necesitara el transpilador, fallaría.
    """
    return subprocess.run(
        [sys.executable, "-I", str(ruta)] + [str(a) for a in argv],
        input=entrada, capture_output=True, text=True, timeout=espera, cwd=str(cwd or os.path.dirname(str(ruta))),
    )


def no_usa_el_transpilador(codigo):
    arbol = ast.parse(codigo)
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            assert not any(a.name.split(".")[0] == "transpilador" for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            assert nodo.level == 0 and (nodo.module or "").split(".")[0] != "transpilador"


def traducir(texto):
    return Traductor().traducir(texto)


# ----------------------------------------------------------------------
# El catálogo: los programas que se saben crear
# ----------------------------------------------------------------------
@pytest.mark.parametrize("p", PLANTILLAS, ids=[p.clave for p in PLANTILLAS])
def test_cada_plantilla_se_rellena_y_es_python_valido(p):
    codigo, valores = p.rellenar("", archivo="prueba.py")
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # ni avisos de Python («\d» sin r delante...)
        compile(codigo, p.archivo + ".py", "exec")
    assert codigo.startswith("#!/usr/bin/env python3\n")
    assert "${" not in codigo
    assert ast.get_docstring(ast.parse(codigo))  # explica qué es y cómo se usa
    no_usa_el_transpilador(codigo)
    assert valores["archivo"] == "prueba.py"


def test_hay_juegos_y_herramientas_de_todo_tipo():
    claves = {p.clave for p in PLANTILLAS}
    assert len(PLANTILLAS) >= 28
    assert {"calculadora", "escaner", "servidor", "tareas", "organizador", "copia", "ahorcado", "serpiente"} <= claves
    assert len(claves) == len(PLANTILLAS)
    assert {p.clave for p in juegos_que_se_saben()} >= {"adivina", "ahorcado", "tres_en_raya", "piedra"}


def _datos(carpeta):
    os.makedirs(os.path.join(carpeta, "datos"))
    for nombre, texto in (("a.txt", "hola mundo\nhola otra vez\nadios\n"), ("b.jpg", "x"), ("c.jpg", "y"),
                          ("notas.md", "nada")):
        with open(os.path.join(carpeta, "datos", nombre), "w", encoding="utf-8") as archivo:
            archivo.write(texto)


#: Cada programa del catálogo, puesto en marcha de verdad: (argumentos, lo que se escribe, lo que tiene que salir).
_EN_MARCHA = {
    "calculadora": ([], "2 + 3 * 4\nraiz(81)\n2 ^ 10\nsalir\n", ["= 14", "= 9", "= 1024"]),
    "adivina": ([], "50\n25\n75\n", ["He pensado un número del 1 al 100"]),
    "contrasenas": ([], "", ["Generador de contraseñas (16 caracteres)"]),
    "temporizador": (["1"], "", ["¡Tiempo!"]),
    "cronometro": ([], "\n\np\n", ["Vuelta 1:", "Tiempo total:"]),
    "reloj": (["1"], "", [time.strftime("%Y")]),
    "pomodoro": (["0.01", "0.01", "1"], "", ["¡Terminado!"]),
    "tabla": (["7"], "n\n", ["7 x 9 = 63"]),
    "conversor": ([], "100 km a millas\n30 c a f\nsalir\n", ["62,1371 millas", "86 f"]),
    "monitor": (["1"], "", ["Procesador", "Memoria", "Disco"]),
    "tareas": ([], "añadir comprar pan\nhecha 1\nver\nsalir\n", ["Apuntada: comprar pan", "[x] comprar pan"]),
    "agenda": ([], "añadir\nAna\n600111222\nana@correo.es\nbuscar ana\nsalir\n", ["Guardado: Ana", "600111222"]),
    "diario": ([], "hoy hace sol\nver\nsalir\n", ["Apuntado.", "hoy hace sol"]),
    "gastos": ([], "12,50 comida pan y leche\n3 transporte bus\ntotal\nsalir\n", ["Total: 15,50 €"]),
    "organizador": (["datos"], "s\n", ["Hecho: 4 archivos ordenados."]),
    "copia": (["datos"], "", ["Copia hecha:", "(4 archivos"]),
    "buscador": (["hola", "datos"], "", ["2 líneas con «hola»."]),
    "contador": ([os.path.join("datos", "a.txt")], "", ["Palabras:  6", "hola            2"]),
    "renombrador": (["datos", "foto", ".jpg"], "s\n", ["Hecho: 2 archivos con nombre nuevo."]),
    "dados": ([], "\n2d20\nsalir\n", ["Salen"]),
    "sorteo": ([], "Ana, Luis, Eva\n", ["Ha salido:"]),
    "piedra": ([], "piedra\npapel\nsalir\n", ["Resultado final:"]),
    "ahorcado": ([], "a\ne\ni\no\nu\ns\nr\nt\nl\nn\nc\nm\np\nd\nb\n", ["Letra o palabra:"]),
    "tres_en_raya": ([], "5\n1\n3\n7\n9\n2\n4\n6\n8\n", ["Tu casilla (1-9):"]),
    "preguntas": ([], "a\nb\nc\nd\na\nb\nc\nd\na\nb\n", ["Has acertado"]),
}


@pytest.mark.parametrize("clave", sorted(_EN_MARCHA))
def test_cada_programa_del_catalogo_funciona_solo(clave, tmp_path):
    argv, entrada, esperado = _EN_MARCHA[clave]
    _datos(str(tmp_path))
    p = plantilla(clave)
    ruta = tmp_path / (p.archivo + ".py")
    ruta.write_text(p.rellenar("", archivo=ruta.name)[0], encoding="utf-8")
    resultado = correr(ruta, *argv, entrada=entrada)
    assert resultado.returncode == 0, resultado.stderr
    assert "Traceback" not in resultado.stderr
    for trozo in esperado:
        assert trozo in resultado.stdout


def test_lo_que_guardan_los_programas_queda_en_su_carpeta(tmp_path):
    _datos(str(tmp_path))
    for clave, entrada, archivo in (("tareas", "añadir regar\nsalir\n", "tareas.json"),
                                    ("gastos", "5 cine\nsalir\n", "gastos.csv"),
                                    ("diario", "hola\nsalir\n", "diario.txt")):
        p = plantilla(clave)
        ruta = tmp_path / (p.archivo + ".py")
        ruta.write_text(p.rellenar("")[0], encoding="utf-8")
        assert correr(ruta, entrada=entrada).returncode == 0
        assert (tmp_path / archivo).exists()
    assert json.loads((tmp_path / "tareas.json").read_text(encoding="utf-8"))
    p = plantilla("organizador")
    ruta = tmp_path / "organizador.py"
    ruta.write_text(p.rellenar("")[0], encoding="utf-8")
    correr(ruta, "datos", entrada="s\n")
    assert (tmp_path / "datos" / "Imágenes" / "b.jpg").exists()
    assert (tmp_path / "datos" / "Documentos" / "a.txt").exists()


def test_el_organizador_no_toca_nada_si_se_le_dice_que_no(tmp_path):
    _datos(str(tmp_path))
    ruta = tmp_path / "organizador.py"
    ruta.write_text(plantilla("organizador").rellenar("")[0], encoding="utf-8")
    correr(ruta, "datos", entrada="n\n")
    assert sorted(os.listdir(tmp_path / "datos")) == ["a.txt", "b.jpg", "c.jpg", "notas.md"]


def test_el_escaner_encuentra_un_puerto_abierto(tmp_path):
    with socket.socket() as escucha:
        escucha.bind(("127.0.0.1", 0))
        escucha.listen()
        puerto = escucha.getsockname()[1]
        ruta = tmp_path / "escaner.py"
        ruta.write_text(plantilla("escaner").rellenar("")[0], encoding="utf-8")
        resultado = correr(ruta, "127.0.0.1", puerto, puerto + 1)
    assert resultado.returncode == 0, resultado.stderr
    assert "%d  abierto" % puerto in resultado.stdout


def test_el_servidor_web_comparte_la_carpeta(tmp_path):
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "hola.txt").write_text("hola desde el servidor", encoding="utf-8")
    with socket.socket() as libre:
        libre.bind(("127.0.0.1", 0))
        puerto = libre.getsockname()[1]
    ruta = tmp_path / "servidor.py"
    ruta.write_text(plantilla("servidor").rellenar("")[0], encoding="utf-8")
    proceso = subprocess.Popen([sys.executable, "-I", "-u", str(ruta), "web", str(puerto)], cwd=str(tmp_path),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        lineas = []
        while not any("Para pararlo" in linea for linea in lineas):
            linea = proceso.stdout.readline()
            assert linea, proceso.stderr.read()
            lineas.append(linea)
        assert "http://localhost:%d" % puerto in "".join(lineas)
        # Se pide la página desde otro proceso (estas pruebas no se conectan a nada).
        cliente = subprocess.run(
            [sys.executable, "-I", "-c",
             "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:%d/hola.txt', timeout=10).read().decode())" % puerto],
            capture_output=True, text=True, timeout=30,
        )
        assert cliente.stdout.strip() == "hola desde el servidor", cliente.stderr
    finally:
        proceso.send_signal(signal.SIGINT)
        salida, _ = proceso.communicate(timeout=30)
    assert "Parado." in salida
    assert proceso.returncode == 0


def test_la_serpiente_dice_que_necesita_una_terminal(tmp_path):
    ruta = tmp_path / "serpiente.py"
    ruta.write_text(plantilla("serpiente").rellenar("", archivo="serpiente.py")[0], encoding="utf-8")
    resultado = correr(ruta)
    assert resultado.returncode == 1
    assert "terminal de verdad" in resultado.stdout
    assert "python3 serpiente.py" in resultado.stdout
    assert "pip" not in plantilla("serpiente").codigo  # no se pide instalar nada de nadie


# ----------------------------------------------------------------------
# Lo que se pide además: «del 1 al 50», «de 20 caracteres», «de media hora»
# ----------------------------------------------------------------------
def _elegido(frase):
    pedido = entender_pedido(frase) or entender_pedido(frase, relajado=True)
    assert pedido is not None, frase
    programa = programa_para(pedido)
    assert isinstance(programa, Programa), programa
    return programa


@pytest.mark.parametrize("frase, clave, detalle", [
    ("hazme un juego de adivinar el número del 1 al 50 con 7 intentos", "adivina", "del 1 al 50, con 7 intentos"),
    ("crea un juego de adivinar el número del uno al mil", "adivina", "del 1 al 1000, con 11 intentos"),
    ("créame un generador de contraseñas de 20 caracteres", "contrasenas", "5 contraseñas de 20 caracteres"),
    ("créame un temporizador de 1 hora y 30 minutos", "temporizador", "de 1 hora y 30 minutos"),
    ("crea un programa temporizador de media hora", "temporizador", "de 30 minutos"),
    ("hazme un escáner de puertos para 192.168.1.1 de los puertos del 20 al 80", "escaner",
     "para 192.168.1.1, puertos del 20 al 80"),
    ("crea un servidor web en el puerto 8080", "servidor", "en el puerto 8080"),
    ("hazme un juego de dados con 3 dados de 20 caras", "dados", "3 de 20 caras"),
    ("crea un pomodoro de 50 minutos de trabajo y 10 de descanso", "pomodoro",
     "50 minutos de trabajo y 10 de descanso, 4 veces"),
    ("crea un programa de la tabla del 9", "tabla", "del 9"),
    ("créame una copia de seguridad de la carpeta fotos", "copia", "de la carpeta fotos"),
])
def test_lo_que_se_pide_ademas_rellena_el_programa(frase, clave, detalle):
    programa = _elegido(frase)
    assert programa.plantilla is not None and programa.plantilla.clave == clave
    assert programa.detalle == detalle


def test_lo_pedido_llega_al_codigo(tmp_path):
    programa = _elegido("crea un juego de adivinar el número del 1 al 10 con 3 intentos")
    codigo = programa.codigo("adivina.py")
    assert "MINIMO = 1" in codigo and "MAXIMO = 10" in codigo and "INTENTOS = 3" in codigo
    ruta = tmp_path / "adivina.py"
    ruta.write_text(codigo, encoding="utf-8")
    resultado = correr(ruta, entrada="5\n5\n5\n")
    assert "del 1 al 10. Tienes 3 intentos" in resultado.stdout


def test_los_numeros_con_letras_pasan_a_cifras():
    assert cifras("del uno al cincuenta") == "del 1 al 50"
    assert cifras("con veinte intentos") == "con 20 intentos"
    assert cifras("media hora") == "media hora"
    assert llano("¿Escáner de PUERTOS?") == "escaner de puertos"


def test_buscar_plantilla_por_nombre_y_por_pistas():
    assert buscar_plantilla("una calculadora cientifica").clave == "calculadora"
    assert buscar_plantilla("tres en raya").clave == "tres_en_raya"
    assert buscar_plantilla("que escanee los puertos").clave == "escaner"
    assert buscar_plantilla("que mire los puertos") is None  # una pista sola no basta...
    assert buscar_plantilla("que mire los puertos", con_pistas=True).clave == "escaner"  # ...salvo si se pide


# ----------------------------------------------------------------------
# Programas hechos a partir de lo que se describe
# ----------------------------------------------------------------------
#: (descripción, nombre del archivo, lo que se escribe al ejecutarlo, lo que tiene que salir)
_DESCRITOS = [
    ("pida el nombre y salude", "saludo", "Ana\n", "¡Hola, Ana!"),
    ("pida dos números y muestre la suma", "suma", "7\n2\n", "La suma es 9"),
    ("pida dos números y haga todas las operaciones", "calculos", "7\n2\n",
     "La suma es 9\nLa resta es 5\nEl producto es 14\nLa división es 3,5"),
    ("pida dos números y realice la multiplicación", "producto", "6\n7\n", "El producto es 42"),
    ("pida un número y diga si es par", "par_o_impar", "4\n", "Es par"),
    ("pida un número y diga si es primo", "primo", "9\n", "No es primo"),
    ("cuente del 1 al 5", "contar", "", "1\n2\n3\n4\n5"),
    ("muestre los números pares del 1 al 10", "contar", "", "2\n4\n6\n8\n10"),
    ("muestre la tabla del 7", "tabla_del_7", "", "7 x 10 = 70"),
    ("pida una palabra y la muestre al revés", "al_reves", "hola\n", "aloh"),
    ("pida la edad y diga si es mayor de edad", "mayor_de_edad", "15\n", "Eres menor de edad"),
    ("pida tres números y muestre la media", "media", "1\n2\n6\n", "La media es 3"),
    ("pida tres notas y muestre la media", "media", "5\n6\n10\n", "La media es 7"),
    ("pida un número y muestre el doble y el triple", "doble", "5\n", "El doble es 10\nEl triple es 15"),
    ("pida una frase y diga cuántas palabras tiene", "palabras", "uno dos tres\n", "Tiene 3 palabras"),
    ("pida un año y diga si es bisiesto", "bisiesto", "2024\n", "Es bisiesto"),
    ("salude 3 veces", "saludo", "", "¡Hola!\n¡Hola!\n¡Hola!"),
    ("diga hola mundo", "mensaje", "", "Hola mundo"),
    ("pida un número y si es par muestre par, si no muestre impar", "programa", "3\n", "Impar"),
    ("pida dos números enteros por teclado y muestre la suma", "suma", "1\n1\n", "La suma es 2"),
    # Dicho como se habla: «que *me* pida *mi* nombre», «que me diga la hora».
    ("me pida mi nombre y me salude", "saludo", "Ana\n", "¡Hola, Ana!"),
    ("me diga la hora", "hora", "", ":"),
    # Fórmulas que se saben: pide lo que falta, calcula y lo enseña redondeado.
    ("calcule el área de un círculo", "area", "5\n", "El área del círculo es 78,54"),
    ("calcule el área de un triángulo", "area", "3\n4\n", "El área del triángulo es 6"),
    ("calcule el perímetro de un rectángulo", "perimetro", "2\n3\n", "El perímetro del rectángulo es 10"),
    ("calcule el volumen de un cubo", "volumen", "3\n", "El volumen del cubo es 27"),
    ("calcule el IMC", "imc", "70\n1,75\n", "El IMC es 22,86"),
    ("pase de grados celsius a fahrenheit", "fahrenheit", "100\n", "En grados Fahrenheit son 212"),
    ("pase de kilómetros a millas", "millas", "10\n", "En millas son 6,21"),
    ("calcule el precio con IVA", "total", "100\n", "Con IVA son 121"),
    ("pida el precio y aplique un descuento", "precio_final", "80\n25\n", "El precio final es 60"),
    ("calcule la propina", "propina", "50\n10\n", "La propina es 5"),
]


@pytest.mark.parametrize("texto, nombre, entrada, esperado", _DESCRITOS, ids=[d[0] for d in _DESCRITOS])
def test_lo_descrito_se_convierte_en_un_programa_que_funciona_solo(texto, nombre, entrada, esperado, tmp_path):
    hecha = describir(texto)
    assert hecha.entendida, hecha.no_entendido
    assert hecha.nombre == nombre
    programa = programa_de_lineas(hecha.lineas, texto, hecha.nombre, hecha.traduccion)
    ruta = tmp_path / programa.archivo
    codigo = programa.codigo(str(ruta))
    no_usa_el_transpilador(codigo)
    ruta.write_text(codigo, encoding="utf-8")
    resultado = correr(ruta, entrada=entrada)
    assert resultado.returncode == 0, resultado.stderr
    assert esperado in resultado.stdout


def test_un_programa_descrito_que_guarda_en_un_archivo(tmp_path):
    programa = programa_para(entender_pedido("crea un programa que pida un nombre y lo guarde en agenda.txt"))
    assert programa.en_espanol == ["pide el nombre", "guarda nombre en agenda.txt"]
    ruta = tmp_path / programa.archivo
    ruta.write_text(programa.codigo(str(ruta)), encoding="utf-8")
    assert correr(ruta, entrada="Ana\n").returncode == 0
    assert (tmp_path / "agenda.txt").read_text(encoding="utf-8").strip() == "Ana"


def test_lo_descrito_se_escribe_en_espanol_telegrafico():
    assert describir("pida el nombre y salude").lineas == ["pide el nombre", 'muestra "¡Hola, " + nombre + "!"']
    assert describir("cuente del 1 al 10").lineas == ["para cada n de 1 a 10 muestra n"]
    lineas = describir("pida dos números y muestre la suma").lineas
    assert lineas == ["pide el primer número como número", "pide el segundo número como número",
                      "suma vale primer número más segundo número", 'muestra "La suma es" suma']


def test_lo_que_no_se_entiende_se_dice_y_no_se_pierde():
    hecha = describir("vuele")
    assert not hecha.entendida
    assert hecha.no_entendido == ["vuele"]
    hecha = describir("pida el nombre y haga magia negra")
    assert not hecha.entendida
    assert hecha.no_entendido == ["haga magia negra"]


def test_el_tiempo_y_las_repeticiones():
    lineas = describir("muestre la hora cada segundo").lineas
    assert lineas[0] == "repite siempre:" and "espera 1 segundo" in "\n".join(lineas) and lineas[-1] == "fin"
    lineas = describir("cuente hacia atrás desde 3").lineas
    assert lineas[0] == "para cada n de 3 a 0:" and lineas[-1] == "fin"


def test_verbos_en_cualquier_forma():
    assert verbo_de("pida") == "pide"
    assert verbo_de("diga") == "di"
    assert verbo_de("muéstrelo") == "muestra"
    assert verbo_de("guardarlo") == "guarda"
    assert verbo_de("realice") == "realiza"
    assert verbo_de("número") == ""


# ----------------------------------------------------------------------
# Reconocer que se pide un programa
# ----------------------------------------------------------------------
def test_se_reconoce_el_pedido_de_un_programa():
    pedido = entender_pedido("créame un programa en python que pida el nombre y salude")
    assert pedido.cosa == "programa"
    assert pedido.descripcion == "pida el nombre y salude"
    assert not pedido.archivo and not pedido.carpeta and not pedido.bloque


def test_el_nombre_y_la_carpeta_se_dicen_como_sea():
    pedido = entender_pedido("crea un programa llamado mi juego que diga hola")
    assert pedido.archivo == "mi juego" and pedido.descripcion == "diga hola"
    pedido = entender_pedido("crea el programa hola.py en la carpeta proyectos que cuente del 1 al 3")
    assert (pedido.archivo, pedido.carpeta, pedido.descripcion) == ("hola.py", "proyectos", "cuente del 1 al 3")
    pedido = entender_pedido("crea en la carpeta proyectos un programa que salude")
    assert pedido.carpeta == "proyectos" and pedido.descripcion == "salude"
    pedido = entender_pedido("hazme el script herramientas/limpiar.py que borre la carpeta tmp")
    assert (pedido.carpeta, pedido.archivo) == ("herramientas", "limpiar.py")
    assert entender_pedido("crea el programa saludo.py:").bloque


@pytest.mark.parametrize("frase", [
    "crea juego.py",  # un archivo vacío con ese nombre
    "crea la carpeta prueba, crea 1.txt",
    "crea una lista",
    "haz una copia de seguridad de fotos",
    "muestra hola",
    "crea la carpeta programas",
])
def test_lo_que_no_es_pedir_un_programa_no_se_toca(frase):
    assert entender_pedido(frase) is None
    assert entender_pedido(frase, relajado=True) is None


def test_sin_decir_programa_solo_vale_si_se_nombra_uno_del_catalogo():
    assert entender_pedido("créame una calculadora") is None
    assert entender_pedido("créame una calculadora", relajado=True) is not None
    assert entender_pedido("crea una agenda", relajado=True) is not None
    assert entender_pedido("haz una calculadora", relajado=True) is None  # «haz» a secas es otra cosa


def test_si_falta_algo_se_pregunta():
    pregunta = programa_para(entender_pedido("hazme un juego"))
    assert isinstance(pregunta, Pregunta) and pregunta.tipo == "juego"
    assert "el ahorcado" in pregunta.ejemplos
    pregunta = programa_para(entender_pedido("crea un programa"))
    assert isinstance(pregunta, Pregunta) and pregunta.tipo == "descripcion"
    pregunta = programa_para(entender_pedido("crea un programa que vuele"))
    assert isinstance(pregunta, Pregunta) and pregunta.tipo == "no_entendido"
    assert pregunta.no_entendido == ["vuele"]


@pytest.mark.parametrize("frase, clave", [
    ("créame un programa que escanee los puertos de 192.168.1.1", "escaner"),
    ("hazme un programa que ordene los archivos de la carpeta descargas", "organizador"),
    ("crea una app para controlar mis gastos", "gastos"),
    ("hazme un juego del ahorcado", "ahorcado"),
    ("quiero que me hagas un programa para apuntar tareas pendientes", "tareas"),
    ("crea un programa que guarde los contactos", "agenda"),
    ("crea un programa que pida un nombre y lo guarde en agenda.txt", None),  # el nombre de un archivo no es una agenda
])
def test_se_elige_el_programa_del_catalogo_que_toca(frase, clave):
    resultado = programa_para(entender_pedido(frase))
    if clave is None:
        assert getattr(resultado, "plantilla", None) is None
    else:
        assert resultado.plantilla is not None and resultado.plantilla.clave == clave


@pytest.mark.parametrize("frase, archivo, primera_linea", [
    ("creame un software en python que me diga la hora", "hora.py", "muestra la hora"),
    ("quiero un programa que me diga si un numero es par o impar", "par_o_impar.py", "pide un número"),
    ("hazme un programa en python para calcular el area de un circulo", "area.py", "pide el radio como número"),
    ("crea un programa que me pida mi nombre y me salude", "saludo.py", "pide el nombre"),
    ("crea un programa que muestre los archivos", "archivos.py", "muestra los archivos"),
])
def test_pedidos_dichos_como_se_habla(frase, archivo, primera_linea):
    programa = programa_para(entender_pedido(frase))
    assert isinstance(programa, Programa), programa
    assert programa.archivo == archivo
    assert programa.en_espanol[0] == primera_linea


def test_la_descripcion_se_cuenta_como_se_pidio():
    programa = programa_para(entender_pedido("hazme un programa para calcular el area de un circulo"))
    assert programa.descripcion == "un programa para calcular el area de un circulo"


def test_nombres_de_archivo_sencillos():
    assert nombre_de_archivo("Mi juego") == "Mi_juego.py"
    assert nombre_de_archivo("canción.py") == "cancion.py"
    assert nombre_de_archivo("«hola»") == "hola.py"
    assert nombre_de_archivo("???") == "programa.py"


def test_nunca_se_pisa_un_archivo(tmp_path):
    ruta = tmp_path / "hola.py"
    assert ruta_libre(str(ruta)) == str(ruta)
    ruta.write_text("", encoding="utf-8")
    assert ruta_libre(str(ruta)) == str(tmp_path / "hola_2.py")
    (tmp_path / "hola_2.py").write_text("", encoding="utf-8")
    assert ruta_libre(str(ruta)) == str(tmp_path / "hola_3.py")


def test_escribir_el_programa_crea_la_carpeta_y_lo_deja_listo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    pedido = entender_pedido("crea en la carpeta proyectos/nuevos el programa contar.py que cuente del 1 al 3")
    creado = escribir_programa(programa_para(pedido), pedido)
    assert creado.carpeta_nueva and creado.ruta == os.path.join("proyectos", "nuevos", "contar.py")
    assert os.stat(creado.ruta).st_mode & stat.S_IXUSR
    with open(creado.ruta, encoding="utf-8", newline="") as archivo:
        assert "\r" not in archivo.read()
    assert correr(os.path.abspath(creado.ruta)).stdout.split() == ["1", "2", "3"]


# ----------------------------------------------------------------------
# Pasar a Python lo que se dice en español (para que funcione solo)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("titulo", [
    'Con """ comillas triples',
    "Termina en comillas \"",
    "Con barras \\ y \\n que no son saltos",
    "''' simples también",
])
def test_la_cabecera_admite_cualquier_texto(titulo):
    codigo = programa_python("print('hola')", titulo=titulo, explicacion=titulo, en_espanol='muestra "%s"' % titulo)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        arbol = ast.parse(codigo)
    explicacion = ast.get_docstring(arbol)
    assert explicacion.splitlines()[0] == titulo
    assert 'muestra "%s"' % titulo in explicacion


def test_el_programa_exportado_lleva_solo_las_ayudas_que_usa(tmp_path):
    traduccion = traducir("pide la edad como número\nsi edad mayor que 17 muestra \"mayor\" si no muestra \"menor\"")
    codigo = programa_python(traduccion.codigo, titulo="Edad")
    no_usa_el_transpilador(codigo)
    assert "def pedir_numero" in codigo or "pedir" in codigo
    assert "def puertos_abiertos" not in codigo  # nada de lo que no usa
    ruta = tmp_path / "edad.py"
    ruta.write_text(codigo, encoding="utf-8")
    assert correr(ruta, entrada="30\n").stdout.strip().endswith("mayor")


def test_lo_que_solo_funciona_dentro_del_transpilador_no_se_exporta():
    with pytest.raises(NoSePuedeExportar):
        programa_python(traducir("ejecuta hola.es").codigo)


# ----------------------------------------------------------------------
# Entender frases libres
# ----------------------------------------------------------------------
def test_ver_mis_puertos_cercanos_son_los_puertos_abiertos():
    encontrada = interpretar("quiero ver mis puertos cercanos", traducir)
    assert encontrada is not None
    assert "_es.puertos_abiertos()" in encontrada[1].codigo


@pytest.mark.parametrize("frase, trozo", [
    ("enséñame los puertos", "puertos_abiertos"),
    ("¿qué programas hay abiertos?", "programas_abiertos"),
    ("quiero ver mis archivos", "listdir"),
    ("¿me creas la carpeta fotos?", "makedirs('fotos'"),
    ("quiero que crees la carpeta música", "makedirs('música'"),
])
def test_frases_libres_que_se_entienden(frase, trozo):
    encontrada = interpretar(frase, traducir)
    assert encontrada is not None, frase
    assert trozo in encontrada[1].codigo


def test_lo_que_va_entre_comillas_no_se_reinterpreta():
    assert interpretar('muestra "quiero ver mis puertos"', traducir) is None


def test_las_reescrituras_son_pocas_y_sin_repetir():
    todas = reescrituras("quiero ver mis puertos cercanos")
    assert "muestra los puertos cercanos" in todas
    assert len(todas) == len(set(todas)) <= 40


def test_lo_que_no_existe_no_se_da_por_entendido():
    assert interpretar("vuela muy alto", traducir) is None


# ----------------------------------------------------------------------
# Aprender: «cuando diga X, haz Y» y «apréndelo»
# ----------------------------------------------------------------------
@pytest.mark.parametrize("frase, esperado", [
    ("cuando diga buenos días, haz muestra la hora", ("buenos días", "muestra la hora")),
    ("Cuando te diga limpia, borra la carpeta tmp", None),  # sin «haz»: no es enseñar
    ("si digo «hola equipo» quiero decir muestra la fecha", ("hola equipo", "muestra la fecha")),
    ('"a trabajar" significa "crea la carpeta trabajo"', ("a trabajar", "crea la carpeta trabajo")),
    ("muestra la hora", None),
])
def test_ensenanza(frase, esperado):
    assert ensenanza(frase) == esperado


def test_se_puede_aprender_una_orden_con_palabras_sueltas_pero_no_un_nombre_que_no_existe():
    assert se_puede_hacer(traducir("muestra hola"))
    assert not se_puede_hacer(traducir("xyzzy"))
    assert se_puede_hacer(traducir("muestra x"), conocidos=["x"])


def test_la_memoria_guarda_lo_aprendido(tmp_path):
    ruta = str(tmp_path / "memoria.json")
    memoria = Memoria(ruta)
    memoria.guardar()
    assert "aprendido" not in json.loads(open(ruta, encoding="utf-8").read())  # solo si hay algo
    assert memoria.aprender("¿Buenos días?", "muestra la hora") == "Buenos días"
    memoria.aprender("buenos dias", "muestra hola")  # lo mismo dicho de otra manera: se cambia
    memoria.guardar()
    assert json.loads(open(ruta, encoding="utf-8").read())["aprendido"] == {"buenos dias": "muestra hola"}
    otra = Memoria(ruta)
    assert otra.aprendida("¡BUENOS DÍAS!") == "muestra hola"
    assert otra.olvidar_frase("buenos días") == ("buenos dias", "muestra hola")
    assert otra.aprendida("buenos días") is None


def test_ensenar_en_la_consola():
    consola, salida = consola_de_prueba()
    assert consola.procesar("cuando diga buenos días, haz muestra hola") == 0
    assert "Aprendido: cuando digas «buenos días», haré «muestra hola»." in salida.getvalue()
    salida.truncate(0), salida.seek(0)
    assert consola.procesar("¡Buenos días!") == 0
    assert salida.getvalue() == "hola\n"


def test_no_se_aprende_lo_que_no_se_entiende():
    consola, salida = consola_de_prueba()
    assert consola.procesar("cuando diga hola equipo, haz blablá cosa rara") == 1
    assert "no lo puedo aprender" in salida.getvalue()
    assert not consola.charla.memoria.aprendido


def test_aprendelo_despues_de_decirlo_de_otra_manera():
    consola, salida = consola_de_prueba()
    assert consola.procesar("xyzzy plugh") == 1
    assert consola.procesar("muestra 42") == 0
    assert consola.procesar("apréndelo") == 0
    assert "Aprendido: cuando digas «xyzzy plugh», haré «muestra 42»." in salida.getvalue()
    salida.truncate(0), salida.seek(0)
    assert consola.procesar("xyzzy plugh") == 0
    assert salida.getvalue() == "42\n"


def test_aprendelo_sin_nada_que_aprender():
    consola, salida = consola_de_prueba()
    assert consola.procesar("apréndelo") == 1
    assert "No sé qué tengo que aprender" in salida.getvalue()


def test_lo_aprendido_se_recuerda_y_se_olvida():
    consola, salida = consola_de_prueba()
    consola.procesar("cuando diga a trabajar, haz muestra 7")
    salida.truncate(0), salida.seek(0)
    consola.procesar("¿qué recuerdas?")
    assert "«a trabajar» quiere decir «muestra 7»" in salida.getvalue()
    salida.truncate(0), salida.seek(0)
    assert consola.procesar("olvida lo de a trabajar") == 0
    assert "Olvidado: «a trabajar» ya no quiere decir «muestra 7»." in salida.getvalue()
    assert consola.charla.memoria.aprendida("a trabajar") is None


# ----------------------------------------------------------------------
# En la consola: se crea el archivo, nunca se enseña el código
# ----------------------------------------------------------------------
def _sin_codigo(texto):
    for trozo in ("def ", "import ", "print(", "input(", "_es.", "#!/usr/bin/env"):
        assert trozo not in texto


def test_dicho_de_otra_manera_se_hace_y_no_se_guarda_como_variable():
    consola, salida = consola_de_prueba()
    assert consola.procesar("pon la fecha de hoy") == 0
    assert salida.getvalue().count("/") == 2  # «21/12/2026», no «Guardado: fecha de hoy vale…»
    assert not any("fecha" in nombre for nombre in consola.python.ns)
    salida.truncate(0), salida.seek(0)
    assert consola.procesar("saca un número al azar del 1 al 6") == 0
    assert salida.getvalue().strip() in {"1", "2", "3", "4", "5", "6"}


def test_lo_que_habla_de_lo_de_antes_sigue_usando_el_tema():
    consola, salida = consola_de_prueba()
    for orden in ("la lista vale 3, 1, 2", "ordénala", "muestra la lista", "el número vale 7", "¿es primo?"):
        assert consola.procesar(orden) == 0
    assert salida.getvalue() == "[1, 2, 3]\nSí.\n"


def test_crear_un_programa_desde_la_consola(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba(["Ana"])
    assert consola.procesar("créame un programa que pida el nombre y salude") == 0
    texto = salida.getvalue()
    assert "He creado saludo.py, un programa que pida el nombre y salude." in texto
    assert "Para usarlo: ejecuta saludo.py" in texto
    _sin_codigo(texto)
    assert (tmp_path / "saludo.py").exists()
    assert correr(tmp_path / "saludo.py", entrada="Eva\n").stdout.endswith("¡Hola, Eva!\n")
    salida.truncate(0), salida.seek(0)
    assert consola.procesar("pruébalo") == 0  # se pone en marcha aquí mismo, con lo que se escribe
    assert salida.getvalue() == "¡Hola, Ana!\n"


def test_crear_un_juego_preguntando_cual(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    assert consola.procesar("hazme un juego") == 0
    assert "¿Qué juego quieres?" in salida.getvalue()
    assert consola.procesar("el ahorcado") == 0
    assert "He creado ahorcado.py, el juego del ahorcado." in salida.getvalue()
    assert (tmp_path / "ahorcado.py").exists()


def test_crear_un_programa_preguntando_que_hace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    assert consola.procesar("crea un programa") == 0
    assert "¿Qué tiene que hacer el programa?" in salida.getvalue()
    assert consola.procesar("que cuente del 1 al 3") == 0
    assert "He creado contar.py" in salida.getvalue()
    assert correr(tmp_path / "contar.py").stdout.split() == ["1", "2", "3"]


def test_crear_en_una_carpeta_y_sin_pisar_lo_que_hay(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    assert consola.procesar("crea en la carpeta proyectos el programa contar.py que cuente del 1 al 3") == 0
    assert "He creado la carpeta proyectos." in salida.getvalue()
    assert consola.procesar("crea en la carpeta proyectos el programa contar.py que cuente del 1 al 3") == 0
    assert "Ya había un proyectos/contar.py" in salida.getvalue().replace(os.sep, "/")
    assert sorted(os.listdir(tmp_path / "proyectos")) == ["contar.py", "contar_2.py"]


def test_crear_un_programa_del_catalogo_sin_decir_programa(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    assert consola.procesar("créame una calculadora") == 0
    assert "He creado calculadora.py, una calculadora" in salida.getvalue()
    _sin_codigo(salida.getvalue())


def test_lo_que_no_sabe_hacer_lo_dice_y_no_crea_nada(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    assert consola.procesar("crea un programa que vuele") == 1
    assert "No sé hacer todavía esta parte: «vuele»." in salida.getvalue()
    assert os.listdir(tmp_path) == []


def test_crear_un_programa_escribiendo_sus_lineas(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba(["pide n como número", "muestra n por 2", ""])
    assert consola.procesar("crea el programa doble.py:") == 0
    assert "He creado doble.py" in salida.getvalue()
    _sin_codigo(salida.getvalue())
    assert correr(tmp_path / "doble.py", entrada="21\n").stdout.strip().endswith("42")


def test_guardar_lo_que_llevamos_como_programa_de_python(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, salida = consola_de_prueba()
    consola.procesar("x vale 5")
    consola.procesar("muestra x por 2")
    assert consola.procesar("guarda esto como programa diez.py") == 0
    assert "He creado diez.py: lo que llevamos (2 órdenes), en Python." in salida.getvalue()
    _sin_codigo(salida.getvalue())
    assert correr(tmp_path / "diez.py").stdout == "10\n"


def test_crear_archivos_sigue_siendo_crear_archivos(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    consola, _ = consola_de_prueba()
    assert consola.procesar("crea la carpeta prueba, crea 1.txt") == 0
    assert sorted(os.listdir(tmp_path)) == ["1.txt", "prueba"]
    assert consola.procesar("crea juego.py") == 0
    assert (tmp_path / "juego.py").read_text(encoding="utf-8") == ""


def test_programa_como_nombre_de_variable_sigue_valiendo():
    consola, salida = consola_de_prueba()
    assert consola.procesar("programa vale 5") == 0
    assert consola.procesar("muestra programa") == 0
    assert salida.getvalue() == "5\n"
