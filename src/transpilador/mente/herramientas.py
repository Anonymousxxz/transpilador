"""Programas útiles que se pueden crear: calculadora, temporizador, escáner de
puertos, servidor web, lista de tareas, organizador de archivos...

Cada uno es un programa de Python completo, escrito a mano, que funciona solo
con lo que trae Python. Son plantillas de :class:`string.Template`: lo que va
entre ``${...}`` se rellena con lo que se haya pedido («de 5 minutos», «en el
puerto 8080»...). Un ``$$`` es un ``$`` de verdad.
"""

CALCULADORA = r'''#!/usr/bin/env python3
"""${titulo}

Escribe una cuenta y te digo el resultado: 2 + 3 * 4, (10 - 4) / 3, 2 ^ 10,
raiz(81), 15 % 4... Los decimales pueden llevar coma (3,5) y «ans» es el
último resultado. Para terminar, escribe «salir».
"""

import ast
import math
import operator

OPERACIONES = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
FUNCIONES = {
    "raiz": math.sqrt, "sqrt": math.sqrt, "sen": math.sin, "sin": math.sin, "cos": math.cos,
    "tan": math.tan, "log": math.log10, "ln": math.log, "abs": abs, "redondea": round, "round": round,
}
CONSTANTES = {"pi": math.pi, "e": math.e}


class NoEntiendo(Exception):
    """La cuenta tiene algo que no es un número ni una operación."""


def preparar(cuenta):
    """«3,5 x 2 ^ 3» → «3.5 * 2 ** 3» (lo que entiende Python)."""
    import re

    texto = cuenta.lower().replace("^", "**").replace("×", "*").replace("÷", "/").replace("raíz", "raiz")
    texto = re.sub(r"(?<=\d),(?=\d)", ".", texto)
    texto = re.sub(r"(?<=[\d)\s])x(?=[\d(\s])", "*", texto)
    return texto


def evaluar(nodo, anterior):
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)) and not isinstance(nodo.value, bool):
        return nodo.value
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in OPERACIONES:
        izquierda = evaluar(nodo.left, anterior)
        derecha = evaluar(nodo.right, anterior)
        if isinstance(nodo.op, ast.Pow) and abs(derecha) > 10000:
            raise NoEntiendo("esa potencia es demasiado grande")
        return OPERACIONES[type(nodo.op)](izquierda, derecha)
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, (ast.UAdd, ast.USub)):
        valor = evaluar(nodo.operand, anterior)
        return valor if isinstance(nodo.op, ast.UAdd) else -valor
    if isinstance(nodo, ast.Name):
        if nodo.id == "ans":
            return anterior
        if nodo.id in CONSTANTES:
            return CONSTANTES[nodo.id]
        raise NoEntiendo("no sé qué es «%s»" % nodo.id)
    if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id in FUNCIONES:
        return FUNCIONES[nodo.func.id](*[evaluar(argumento, anterior) for argumento in nodo.args])
    raise NoEntiendo("eso no es una cuenta")


def calcular(cuenta, anterior=0):
    """El resultado de una cuenta escrita como texto (sin ejecutar nada más)."""
    try:
        arbol = ast.parse(preparar(cuenta), mode="eval")
    except SyntaxError:
        raise NoEntiendo("no entiendo esa cuenta") from None
    return evaluar(arbol.body, anterior)


def bonito(numero):
    """3.0 → «3»; 3.25 → «3,25»."""
    if isinstance(numero, float) and numero.is_integer() and abs(numero) < 1e15:
        numero = int(numero)
    if isinstance(numero, float):
        return ("%.10g" % numero).replace(".", ",")
    return str(numero)


def main():
    print("${titulo}. Escribe una cuenta (o «salir» para terminar).")
    anterior = 0
    while True:
        try:
            cuenta = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not cuenta:
            continue
        if cuenta.lower() in ("salir", "fin", "adios", "adiós", "exit", "quit"):
            break
        try:
            anterior = calcular(cuenta, anterior)
            print("=", bonito(anterior))
        except ZeroDivisionError:
            print("No se puede dividir entre cero.")
        except NoEntiendo as error:
            print("Error:", error)
        except (ValueError, TypeError, OverflowError):
            print("Error: esa operación no tiene resultado (por ejemplo, la raíz de un número negativo).")
    print("¡Hasta luego!")


if __name__ == "__main__":
    main()
'''

CONTRASENAS = r'''#!/usr/bin/env python3
"""${titulo}

Crea contraseñas seguras al azar, con minúsculas, mayúsculas, números y
símbolos. Usa el módulo «secrets» de Python, que está pensado para esto.

Uso: python3 ${archivo} [largo] [cuántas]
"""

import secrets
import string
import sys

LARGO = ${largo}
CUANTAS = ${cuantas}
SIMBOLOS = "!@#%&*?-_+=."


def contrasena(largo):
    grupos = [string.ascii_lowercase, string.ascii_uppercase, string.digits, SIMBOLOS]
    todos = "".join(grupos)
    while True:
        clave = [secrets.choice(todos) for _ in range(largo)]
        # Que lleve al menos una letra de cada clase (si cabe).
        if largo < len(grupos) or all(any(c in grupo for c in clave) for grupo in grupos):
            return "".join(clave)


def main():
    largo = int(sys.argv[1]) if len(sys.argv) > 1 else LARGO
    cuantas = int(sys.argv[2]) if len(sys.argv) > 2 else CUANTAS
    if largo < 1 or cuantas < 1:
        print("El largo y el número de contraseñas tienen que ser mayores que cero.")
        return 1
    print("${titulo} (%d caracteres):" % largo)
    for _ in range(cuantas):
        print(contrasena(largo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

TEMPORIZADOR = r'''#!/usr/bin/env python3
"""${titulo}

Cuenta atrás de ${texto_tiempo}. Al acabar avisa con un pitido.
Se le puede decir otro tiempo: python3 ${archivo} 90   ·   5m   ·   1h30m   ·   2:30
Para pararlo antes: Ctrl+C.
"""

import re
import sys
import time

