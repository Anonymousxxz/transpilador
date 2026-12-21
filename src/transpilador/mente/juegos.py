"""Juegos que se pueden crear: adivinar el número, el ahorcado, piedra, papel
o tijera, tres en raya, preguntas, dados, sorteo y la serpiente.

Como en :mod:`.herramientas`, son plantillas de :class:`string.Template`.
"""

ADIVINA = r'''#!/usr/bin/env python3
"""${titulo}

El ordenador piensa un número del ${minimo} al ${maximo} y tú tienes que
adivinarlo en ${intentos} intentos como mucho. Te dice si es más grande o más
pequeño.
"""

import random

MINIMO = ${minimo}
MAXIMO = ${maximo}
INTENTOS = ${intentos}


def pedir_numero(mensaje):
    while True:
        texto = input(mensaje).strip()
        try:
            return int(texto)
        except ValueError:
            print("Escribe un número entero, por favor.")


def jugar():
    secreto = random.randint(MINIMO, MAXIMO)
    print("He pensado un número del %d al %d. Tienes %d intentos." % (MINIMO, MAXIMO, INTENTOS))
    for intento in range(1, INTENTOS + 1):
        numero = pedir_numero("Intento %d: " % intento)
        if numero == secreto:
            print("¡Acertaste en %d %s!" % (intento, "intento" if intento == 1 else "intentos"))
            return True
        print("Es más grande." if numero < secreto else "Es más pequeño.")
    print("Se acabaron los intentos. Era el %d." % secreto)
    return False


def main():
    ganadas = partidas = 0
    while True:
        partidas += 1
        if jugar():
            ganadas += 1
        print("Llevas %d de %d." % (ganadas, partidas))
        if not input("¿Otra partida? (s/n): ").strip().lower().startswith("s"):
            break
    print("¡Gracias por jugar!")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\n¡Hasta luego!")
'''

PIEDRA_PAPEL_TIJERA = r'''#!/usr/bin/env python3
"""${titulo}

Juega contra el ordenador. Escribe piedra, papel o tijera (vale con la primera
letra: «pi», «pa», «t»). La piedra gana a la tijera, la tijera al papel y el
papel a la piedra. Para terminar, escribe «salir».
"""

import random

OPCIONES = ["piedra", "papel", "tijera"]
GANA_A = {"piedra": "tijera", "papel": "piedra", "tijera": "papel"}


def leer_jugada(texto):
    texto = texto.strip().lower()
    if texto.startswith("pi"):
        return "piedra"
    if texto.startswith("pa"):
        return "papel"
    if texto.startswith("t"):
        return "tijera"
    return None


def main():
    tuyos = mios = 0
    print("${titulo}. Escribe piedra, papel o tijera (o «salir»).")
    while True:
        try:
            texto = input("Tu jugada: ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if texto.strip().lower() in ("salir", "fin"):
            break
        jugada = leer_jugada(texto)
        if jugada is None:
            print("Escribe piedra, papel o tijera.")
            continue
        mia = random.choice(OPCIONES)
        print("Yo saco %s." % mia)
        if jugada == mia:
            print("Empate.")
        elif GANA_A[jugada] == mia:
            tuyos += 1
            print("¡Ganas tú!")
        else:
            mios += 1
            print("Gano yo.")
        print("Marcador: tú %d, yo %d." % (tuyos, mios))
    print("Resultado final: tú %d, yo %d. ¡Hasta luego!" % (tuyos, mios))


if __name__ == "__main__":
    main()
'''