SEGUNDOS = ${segundos}


def formato(segundos):
    horas, resto = divmod(int(segundos), 3600)
    minutos, segundos = divmod(resto, 60)
    if horas:
        return "%d:%02d:%02d" % (horas, minutos, segundos)
    return "%02d:%02d" % (minutos, segundos)


def leer_tiempo(texto):
    """«90» → 90; «5m» → 300; «1h30m» → 5400; «2:30» → 150."""
    texto = texto.strip().lower().replace(",", ".")
    if ":" in texto:
        total = 0
        for parte in texto.split(":"):
            total = total * 60 + float(parte or 0)
        return total
    partes = re.findall(r"(\d+(?:\.\d+)?)\s*([hms]?)", texto)
    if not partes:
        raise ValueError(texto)
    total = 0
    for numero, unidad in partes:
        total += float(numero) * {"h": 3600, "m": 60, "s": 1, "": 1}[unidad]
    return total


def main():
    segundos = SEGUNDOS
    if len(sys.argv) > 1:
        try:
            segundos = leer_tiempo(" ".join(sys.argv[1:]))
        except ValueError:
            print("No entiendo ese tiempo. Prueba así: 90, 5m, 1h30m o 2:30")
            return 1
    fin = time.monotonic() + segundos
    try:
        while True:
            quedan = fin - time.monotonic()
            if quedan <= 0:
                break
            sys.stdout.write("\rQuedan %s " % formato(quedan + 0.999))
            sys.stdout.flush()
            time.sleep(min(1.0, quedan))
    except KeyboardInterrupt:
        print("\nParado.")
        return 0
    sys.stdout.write("\r¡Tiempo! (%s)        \n\a" % formato(segundos))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

CRONOMETRO = r'''#!/usr/bin/env python3
"""${titulo}

Pulsa Intro para empezar. Luego, cada Intro apunta una vuelta; para pararlo
escribe «p» y pulsa Intro.
"""

import time


def formato(segundos):
    minutos, segundos = divmod(segundos, 60)
    horas, minutos = divmod(int(minutos), 60)
    return ("%02d:%02d:%05.2f" % (horas, minutos, segundos)).replace(".", ",")


def main():
    print("${titulo}")
    try:
        input("Pulsa Intro para empezar... ")
    except (EOFError, KeyboardInterrupt):
        print()
        return
    inicio = ultimo = time.monotonic()
    vuelta = 0
    print("En marcha. Intro: apuntar una vuelta · p + Intro: parar")
    while True:
        try:
            orden = input().strip().lower()
        except (EOFError, KeyboardInterrupt):
            break
        ahora = time.monotonic()
        if orden in ("p", "parar", "para", "fin", "salir", "stop"):
            break
        vuelta += 1
        print("Vuelta %d: %s   (total %s)" % (vuelta, formato(ahora - ultimo), formato(ahora - inicio)))
        ultimo = ahora
    print("Tiempo total: %s" % formato(time.monotonic() - inicio))


if __name__ == "__main__":
    main()
'''

RELOJ = r'''#!/usr/bin/env python3
"""${titulo}

Un reloj en la terminal que se actualiza cada segundo. Para pararlo: Ctrl+C.
(Con un número, se para solo: python3 ${archivo} 10 → diez segundos.)
"""

import sys
import time

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]


def main():
    duracion = float(sys.argv[1]) if len(sys.argv) > 1 else 0
    fin = time.monotonic() + duracion
    try:
        while not duracion or time.monotonic() < fin:
            ahora = time.localtime()
            fecha = "%s, %d de %s de %d" % (DIAS[ahora.tm_wday], ahora.tm_mday, MESES[ahora.tm_mon - 1], ahora.tm_year)
            sys.stdout.write("\r%s   %s " % (time.strftime("%H:%M:%S", ahora), fecha))
            sys.stdout.flush()
            time.sleep(1 - time.time() % 1)
    except KeyboardInterrupt:
        pass
    print()


if __name__ == "__main__":
    main()
'''

POMODORO = r'''#!/usr/bin/env python3
"""${titulo}

Trabaja ${trabajo} minutos y descansa ${descanso}, ${vueltas} veces (la técnica
Pomodoro). Avisa con un pitido al cambiar. Para pararlo: Ctrl+C.

Uso: python3 ${archivo} [minutos de trabajo] [minutos de descanso] [vueltas]
"""

import sys
import time

TRABAJO = ${trabajo}
DESCANSO = ${descanso}
VUELTAS = ${vueltas}


def cuenta_atras(minutos, que):
    fin = time.monotonic() + minutos * 60
    while True:
        quedan = fin - time.monotonic()
        if quedan <= 0:
            break
        minutos_que_quedan, segundos = divmod(int(quedan + 0.999), 60)
        sys.stdout.write("\r%s: %02d:%02d " % (que, minutos_que_quedan, segundos))
        sys.stdout.flush()
        time.sleep(min(1.0, quedan))
    sys.stdout.write("\r%s: ¡hecho!      \n\a" % que)
    sys.stdout.flush()


def main():
    trabajo = float(sys.argv[1]) if len(sys.argv) > 1 else TRABAJO
    descanso = float(sys.argv[2]) if len(sys.argv) > 2 else DESCANSO
    vueltas = int(sys.argv[3]) if len(sys.argv) > 3 else VUELTAS
    try:
        for vuelta in range(1, vueltas + 1):
            cuenta_atras(trabajo, "Trabajo %d de %d" % (vuelta, vueltas))
            if vuelta < vueltas:
                cuenta_atras(descanso, "Descanso")
    except KeyboardInterrupt:
        print("\nParado.")
        return
    print("¡Terminado! %d vueltas de trabajo." % vueltas)


if __name__ == "__main__":
    main()
'''

TABLA = r'''#!/usr/bin/env python3
"""${titulo}

Enseña la tabla de multiplicar de un número y, si quieres, te pregunta para
practicar.

Uso: python3 ${archivo} [número]
"""

import random
import sys

NUMERO = ${numero}  # 0: lo pregunta
HASTA = ${hasta}


def pedir_numero(mensaje):
    while True:
        texto = input(mensaje).strip()
        try:
            return int(texto)
        except ValueError:
            print("Escribe un número entero, por favor.")


def main():
    try:
        numero = int(sys.argv[1]) if len(sys.argv) > 1 else (NUMERO or pedir_numero("¿Qué tabla quieres? "))
        print("Tabla del %d:" % numero)
        for i in range(1, HASTA + 1):
            print("  %d x %d = %d" % (numero, i, numero * i))
        if not input("¿Practicamos? (s/n): ").strip().lower().startswith("s"):
            return
        aciertos = 0
        preguntas = random.sample(range(1, HASTA + 1), min(HASTA, 5))
        for i in preguntas:
            respuesta = pedir_numero("¿%d x %d? " % (numero, i))
            if respuesta == numero * i:
                aciertos += 1
                print("¡Bien!")
            else:
                print("No: es %d." % (numero * i))
        print("Has acertado %d de %d." % (aciertos, len(preguntas)))
    except (EOFError, KeyboardInterrupt):
        print()


if __name__ == "__main__":
    main()
'''

CONVERSOR = r'''#!/usr/bin/env python3
"""${titulo}

Convierte medidas. Escribe, por ejemplo:
  100 km a millas   ·   30 c a f   ·   5 kg a libras   ·   2 horas a minutos   ·   3,5 l a ml
Para terminar, escribe «salir».
"""

import re

UNIDADES = {
    "longitud": {"mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0, "pulgada": 0.0254, "pie": 0.3048,
                 "yarda": 0.9144, "milla": 1609.344},
    "peso": {"mg": 0.000001, "g": 0.001, "kg": 1.0, "tonelada": 1000.0, "onza": 0.028349523125,
             "libra": 0.45359237},
    "volumen": {"ml": 0.001, "cl": 0.01, "l": 1.0, "galon": 3.785411784, "taza": 0.24},
    "tiempo": {"segundo": 1.0, "minuto": 60.0, "hora": 3600.0, "dia": 86400.0, "semana": 604800.0,
               "año": 31557600.0},
    "datos": {"byte": 1.0, "kb": 1024.0, "mb": 1024.0 ** 2, "gb": 1024.0 ** 3, "tb": 1024.0 ** 4},
}
ALIAS = {
    "milimetro": "mm", "milimetros": "mm", "centimetro": "cm", "centimetros": "cm", "metro": "m",
    "metros": "m", "kilometro": "km", "kilometros": "km", "pulgadas": "pulgada", "in": "pulgada",
    "pies": "pie", "ft": "pie", "yardas": "yarda", "millas": "milla", "mi": "milla", "gramo": "g",
    "gramos": "g", "miligramos": "mg", "kilo": "kg", "kilos": "kg", "kilogramo": "kg", "kilogramos": "kg",
    "toneladas": "tonelada", "t": "tonelada", "onzas": "onza", "oz": "onza", "libras": "libra",
    "lb": "libra", "lbs": "libra", "mililitro": "ml", "mililitros": "ml", "litro": "l", "litros": "l",
    "galones": "galon", "galón": "galon", "tazas": "taza", "segundos": "segundo", "s": "segundo",
    "seg": "segundo", "minutos": "minuto", "min": "minuto", "horas": "hora", "h": "hora", "dias": "dia",
    "días": "dia", "día": "dia", "semanas": "semana", "años": "año", "anos": "año", "ano": "año",
    "bytes": "byte", "b": "byte", "kilobytes": "kb", "megas": "mb", "megabytes": "mb", "gigas": "gb",
    "gigabytes": "gb", "teras": "tb", "terabytes": "tb", "celsius": "c", "centigrados": "c",
    "grados": "c", "fahrenheit": "f", "kelvin": "k",
}
TEMPERATURA = {"c", "f", "k"}


def unidad(nombre):
    nombre = nombre.lower().strip(".")
    return ALIAS.get(nombre, nombre)


def a_celsius(valor, desde):
    return {"c": valor, "f": (valor - 32) * 5 / 9, "k": valor - 273.15}[desde]


def de_celsius(valor, hacia):
    return {"c": valor, "f": valor * 9 / 5 + 32, "k": valor + 273.15}[hacia]


def convertir(valor, desde, hacia):
    if desde in TEMPERATURA and hacia in TEMPERATURA:
        return de_celsius(a_celsius(valor, desde), hacia)
    for factores in UNIDADES.values():
        if desde in factores and hacia in factores:
            return valor * factores[desde] / factores[hacia]
    raise ValueError("no sé pasar de «%s» a «%s»" % (desde, hacia))


def bonito(numero):
    if abs(numero - round(numero)) < 1e-9:
        return str(int(round(numero)))
    return ("%.6g" % numero).replace(".", ",")


def main():
    print("${titulo}. Escribe «100 km a millas» (o «salir»).")
    patron = re.compile(r"^\s*(-?[\d.,]+)\s*([^\d\s]+)\s+(?:a|en|to)\s+([^\d\s]+)\s*$$", re.IGNORECASE)
    while True:
        try:
            linea = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not linea:
            continue
        if linea.lower() in ("salir", "fin", "exit"):
            break
        encontrado = patron.match(linea)
        if not encontrado:
            print("Escríbelo así: 100 km a millas")
            continue
        try:
            valor = float(encontrado.group(1).replace(",", "."))
            desde, hacia = unidad(encontrado.group(2)), unidad(encontrado.group(3))
            print("= %s %s" % (bonito(convertir(valor, desde, hacia)), encontrado.group(3)))
        except ValueError as error:
            print("Error:", error)


if __name__ == "__main__":
    main()
'''