AHORCADO = r'''#!/usr/bin/env python3
"""${titulo}

Adivina la palabra letra a letra antes de que se complete el dibujo. Puedes
escribir una letra o la palabra entera.
"""

import random
import unicodedata

PALABRAS = [
    "python", "programa", "ordenador", "teclado", "pantalla", "ventana", "manzana", "elefante", "guitarra",
    "montaña", "biblioteca", "mariposa", "chocolate", "bicicleta", "murciélago", "aventura", "estrella",
    "planeta", "dinosaurio", "tortuga", "girasol", "carretera", "helicóptero", "hamburguesa", "paraguas",
    "calendario", "diccionario", "rompecabezas", "naranja", "frambuesa", "cocodrilo", "pingüino",
    "astronauta", "volcán", "relámpago", "tiburón", "caramelo", "castillo", "pirámide", "telescopio",
]
DIBUJOS = [
    "\n\n\n\n\n=====",
    "\n  |\n  |\n  |\n  |\n=====",
    "  +---+\n  |\n  |\n  |\n  |\n=====",
    "  +---+\n  |   O\n  |\n  |\n  |\n=====",
    "  +---+\n  |   O\n  |   |\n  |\n  |\n=====",
    "  +---+\n  |   O\n  |  /|\\\n  |\n  |\n=====",
    "  +---+\n  |   O\n  |  /|\\\n  |  / \\\n  |\n=====",
]
FALLOS = len(DIBUJOS) - 1


def sin_tildes(texto):
    """«murciélago» → «murcielago» (la ñ se queda: es otra letra)."""
    return "".join(
        c for c in unicodedata.normalize("NFD", texto.replace("ñ", "\0")) if not unicodedata.combining(c)
    ).replace("\0", "ñ")


def jugar():
    palabra = random.choice(PALABRAS)
    llana = sin_tildes(palabra)
    dichas = set()
    fallos = 0
    while fallos < FALLOS:
        print(DIBUJOS[fallos])
        oculta = " ".join(letra if sin_tildes(letra) in dichas else "_" for letra in palabra)
        print("\n  " + oculta + "\n")
        if all(sin_tildes(letra) in dichas for letra in palabra):
            print("¡Ganaste! La palabra era «%s»." % palabra)
            return True
        intento = sin_tildes(input("Letra o palabra: ").strip().lower())
        if not intento:
            continue
        if len(intento) > 1:
            if intento == llana:
                print("¡Ganaste! La palabra era «%s»." % palabra)
                return True
            fallos += 1
            print("No es esa.")
            continue
        if intento in dichas:
            print("Esa letra ya la has dicho.")
            continue
        dichas.add(intento)
        if intento not in llana:
            fallos += 1
            print("La «%s» no está." % intento)
    print(DIBUJOS[fallos])
    print("¡Ahorcado! La palabra era «%s»." % palabra)
    return False


def main():
    print("${titulo}")
    while True:
        jugar()
        if not input("¿Otra? (s/n): ").strip().lower().startswith("s"):
            break


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\n¡Hasta luego!")
'''

TRES_EN_RAYA = r'''#!/usr/bin/env python3
"""${titulo}

Juega contra el ordenador: tú pones las X y él las O. Elige casilla con un
número del 1 al 9, como en el teclado del móvil:

  1 | 2 | 3
  4 | 5 | 6
  7 | 8 | 9
"""

import random

LINEAS = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]


def dibujar(tablero):
    filas = [" %s | %s | %s " % tuple(tablero[i] or str(i + 1) for i in range(f, f + 3)) for f in (0, 3, 6)]
    print("\n" + "\n---+---+---\n".join(filas) + "\n")


def ganador(tablero):
    for a, b, c in LINEAS:
        if tablero[a] and tablero[a] == tablero[b] == tablero[c]:
            return tablero[a]
    return None


def jugada_del_ordenador(tablero):
    libres = [i for i in range(9) if not tablero[i]]
    for ficha in ("O", "X"):  # primero, ganar; si no, que no gane la persona
        for i in libres:
            tablero[i] = ficha
            gana = ganador(tablero) == ficha
            tablero[i] = None
            if gana:
                return i
    if 4 in libres:
        return 4
    esquinas = [i for i in (0, 2, 6, 8) if i in libres]
    return random.choice(esquinas or libres)


def jugar():
    tablero = [None] * 9
    turno = "X"
    while True:
        dibujar(tablero)
        if turno == "X":
            texto = input("Tu casilla (1-9): ").strip()
            if not texto.isdigit() or not 1 <= int(texto) <= 9 or tablero[int(texto) - 1]:
                print("Esa no vale: elige una casilla libre del 1 al 9.")
                continue
            tablero[int(texto) - 1] = "X"
        else:
            casilla = jugada_del_ordenador(tablero)
            tablero[casilla] = "O"
            print("Yo pongo en la %d." % (casilla + 1))
        quien = ganador(tablero)
        if quien or all(tablero):
            dibujar(tablero)
            print("¡Ganas tú!" if quien == "X" else "Gano yo." if quien == "O" else "Empate.")
            return quien
        turno = "O" if turno == "X" else "X"


def main():
    print("${titulo}")
    while True:
        jugar()
        if not input("¿Otra? (s/n): ").strip().lower().startswith("s"):
            break


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\n¡Hasta luego!")
'''