ESCANER = r'''#!/usr/bin/env python3
"""${titulo}

Mira qué puertos tiene abiertos un aparato de la red: prueba a conectar con
cada puerto, muchos a la vez. Úsalo solo con aparatos tuyos o con permiso.

Uso: python3 ${archivo} [aparato] [desde] [hasta]
"""

import socket
import sys
from concurrent.futures import ThreadPoolExecutor

EQUIPO = "${equipo}"
DESDE = ${desde}
HASTA = ${hasta}
ESPERA = 0.5  # segundos que se espera a que conteste cada puerto

CONOCIDOS = {
    21: "transferir archivos (FTP)", 22: "entrar a distancia (SSH)", 23: "Telnet", 25: "correo (SMTP)",
    53: "nombres (DNS)", 80: "web", 110: "correo (POP3)", 139: "red de Windows", 143: "correo (IMAP)",
    443: "web segura", 445: "compartir archivos (SMB)", 631: "impresoras", 993: "correo seguro",
    1883: "aparatos (MQTT)", 3000: "web de pruebas", 3306: "MySQL", 3389: "escritorio remoto",
    5000: "web de pruebas", 5432: "PostgreSQL", 5900: "escritorio remoto (VNC)", 6379: "Redis",
    8000: "web de pruebas", 8080: "web de pruebas", 8443: "web segura", 27017: "MongoDB",
}


def abierto(direccion, puerto):
    try:
        with socket.create_connection((direccion, puerto), timeout=ESPERA):
            return True
    except OSError:
        return False


def main():
    if len(sys.argv) > 1:
        equipo = sys.argv[1]
    else:
        try:
            equipo = input("Aparato que mirar [%s]: " % EQUIPO).strip() or EQUIPO
        except EOFError:
            equipo = EQUIPO
    desde = int(sys.argv[2]) if len(sys.argv) > 2 else DESDE
    hasta = int(sys.argv[3]) if len(sys.argv) > 3 else HASTA
    try:
        direccion = socket.gethostbyname(equipo)
    except OSError:
        print("No encuentro «%s» en la red." % equipo)
        return 1
    puertos = list(range(desde, hasta + 1))
    print("Mirando %s (%s), puertos del %d al %d..." % (equipo, direccion, desde, hasta))
    with ThreadPoolExecutor(max_workers=min(200, len(puertos) or 1)) as grupo:
        resultados = list(grupo.map(lambda puerto: abierto(direccion, puerto), puertos))
    abiertos = [puerto for puerto, si in zip(puertos, resultados) if si]
    for puerto in abiertos:
        print("  %5d  abierto  %s" % (puerto, CONOCIDOS.get(puerto, "")))
    if not abiertos:
        print("No hay ningún puerto abierto en ese rango.")
    print("%d abiertos de %d probados." % (len(abiertos), len(puertos)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

SERVIDOR = r'''#!/usr/bin/env python3
"""${titulo}

Comparte una carpeta como página web en tu red, en el puerto ${puerto}. Abre en
el navegador la dirección que sale. Para pararlo: Ctrl+C.

Uso: python3 ${archivo} [carpeta] [puerto]
"""

import functools
import http.server
import socket
import sys

CARPETA = "${carpeta}"
PUERTO = ${puerto}


def mi_ip():
    """La dirección de este ordenador en la red (no se envía nada: solo se pregunta por dónde se saldría)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as conexion:
            conexion.connect(("10.254.254.254", 1))
            return conexion.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main():
    carpeta = sys.argv[1] if len(sys.argv) > 1 else CARPETA
    puerto = int(sys.argv[2]) if len(sys.argv) > 2 else PUERTO
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=carpeta)
    try:
        servidor = http.server.ThreadingHTTPServer(("", puerto), manejador)
    except OSError:
        print("El puerto %d ya está ocupado. Prueba con otro: python3 %s %s 8081" % (puerto, sys.argv[0], carpeta))
        return 1
    print("Compartiendo «%s» en:" % carpeta)
    print("  http://localhost:%d   (en este ordenador)" % puerto)
    print("  http://%s:%d   (desde otros aparatos de tu red)" % (mi_ip(), puerto))
    print("Para pararlo: Ctrl+C")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nParado.")
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

MONITOR = r'''#!/usr/bin/env python3
"""${titulo}

Enseña cómo va el ordenador: el procesador, la memoria y el disco. Se
actualiza cada ${cada} segundos. Para pararlo: Ctrl+C.
(Con un número, se para solo: python3 ${archivo} 3 → tres vistazos.)
"""

import os
import re
import shutil
import subprocess
import sys
import time

CADA = ${cada}


def barra(parte, ancho=25):
    llenas = int(round(max(0.0, min(1.0, parte)) * ancho))
    return "█" * llenas + "░" * (ancho - llenas)


def tamano(octetos):
    for unidad, valor in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("KB", 1024)):
        if octetos >= valor:
            return ("%.1f %s" % (octetos / valor, unidad)).replace(".", ",")
    return "%d bytes" % octetos


def tiempos_del_procesador():
    try:
        with open("/proc/stat") as datos:
            valores = [int(x) for x in datos.readline().split()[1:]]
        return sum(valores), valores[3] + (valores[4] if len(valores) > 4 else 0)
    except (OSError, ValueError, IndexError):
        return None


def uso_del_procesador(antes, ahora):
    if antes is None or ahora is None or ahora[0] == antes[0]:
        if hasattr(os, "getloadavg"):
            return min(1.0, os.getloadavg()[0] / (os.cpu_count() or 1))
        return None
    total = ahora[0] - antes[0]
    return 1 - (ahora[1] - antes[1]) / total


def memoria():
    """(usada, total) en bytes: Linux, Mac o Windows."""
    if os.path.exists("/proc/meminfo"):
        try:
            valores = {}
            with open("/proc/meminfo") as datos:
                for linea in datos:
                    nombre, _, resto = linea.partition(":")
                    valores[nombre] = int(resto.split()[0]) * 1024
            total = valores["MemTotal"]
            return total - valores.get("MemAvailable", valores.get("MemFree", 0)), total
        except (OSError, KeyError, ValueError, IndexError):
            return None
    if sys.platform == "darwin":
        try:
            total = int(subprocess.run(["sysctl", "-n", "hw.memsize"], stdout=subprocess.PIPE,
                                       universal_newlines=True, timeout=5).stdout.strip())
            texto = subprocess.run(["vm_stat"], stdout=subprocess.PIPE, universal_newlines=True, timeout=5).stdout
            pagina = int(re.search(r"page size of (\d+)", texto).group(1))
            libres = sum(int(re.search(r"%s:\s+(\d+)" % nombre, texto).group(1))
                         for nombre in ("Pages free", "Pages inactive", "Pages speculative"))
            return total - libres * pagina, total
        except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
            return None
    if os.name == "nt":
        import ctypes

        class Estado(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        estado = Estado()
        estado.dwLength = ctypes.sizeof(Estado)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):
            return estado.ullTotalPhys - estado.ullAvailPhys, estado.ullTotalPhys
    return None


def main():
    vistazos = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    antes = tiempos_del_procesador()
    hechos = 0
    try:
        while True:
            time.sleep(CADA if hechos or vistazos != 1 else 0.5)
            ahora = tiempos_del_procesador()
            uso = uso_del_procesador(antes, ahora)
            antes = ahora
            print(time.strftime("%H:%M:%S"))
            if uso is not None:
                print("  Procesador  %s  %3d %%" % (barra(uso), round(uso * 100)))
            usada = memoria()
            if usada:
                print("  Memoria     %s  %s de %s" % (barra(usada[0] / usada[1]), tamano(usada[0]), tamano(usada[1])))
            disco = shutil.disk_usage(os.path.abspath(os.sep))
            print("  Disco       %s  %s libres de %s" % (barra(disco.used / disco.total), tamano(disco.free), tamano(disco.total)))
            hechos += 1
            if vistazos and hechos >= vistazos:
                break
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
'''

TAREAS = r'''#!/usr/bin/env python3
"""${titulo}

Apunta lo que tienes que hacer y márcalo cuando esté hecho. Todo se guarda en
«${datos}», junto a este programa.

Órdenes:
  añadir <tarea>     apunta una tarea nueva
  ver                enseña la lista
  hecha <número>     la marca como hecha
  borrar <número>    la quita de la lista
  limpiar            quita las que ya están hechas
  salir
"""

import json
import os

ARCHIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "${datos}")


def cargar():
    try:
        with open(ARCHIVO, encoding="utf-8") as archivo:
            return json.load(archivo)
    except (OSError, ValueError):
        return []


def guardar(tareas):
    with open(ARCHIVO, "w", encoding="utf-8") as archivo:
        json.dump(tareas, archivo, ensure_ascii=False, indent=2)


def ver(tareas):
    if not tareas:
        print("No hay tareas. Apunta una así: añadir comprar pan")
    for numero, tarea in enumerate(tareas, 1):
        print("%2d. [%s] %s" % (numero, "x" if tarea["hecha"] else " ", tarea["texto"]))


def posicion(texto, tareas):
    if texto.isdigit() and 1 <= int(texto) <= len(tareas):
        return int(texto) - 1
    print("No hay ninguna tarea con ese número.")
    return None


def main():
    tareas = cargar()
    print("${titulo}. Escribe «ayuda» para ver las órdenes.")
    ver(tareas)
    while True:
        try:
            linea = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        orden, _, resto = linea.partition(" ")
        orden, resto = orden.lower(), resto.strip()
        if orden in ("salir", "fin", "adios", "adiós"):
            break
        if orden in ("añadir", "anadir", "añade", "anade", "apunta", "nueva", "+"):
            if not resto:
                print("Dime qué apunto, por ejemplo: añadir comprar pan")
                continue
            tareas.append({"texto": resto, "hecha": False})
            guardar(tareas)
            print("Apuntada: %s" % resto)
        elif orden in ("", "ver", "lista", "todas"):
            ver(tareas)
        elif orden in ("hecha", "hecho", "terminada", "x"):
            i = posicion(resto, tareas)
            if i is not None:
                tareas[i]["hecha"] = True
                guardar(tareas)
                print("¡Bien! Hecha: %s" % tareas[i]["texto"])
        elif orden in ("borrar", "borra", "quitar", "quita", "-"):
            i = posicion(resto, tareas)
            if i is not None:
                quitada = tareas.pop(i)
                guardar(tareas)
                print("Borrada: %s" % quitada["texto"])
        elif orden in ("limpiar", "limpia"):
            antes = len(tareas)
            tareas = [tarea for tarea in tareas if not tarea["hecha"]]
            guardar(tareas)
            quitadas = antes - len(tareas)
            print("He quitado 1 tarea hecha." if quitadas == 1 else "He quitado %d tareas hechas." % quitadas)
        elif orden in ("ayuda", "?"):
            print(__doc__)
        else:
            print("No conozco «%s». Escribe «ayuda» para ver las órdenes." % orden)


if __name__ == "__main__":
    main()
'''

AGENDA = r'''#!/usr/bin/env python3
"""${titulo}

Guarda tus contactos (nombre, teléfono y correo) en «${datos}», junto a este
programa.

Órdenes:
  añadir             apunta un contacto nuevo (te pregunta los datos)
  ver                enseña todos
  buscar <texto>     busca por nombre, teléfono o correo
  borrar <nombre>    lo quita
  salir