PREGUNTAS = r'''#!/usr/bin/env python3
"""${titulo}

Un juego de preguntas de cultura general. Contesta con la letra de la
respuesta (a, b, c o d). Al final te dice cuántas has acertado.
"""

import random

PREGUNTAS = [
    ("¿Cuál es el planeta más grande del sistema solar?", ["Júpiter", "Saturno", "Tierra", "Neptuno"]),
    ("¿Cuántos lados tiene un hexágono?", ["6", "5", "8", "7"]),
    ("¿Quién escribió «Don Quijote de la Mancha»?", ["Miguel de Cervantes", "Lope de Vega", "Federico García Lorca", "Francisco de Quevedo"]),
    ("¿Cuál es el río más largo de la península ibérica?", ["Tajo", "Ebro", "Duero", "Guadalquivir"]),
    ("¿Qué gas respiran las plantas para hacer la fotosíntesis?", ["Dióxido de carbono", "Oxígeno", "Nitrógeno", "Helio"]),
    ("¿Cuántos huesos tiene el cuerpo de una persona adulta?", ["206", "180", "250", "300"]),
    ("¿En qué año llegó el ser humano a la Luna?", ["1969", "1959", "1975", "1981"]),
    ("¿Cuál es la capital de Australia?", ["Canberra", "Sídney", "Melbourne", "Perth"]),
    ("¿Qué número es primo?", ["13", "15", "21", "27"]),
    ("¿Cuál es el océano más grande?", ["Pacífico", "Atlántico", "Índico", "Ártico"]),
    ("¿Quién pintó «Las meninas»?", ["Velázquez", "Goya", "Picasso", "El Greco"]),
    ("¿Cuál es el metal más ligero?", ["Litio", "Aluminio", "Hierro", "Plomo"]),
    ("¿Cuántos minutos tiene un día?", ["1440", "1200", "3600", "960"]),
    ("¿Qué idioma tiene más hablantes nativos?", ["Chino mandarín", "Inglés", "Español", "Hindi"]),
    ("¿En qué continente está Egipto?", ["África", "Asia", "Europa", "Oceanía"]),
]
CUANTAS = ${cuantas}


def main():
    print("${titulo}: %d preguntas." % min(CUANTAS, len(PREGUNTAS)))
    aciertos = 0
    elegidas = random.sample(PREGUNTAS, min(CUANTAS, len(PREGUNTAS)))
    for numero, (pregunta, respuestas) in enumerate(elegidas, 1):
        correcta = respuestas[0]
        opciones = respuestas[:]
        random.shuffle(opciones)
        print("\n%d. %s" % (numero, pregunta))
        for letra, opcion in zip("abcd", opciones):
            print("   %s) %s" % (letra, opcion))
        while True:
            letra = input("Tu respuesta: ").strip().lower()[:1]
            if letra in ("a", "b", "c", "d"):
                break
            print("Contesta con a, b, c o d.")
        if opciones["abcd".index(letra)] == correcta:
            aciertos += 1
            print("¡Correcto!")
        else:
            print("No: era «%s»." % correcta)
    print("\nHas acertado %d de %d." % (aciertos, len(elegidas)))


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\n¡Hasta luego!")
'''

DADOS = r'''#!/usr/bin/env python3
"""${titulo}

Tira dados. Pulsa Intro para tirar ${cuantos} de ${caras} caras, o escribe
cuántos y de cuántas caras: «3» (tres dados), «2d20» (dos de veinte caras).
Para terminar, escribe «salir».
"""

import random
import re

CUANTOS = ${cuantos}
CARAS = ${caras}


def main():
    print("${titulo}. Intro para tirar (o «salir»).")
    while True:
        try:
            texto = input("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if texto in ("salir", "fin"):
            break
        cuantos, caras = CUANTOS, CARAS
        encontrado = re.fullmatch(r"(\d*)\s*(?:d\s*(\d+))?", texto)
        if not encontrado:
            print("Escribe cuántos dados y de cuántas caras, por ejemplo: 2d6")
            continue
        if encontrado.group(1):
            cuantos = int(encontrado.group(1))
        if encontrado.group(2):
            caras = int(encontrado.group(2))
        if not 1 <= cuantos <= 100 or caras < 2:
            print("Entre 1 y 100 dados, de 2 caras o más.")
            continue
        tiradas = [random.randint(1, caras) for _ in range(cuantos)]
        if cuantos == 1:
            print("Sale %d" % tiradas[0])
        else:
            print("Salen %s (total %d)" % (", ".join(map(str, tiradas)), sum(tiradas)))


if __name__ == "__main__":
    main()
'''