"""

import json
import os

ARCHIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "${datos}")


def cargar():
    try:
        with open(ARCHIVO, encoding="utf-8") as archivo:
            return json.load(archivo)
    except (OSError, ValueError):
        return []


def guardar(contactos):
    with open(ARCHIVO, "w", encoding="utf-8") as archivo:
        json.dump(contactos, archivo, ensure_ascii=False, indent=2)


def ensenar(contactos):
    if not contactos:
        print("(ninguno)")
    for contacto in sorted(contactos, key=lambda c: c["nombre"].lower()):
        print("- %s   %s   %s" % (contacto["nombre"], contacto["telefono"] or "-", contacto["correo"] or "-"))


def main():
    contactos = cargar()
    print("${titulo}: %d contactos. Escribe «ayuda» para ver las órdenes." % len(contactos))
    while True:
        try:
            linea = input("> ").strip()
            orden, _, resto = linea.partition(" ")
            orden, resto = orden.lower(), resto.strip()
            if orden in ("salir", "fin"):
                break
            if orden in ("añadir", "anadir", "añade", "nuevo", "+"):
                nombre = resto or input("Nombre: ").strip()
                if not nombre:
                    continue
                telefono = input("Teléfono: ").strip()
                correo = input("Correo: ").strip()
                contactos.append({"nombre": nombre, "telefono": telefono, "correo": correo})
                guardar(contactos)
                print("Guardado: %s" % nombre)
            elif orden in ("", "ver", "todos", "lista"):
                ensenar(contactos)
            elif orden in ("buscar", "busca"):
                buscado = resto.lower()
                ensenar([c for c in contactos if any(buscado in (c[k] or "").lower() for k in ("nombre", "telefono", "correo"))])
            elif orden in ("borrar", "borra", "quitar"):
                quedan = [c for c in contactos if c["nombre"].lower() != resto.lower()]
                if len(quedan) == len(contactos):
                    print("No hay nadie que se llame «%s»." % resto)
                else:
                    contactos = quedan
                    guardar(contactos)
                    print("Borrado: %s" % resto)
            elif orden in ("ayuda", "?"):
                print(__doc__)
            else:
                print("No conozco «%s». Escribe «ayuda»." % orden)
        except (EOFError, KeyboardInterrupt):
            print()
            break


if __name__ == "__main__":
    main()
'''

DIARIO = r'''#!/usr/bin/env python3
"""${titulo}

Lo que escribas se guarda con la fecha y la hora en «${datos}», junto a este
programa.

Órdenes:
  (cualquier texto)  lo apunta
  ver                enseña lo apuntado
  buscar <texto>     busca entre lo apuntado
  salir
"""

import os
import time

ARCHIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "${datos}")


def leer():
    try:
        with open(ARCHIVO, encoding="utf-8") as archivo:
            return archivo.read().splitlines()
    except OSError:
        return []


def main():
    print("${titulo}. Escribe lo que quieras apuntar («ayuda» para ver las órdenes).")
    while True:
        try:
            linea = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        orden, _, resto = linea.partition(" ")
        if not linea:
            continue
        if linea.lower() in ("salir", "fin"):
            break
        if linea.lower() == "ver":
            print("\n".join(leer()) or "(todavía no hay nada)")
        elif orden.lower() in ("buscar", "busca") and resto:
            encontradas = [l for l in leer() if resto.lower() in l.lower()]
            print("\n".join(encontradas) or "No aparece «%s»." % resto)
        elif linea.lower() in ("ayuda", "?"):
            print(__doc__)
        else:
            with open(ARCHIVO, "a", encoding="utf-8") as archivo:
                archivo.write("%s  %s\n" % (time.strftime("%d/%m/%Y %H:%M"), linea))
            print("Apuntado.")


if __name__ == "__main__":
    main()
'''

GASTOS = r'''#!/usr/bin/env python3
"""${titulo}

Apunta lo que gastas y mira en qué se va el dinero. Se guarda en «${datos}»,
junto a este programa (se abre con Excel o LibreOffice).

Órdenes:
  12,50 comida pan y leche    apunta un gasto (importe, categoría y una nota)
  ver                         enseña los gastos
  total                       el total, y por categorías
  mes                         lo gastado este mes
  salir
"""

import csv
import os
import time

ARCHIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "${datos}")
MONEDA = "${moneda}"


def cargar():
    try:
        with open(ARCHIVO, encoding="utf-8", newline="") as archivo:
            return [fila for fila in csv.DictReader(archivo)]
    except OSError:
        return []


def apuntar(importe, categoria, nota):
    nuevo = not os.path.exists(ARCHIVO)
    with open(ARCHIVO, "a", encoding="utf-8", newline="") as archivo:
        escritor = csv.writer(archivo)
        if nuevo:
            escritor.writerow(["fecha", "importe", "categoria", "nota"])
        escritor.writerow([time.strftime("%Y-%m-%d"), "%.2f" % importe, categoria, nota])


def dinero(cantidad):
    return ("%.2f %s" % (cantidad, MONEDA)).replace(".", ",")


def resumen(gastos, titulo):
    total = sum(float(g["importe"]) for g in gastos)
    print("%s: %s" % (titulo, dinero(total)))
    categorias = {}
    for gasto in gastos:
        categorias[gasto["categoria"]] = categorias.get(gasto["categoria"], 0) + float(gasto["importe"])
    for categoria, cantidad in sorted(categorias.items(), key=lambda par: -par[1]):
        print("  %-15s %s" % (categoria, dinero(cantidad)))


def main():
    print("${titulo}. Escribe «ayuda» para ver las órdenes.")
    while True:
        try:
            linea = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not linea:
            continue
        palabra = linea.split()[0].lower()
        if palabra in ("salir", "fin"):
            break
        if palabra == "ver":
            for gasto in cargar() or [{"fecha": "", "importe": "0", "categoria": "(todavía no hay gastos)", "nota": ""}]:
                print("%s  %10s  %-12s %s" % (gasto["fecha"], dinero(float(gasto["importe"])), gasto["categoria"], gasto["nota"]))
        elif palabra == "total":
            resumen(cargar(), "Total")
        elif palabra == "mes":
            este_mes = time.strftime("%Y-%m")
            resumen([g for g in cargar() if g["fecha"].startswith(este_mes)], "Este mes")
        elif palabra in ("ayuda", "?"):
            print(__doc__)
        else:
            partes = linea.split(None, 2)
            try:
                importe = float(partes[0].replace(",", ".").replace(MONEDA, ""))
            except ValueError:
                print("Empieza por el importe, por ejemplo: 12,50 comida pan y leche")
                continue
            categoria = partes[1].lower() if len(partes) > 1 else "otros"
            nota = partes[2] if len(partes) > 2 else ""
            apuntar(importe, categoria, nota)
            print("Apuntado: %s en %s." % (dinero(importe), categoria))


if __name__ == "__main__":
    main()
'''

ORGANIZADOR = r'''#!/usr/bin/env python3
"""${titulo}

Ordena los archivos de una carpeta en subcarpetas según su tipo: Imágenes,
Documentos, Música, Vídeos, Comprimidos... Antes de mover nada enseña lo que
va a hacer y pregunta.

Uso: python3 ${archivo} [carpeta]
"""

import os
import shutil
import sys

CARPETA = "${carpeta}"  # vacía: la de descargas
TIPOS = {
    "Imágenes": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic", ".tif", ".tiff", ".ico"},
    "Documentos": {".pdf", ".doc", ".docx", ".odt", ".txt", ".rtf", ".md", ".xls", ".xlsx", ".ods", ".csv",
                   ".ppt", ".pptx", ".odp", ".epub"},
    "Música": {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma"},
    "Vídeos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".flv", ".m4v"},
    "Comprimidos": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"},
    "Programas": {".exe", ".msi", ".dmg", ".deb", ".rpm", ".apk", ".appimage"},
    "Código": {".py", ".js", ".html", ".css", ".java", ".c", ".cpp", ".h", ".json", ".xml", ".yml", ".yaml",
               ".sh", ".bat", ".es"},
}


def carpeta_por_defecto():
    for nombre in ("Descargas", "Downloads"):
        ruta = os.path.join(os.path.expanduser("~"), nombre)
        if os.path.isdir(ruta):
            return ruta
    return "."


def tipo_de(nombre):
    extension = os.path.splitext(nombre)[1].lower()
    for tipo, extensiones in TIPOS.items():
        if extension in extensiones:
            return tipo
    return "Otros"


def destino_libre(ruta):
    """Si ya hay un archivo con ese nombre, «foto (2).jpg», «foto (3).jpg»..."""
    base, extension = os.path.splitext(ruta)
    numero = 2
    while os.path.exists(ruta):
        ruta = "%s (%d)%s" % (base, numero, extension)
        numero += 1
    return ruta


def main():
    if len(sys.argv) > 1:
        carpeta = sys.argv[1]
    else:
        propuesta = CARPETA or carpeta_por_defecto()
        try:
            carpeta = input("Carpeta que ordenar [%s]: " % propuesta).strip() or propuesta
        except EOFError:
            carpeta = propuesta
    if not os.path.isdir(carpeta):
        print("No encuentro la carpeta «%s»." % carpeta)
        return 1
    este = os.path.abspath(__file__)
    plan = []
    for nombre in sorted(os.listdir(carpeta)):
        ruta = os.path.join(carpeta, nombre)
        if os.path.isfile(ruta) and os.path.abspath(ruta) != este and not nombre.startswith("."):
            plan.append((ruta, tipo_de(nombre)))
    if not plan:
        print("No hay archivos que ordenar en «%s»." % carpeta)
        return 0
    cuantos = {}
    for _, tipo in plan:
        cuantos[tipo] = cuantos.get(tipo, 0) + 1
    print("Voy a ordenar %d archivos de «%s»:" % (len(plan), os.path.abspath(carpeta)))
    for tipo, numero in sorted(cuantos.items()):
        print("  %-12s %d" % (tipo, numero))
    try:
        respuesta = input("¿Los muevo? (s/n): ").strip().lower()
    except EOFError:
        respuesta = ""
    if not respuesta.startswith("s"):
        print("No he movido nada.")
        return 0
    for ruta, tipo in plan:
        destino = os.path.join(carpeta, tipo)
        os.makedirs(destino, exist_ok=True)
        shutil.move(ruta, destino_libre(os.path.join(destino, os.path.basename(ruta))))
    print("Hecho: %d archivos ordenados." % len(plan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

COPIA = r'''#!/usr/bin/env python3
"""${titulo}

Guarda una copia de una carpeta en un archivo .zip con la fecha y la hora en
el nombre, dentro de «${destino}». Guarda las ${guardar} últimas copias y borra
las más viejas.

Uso: python3 ${archivo} [carpeta]
"""

import os
import sys
import time
import zipfile

CARPETA = "${carpeta}"
DESTINO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "${destino}")
GUARDAR = ${guardar}  # 0: todas


def tamano(octetos):
    for unidad, valor in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("KB", 1024)):
        if octetos >= valor:
            return ("%.1f %s" % (octetos / valor, unidad)).replace(".", ",")
    return "%d bytes" % octetos


def copiar(carpeta):
    carpeta = os.path.abspath(carpeta)
    os.makedirs(DESTINO, exist_ok=True)
    nombre = "%s_%s.zip" % (os.path.basename(carpeta) or "copia", time.strftime("%Y-%m-%d_%H-%M-%S"))
    archivo_zip = os.path.join(DESTINO, nombre)
    destino = os.path.abspath(DESTINO)
    cuantos = 0
    with zipfile.ZipFile(archivo_zip, "w", zipfile.ZIP_DEFLATED) as copia:
        for raiz, carpetas, archivos in os.walk(carpeta):
            # Las copias no se copian a sí mismas.
            carpetas[:] = [c for c in carpetas if os.path.abspath(os.path.join(raiz, c)) != destino]
            for nombre_archivo in archivos:
                ruta = os.path.join(raiz, nombre_archivo)
                if os.path.abspath(ruta) == os.path.abspath(archivo_zip):
                    continue
                copia.write(ruta, os.path.relpath(ruta, carpeta))
                cuantos += 1
    return archivo_zip, cuantos


def limpiar(prefijo):
    if not GUARDAR:
        return
    copias = sorted(n for n in os.listdir(DESTINO) if n.startswith(prefijo + "_") and n.endswith(".zip"))
    for vieja in copias[:-GUARDAR]:
        os.remove(os.path.join(DESTINO, vieja))
        print("Borrada la copia vieja %s" % vieja)


def main():
    if len(sys.argv) > 1:
        carpeta = sys.argv[1]
    else:
        try:
            carpeta = CARPETA or input("Carpeta que copiar: ").strip()
        except EOFError:
            carpeta = ""
    if not carpeta or not os.path.isdir(carpeta):
        print("No encuentro la carpeta «%s»." % carpeta)
        return 1
    archivo_zip, cuantos = copiar(carpeta)
    print("Copia hecha: %s (%d archivos, %s)" % (archivo_zip, cuantos, tamano(os.path.getsize(archivo_zip))))
    limpiar(os.path.basename(os.path.abspath(carpeta)) or "copia")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

BUSCADOR = r'''#!/usr/bin/env python3
"""${titulo}