SORTEO = r'''#!/usr/bin/env python3
"""${titulo}

Elige al azar entre varias cosas: nombres, tareas, comidas... Escríbelas
separadas por comas, o una en cada línea (y una línea vacía para acabar).
"""

import random


def leer_opciones():
    primera = input("Opciones: ").strip()
    if "," in primera:
        return [o.strip() for o in primera.split(",") if o.strip()]
    opciones = [primera] if primera else []
    while True:
        try:
            linea = input("Otra (o Intro para acabar): ").strip()
        except EOFError:
            break
        if not linea:
            break
        opciones.append(linea)
    return opciones


def main():
    print("${titulo}")
    try:
        opciones = leer_opciones()
    except (EOFError, KeyboardInterrupt):
        print()
        return
    if not opciones:
        print("No hay nada entre lo que elegir.")
        return
    print("Ha salido: %s" % random.choice(opciones))
    if len(opciones) > 2:
        mezcladas = opciones[:]
        random.shuffle(mezcladas)
        print("Y en orden al azar: %s" % ", ".join(mezcladas))


if __name__ == "__main__":
    main()
'''

SERPIENTE = r'''#!/usr/bin/env python3
"""${titulo}

El juego de la serpiente en la terminal: muévela con las flechas, come las
estrellas (*) y no choques con los bordes ni contigo misma. «q» para salir.
Usa el módulo curses de Python (viene con Python en Linux y macOS).
"""

import random
import sys

try:
    import curses
except ImportError:
    curses = None

VELOCIDAD = ${velocidad}  # milésimas de segundo entre cada paso (menos: más rápida)


def jugar(pantalla):
    curses.curs_set(0)
    pantalla.timeout(VELOCIDAD)
    alto, ancho = pantalla.getmaxyx()
    if alto < 10 or ancho < 30:
        return None
    serpiente = [(alto // 2, ancho // 2 - i) for i in range(3)]
    direccion = (0, 1)
    comida = None
    puntos = 0
    giros = {curses.KEY_UP: (-1, 0), curses.KEY_DOWN: (1, 0), curses.KEY_LEFT: (0, -1), curses.KEY_RIGHT: (0, 1)}
    while True:
        if comida is None:
            libres = [(y, x) for y in range(2, alto - 1) for x in range(1, ancho - 1) if (y, x) not in serpiente]
            comida = random.choice(libres)
        pantalla.erase()
        pantalla.border()
        pantalla.addstr(0, 2, " Puntos: %d " % puntos)
        pantalla.addstr(comida[0], comida[1], "*")
        for i, (y, x) in enumerate(serpiente):
            pantalla.addstr(y, x, "@" if i == 0 else "o")
        tecla = pantalla.getch()
        if tecla in (ord("q"), ord("Q")):
            return puntos
        nueva = giros.get(tecla)
        if nueva and (nueva[0] != -direccion[0] or nueva[1] != -direccion[1]):
            direccion = nueva
        cabeza = (serpiente[0][0] + direccion[0], serpiente[0][1] + direccion[1])
        if not (1 <= cabeza[0] < alto - 1 and 1 <= cabeza[1] < ancho - 1) or cabeza in serpiente:
            return puntos
        serpiente.insert(0, cabeza)
        if cabeza == comida:
            puntos += 1
            comida = None
        else:
            serpiente.pop()


def main():
    if curses is None:
        print("Este juego necesita el módulo curses de Python, que en este sistema no viene incluido.")
        return 1
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("La serpiente se juega en una terminal de verdad: abre una y escribe  python3 ${archivo}")
        return 1
    try:
        puntos = curses.wrapper(jugar)
    except curses.error:
        print("La ventana de la terminal es demasiado pequeña para jugar.")
        return 1
    if puntos is None:
        print("La ventana de la terminal es demasiado pequeña para jugar.")
        return 1
    print("¡Fin! Has conseguido %d puntos." % puntos)
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''