Busca una palabra o una frase en todos los archivos de texto de una carpeta
(y de sus subcarpetas), y enseña dónde aparece.

Uso: python3 ${archivo} [texto] [carpeta]
"""

import os
import sys

CARPETA = "${carpeta}"
SALTAR = {".git", "node_modules", "__pycache__", ".venv", "venv"}


def buscar(texto, carpeta):
    buscado = texto.lower()
    encontradas = 0
    for raiz, carpetas, archivos in os.walk(carpeta):
        carpetas[:] = sorted(c for c in carpetas if c not in SALTAR and not c.startswith("."))
        for nombre in sorted(archivos):
            ruta = os.path.join(raiz, nombre)
            try:
                with open(ruta, encoding="utf-8") as archivo:
                    for numero, linea in enumerate(archivo, 1):
                        if buscado in linea.lower():
                            print("%s:%d: %s" % (ruta, numero, linea.strip()[:120]))
                            encontradas += 1
            except (UnicodeDecodeError, OSError):
                continue  # no es un archivo de texto
    return encontradas


def main():
    try:
        texto = sys.argv[1] if len(sys.argv) > 1 else input("¿Qué busco? ").strip()
    except EOFError:
        texto = ""
    if not texto:
        print("Dime qué busco.")
        return 1
    carpeta = sys.argv[2] if len(sys.argv) > 2 else CARPETA
    encontradas = buscar(texto, carpeta)
    print("%d líneas con «%s»." % (encontradas, texto))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

CONTADOR = r'''#!/usr/bin/env python3
"""${titulo}

Cuenta las líneas, palabras y letras de un archivo de texto, y dice qué
palabras se repiten más.

Uso: python3 ${archivo} [archivo]
"""

import collections
import re
import sys

ARCHIVO = "${datos}"


def main():
    try:
        ruta = sys.argv[1] if len(sys.argv) > 1 else (ARCHIVO or input("Archivo que contar: ").strip())
    except EOFError:
        ruta = ARCHIVO
    try:
        with open(ruta, encoding="utf-8") as archivo:
            texto = archivo.read()
    except OSError:
        print("No puedo abrir «%s»." % ruta)
        return 1
    except UnicodeDecodeError:
        print("«%s» no es un archivo de texto." % ruta)
        return 1
    palabras = re.findall(r"[^\W\d_]+", texto.lower())
    print("Líneas:    %d" % len(texto.splitlines()))
    print("Palabras:  %d" % len(palabras))
    print("Letras:    %d (%d sin contar espacios)" % (len(texto), len(re.sub(r"\s", "", texto))))
    largas = collections.Counter(p for p in palabras if len(p) > 3)
    if largas:
        print("Las que más se repiten:")
        for palabra, veces in largas.most_common(10):
            print("  %-15s %d" % (palabra, veces))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

RENOMBRADOR = r'''#!/usr/bin/env python3
"""${titulo}

Cambia el nombre de muchos archivos a la vez: ${prefijo}_001.jpg,
${prefijo}_002.jpg... Primero enseña cómo quedarán y pregunta.

Uso: python3 ${archivo} [carpeta] [nombre nuevo] [extensión]
"""

import os
import sys

CARPETA = "${carpeta}"
PREFIJO = "${prefijo}"
EXTENSION = "${extension}"  # vacía: todos los archivos


def preguntar(mensaje, por_defecto):
    try:
        return input("%s [%s]: " % (mensaje, por_defecto)).strip() or por_defecto
    except EOFError:
        return por_defecto


def main():
    carpeta = sys.argv[1] if len(sys.argv) > 1 else preguntar("Carpeta", CARPETA)
    prefijo = sys.argv[2] if len(sys.argv) > 2 else preguntar("Nombre nuevo", PREFIJO)
    extension = sys.argv[3] if len(sys.argv) > 3 else EXTENSION
    if extension and not extension.startswith("."):
        extension = "." + extension
    if not os.path.isdir(carpeta):
        print("No encuentro la carpeta «%s»." % carpeta)
        return 1
    este = os.path.abspath(__file__)
    archivos = sorted(
        n for n in os.listdir(carpeta)
        if os.path.isfile(os.path.join(carpeta, n)) and not n.startswith(".")
        and os.path.abspath(os.path.join(carpeta, n)) != este
        and (not extension or n.lower().endswith(extension.lower()))
    )
    if not archivos:
        print("No hay archivos que cambiar.")
        return 0
    cifras = max(3, len(str(len(archivos))))
    plan = [(viejo, "%s_%s%s" % (prefijo, str(i).zfill(cifras), os.path.splitext(viejo)[1]))
            for i, viejo in enumerate(archivos, 1)]
    for viejo, nuevo in plan[:10]:
        print("  %s  →  %s" % (viejo, nuevo))
    if len(plan) > 10:
        print("  ... y %d más" % (len(plan) - 10))
    if not preguntar("¿Les cambio el nombre? (s/n)", "n").lower().startswith("s"):
        print("No he cambiado nada.")
        return 0
    # Primero a un nombre provisional, para que ningún nombre nuevo pise a uno viejo.
    provisionales = []
    for i, (viejo, nuevo) in enumerate(plan):
        provisional = os.path.join(carpeta, ".renombrando_%d" % i)
        os.rename(os.path.join(carpeta, viejo), provisional)
        provisionales.append((provisional, os.path.join(carpeta, nuevo)))
    for provisional, nuevo in provisionales:
        os.rename(provisional, nuevo)
    print("Hecho: %d archivos con nombre nuevo." % len(plan))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''
