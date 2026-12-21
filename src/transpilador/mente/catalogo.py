"""Los programas que se saben crear y cómo se reconocen en una frase.

Cada :class:`Plantilla` tiene sus *nombres* («calculadora», «escáner de
puertos»...), que bastan para saber qué programa se pide, y sus *pistas*
(«calcular», «puertos»...), que solo cuentan si la frase no se entiende de
otra manera. Lo que se pide además («del 1 al 50», «de 16 caracteres», «en el
puerto 8080») se lee con reglas, y rellena la plantilla.
"""

from __future__ import annotations

import math
import re
import string
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..normalizar import normalizar
from . import herramientas, juegos

__all__ = ["PLANTILLAS", "Plantilla", "buscar_plantilla", "cifras", "llano", "plantilla"]

Valores = Dict[str, Any]


@dataclass(frozen=True)
class Plantilla:
    """Un programa que se sabe crear."""

    clave: str
    titulo: str
    archivo: str
    descripcion: str
    uso: str
    codigo: str
    nombres: Tuple[str, ...]
    pistas: Tuple[str, ...] = ()
    valores: Dict[str, Any] = field(default_factory=dict)
    leer: Optional[Callable[[str], Valores]] = None
    #: Dice en pocas palabras lo que se ha elegido («del 1 al 50, 7 intentos»).
    detalle: Optional[Callable[[Valores], str]] = None
    juego: bool = False

    def rellenar(self, pedido: str = "", archivo: str = "") -> Tuple[str, Valores]:
        """El código del programa con lo que se pide en la frase (ya normalizada) y el nombre de su archivo."""
        valores = dict(self.valores)
        valores["archivo"] = archivo or self.archivo + ".py"
        if self.leer is not None and pedido:
            valores.update(self.leer(pedido))
        if "intentos" in valores and valores["intentos"] is None:
            valores["intentos"] = int(math.ceil(math.log2(max(2, valores["maximo"] - valores["minimo"] + 1)))) + 1
        valores.setdefault("titulo", self.titulo)
        return string.Template(self.codigo).substitute(valores), valores


def llano(texto: str) -> str:
    """Minúsculas, sin tildes, sin signos y con un solo espacio entre palabras."""
    texto = normalizar(texto)
    texto = re.sub(r"[¿?¡!,;:«»\"“”()]", " ", texto)
    return " ".join(texto.split())


def cifras(texto: str) -> str:
    """«del uno al cincuenta» → «del 1 al 50»: los números escritos con letras, en cifras."""
    from ..python_es.lexico import ErrorLexico, tokenizar
    from ..python_es.numeros import leer_numero

    try:
        tokens = tokenizar(texto)
    except ErrorLexico:
        return texto
    trozos: List[str] = []
    hasta = 0
    i = 0
    while i < len(tokens):
        leido = leer_numero(tokens, i, len(tokens))
        if leido is not None and tokens[i].clave not in ("media", "medio"):
            valor, j = leido
            trozos.append(texto[hasta:tokens[i].inicio])
            trozos.append(str(valor))
            hasta = tokens[j - 1].fin
            i = j
            continue
        i += 1
    trozos.append(texto[hasta:])
    return "".join(trozos)


# ----------------------------------------------------------------------
# Lo que se pide además del programa
# ----------------------------------------------------------------------
def _rango(n: str) -> Optional[Tuple[int, int]]:
    """«del 1 al 50», «entre 1 y 50», «de 1 a 50», «hasta 50»."""
    m = re.search(r"\b(?:del|de|entre|desde el|desde)\s+(-?\d+)\s+(?:al|a|y|hasta el|hasta)\s+(-?\d+)\b", n)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return min(a, b), max(a, b)
    m = re.search(r"\bhasta(?: el)?\s+(\d+)\b", n)
    if m:
        return 1, int(m.group(1))
    return None


def _numero_antes(n: str, palabras: str) -> Optional[int]:
    """El número que va justo antes de una de esas palabras: «7 intentos» → 7."""
    m = re.search(r"\b(\d+)\s+(?:%s)\b" % palabras, n)
    return int(m.group(1)) if m else None


def _carpeta(n: str, verbos: str = "", excluir: Tuple[str, ...] = ()) -> Optional[str]:
    """«de la carpeta fotos», «para la carpeta descargas» → «fotos», «descargas».

    Las palabras de ``excluir`` no son carpetas («copia de *seguridad*»): se sigue buscando.
    """
    previo = r"(?:%s)\s+" % verbos if verbos else r"(?:de|para|con)\s+"
    for m in re.finditer(previo + r"(?:la carpeta|el directorio|la carpeta de|mis|las|los)?\s*([\w.\-/~]+)", n):
        nombre = m.group(1)
        if nombre in excluir:
            continue
        if nombre in ("descargas", "downloads"):
            return ""
        return nombre
    return None


def _leer_adivina(n: str) -> Valores:
    valores: Valores = {}
    rango = _rango(n)
    if rango and rango[1] > rango[0]:
        valores["minimo"], valores["maximo"] = rango
    intentos = _numero_antes(n, "intentos|oportunidades|vidas|turnos|tiradas")
    if intentos:
        valores["intentos"] = intentos
    return valores


def _leer_contrasenas(n: str) -> Valores:
    valores: Valores = {}
    largo = _numero_antes(n, "caracteres|letras|digitos|cifras|simbolos|de largo|de longitud")
    if largo is None:
        m = re.search(r"\b(?:largo|longitud|tamano) (?:de )?(\d+)\b", n)
        largo = int(m.group(1)) if m else None
    if largo:
        valores["largo"] = min(largo, 1000)
    cuantas = _numero_antes(n, "contrasenas|claves|passwords")
    if cuantas:
        valores["cuantas"] = min(cuantas, 1000)
    return valores


_UNIDADES_TIEMPO = {"h": 3600, "hora": 3600, "horas": 3600, "min": 60, "minuto": 60, "minutos": 60, "m": 60,
                    "s": 1, "seg": 1, "segundo": 1, "segundos": 1}


def _segundos(n: str) -> Optional[float]:
    """«5 minutos», «1 hora y 30 minutos», «media hora», «90 segundos»."""
    total = 0.0
    encontrado = False
    if re.search(r"\bmedia hora\b", n):
        total, encontrado = 1800.0, True
    for numero, unidad in re.findall(r"\b(\d+(?:[.,]\d+)?)\s*(horas?|minutos?|min|segundos?|seg|h|m|s)\b", n):
        total += float(numero.replace(",", ".")) * _UNIDADES_TIEMPO[unidad]
        encontrado = True
    for unidad in re.findall(r"\b(?:un|una)\s+(hora|minuto|segundo)\b", n):
        total += _UNIDADES_TIEMPO[unidad]
        encontrado = True
    return total if encontrado and total > 0 else None


def _texto_tiempo(segundos: float) -> str:
    segundos = int(round(segundos))
    partes = []
    for nombre, valor in (("hora", 3600), ("minuto", 60), ("segundo", 1)):
        cuantos, segundos = divmod(segundos, valor)
        if cuantos:
            partes.append("%d %s%s" % (cuantos, nombre, "" if cuantos == 1 else "s"))
    return " y ".join(partes) or "0 segundos"


def _leer_temporizador(n: str) -> Valores:
    segundos = _segundos(n)
    if not segundos:
        return {}
    return {"segundos": int(segundos) if segundos == int(segundos) else segundos, "texto_tiempo": _texto_tiempo(segundos)}


def _leer_pomodoro(n: str) -> Valores:
    valores: Valores = {}
    m = re.search(r"\b(\d+)\s+(?:minutos\s+)?de\s+(?:trabajo|estudio)\b", n)
    if m:
        valores["trabajo"] = int(m.group(1))
    m = re.search(r"\b(\d+)\s+(?:minutos\s+)?de\s+descanso\b", n)
    if m:
        valores["descanso"] = int(m.group(1))
    vueltas = _numero_antes(n, "vueltas|veces|rondas|pomodoros|ciclos")
    if vueltas:
        valores["vueltas"] = vueltas
    return valores


def _leer_tabla(n: str) -> Valores:
    valores: Valores = {}
    m = re.search(r"\b(?:tabla|tablas)(?: de multiplicar)? del (\d+)\b", n) or re.search(r"\bdel (\d+)\b", n)
    if m:
        valores["numero"] = int(m.group(1))
    m = re.search(r"\bhasta(?: el)? (\d+)\b", n)
    if m:
        valores["hasta"] = max(1, int(m.group(1)))
    return valores


_RE_EQUIPO = re.compile(
    r"\b(?:de|del|a|al|en|para|contra)\s+(?:la ip|la direccion|el router|el equipo|el servidor|la maquina|el host|"
    r"el ordenador|el aparato)?\s*((?:\d{1,3}\.){3}\d{1,3}|localhost|[a-z0-9][a-z0-9\-]*(?:\.[a-z0-9\-]+)+)\b"
)


def _leer_escaner(n: str) -> Valores:
    valores: Valores = {}
    m = _RE_EQUIPO.search(n)
    if m and not m.group(1).endswith(".py"):
        valores["equipo"] = m.group(1)
    m = re.search(r"\bpuertos? (?:del|de|desde el|desde) (\d+) (?:al|a|hasta el|hasta) (\d+)\b", n)
    if m:
        a, b = sorted((int(m.group(1)), int(m.group(2))))
        valores["desde"], valores["hasta"] = max(1, a), min(65535, b)
    return valores


def _leer_servidor(n: str) -> Valores:
    valores: Valores = {}
    m = re.search(r"\bpuerto (\d+)\b", n)
    if m and 1 <= int(m.group(1)) <= 65535:
        valores["puerto"] = int(m.group(1))
    carpeta = _carpeta(n, "comparta|sirva|ensene|muestre|publique")
    if carpeta:
        valores["carpeta"] = carpeta
    return valores


def _leer_organizador(n: str) -> Valores:
    if re.search(r"\b(?:descargas|downloads)\b", n):
        return {"carpeta": ""}
    carpeta = _carpeta(n, "ordene|organice|limpie|clasifique|de la carpeta|para la carpeta")
    return {"carpeta": carpeta} if carpeta else {}


def _leer_copia(n: str) -> Valores:
    valores: Valores = {}
    carpeta = _carpeta(n, "de la carpeta|copie|guarde|haga una copia de|copia de|de",
                       excluir=("seguridad", "respaldo", "archivos", "todo", "python", "programa"))
    if carpeta:
        valores["carpeta"] = carpeta
    guardar = re.search(r"\b(?:guarde|deje|mantenga) (?:las )?(\d+)\b", n)
    if guardar:
        valores["guardar"] = int(guardar.group(1))
    return valores


def _leer_contador(n: str) -> Valores:
    m = re.search(r"\b([\w\-]+\.(?:txt|md|csv|py|html|log))\b", n)
    return {"datos": m.group(1)} if m else {}


def _leer_renombrador(n: str) -> Valores:
    valores: Valores = {}
    m = re.search(r"\b(?:que se llamen|llamados|llamadas|con el nombre|con nombre) ([\w\-]+)\b", n)
    if m:
        valores["prefijo"] = m.group(1)
    m = re.search(r"\b(?:los|las|archivos|fotos|imagenes)\s*\.?(jpg|jpeg|png|gif|txt|pdf|mp3|mp4|doc|docx|csv)\b", n)
    if m:
        valores["extension"] = "." + m.group(1)
    return valores


def _leer_dados(n: str) -> Valores:
    valores: Valores = {}
    cuantos = _numero_antes(n, "dados")
    if cuantos:
        valores["cuantos"] = min(cuantos, 100)
    elif re.search(r"\b(?:un|1) dado\b", n):
        valores["cuantos"] = 1
    caras = re.search(r"\bde (\d+) caras\b", n)
    if caras and int(caras.group(1)) >= 2:
        valores["caras"] = int(caras.group(1))
    return valores


def _leer_preguntas(n: str) -> Valores:
    cuantas = _numero_antes(n, "preguntas")
    return {"cuantas": cuantas} if cuantas else {}


def _leer_serpiente(n: str) -> Valores:
    if re.search(r"\b(?:rapida|rapido|dificil)\b", n):
        return {"velocidad": 60}
    if re.search(r"\b(?:lenta|lento|facil)\b", n):
        return {"velocidad": 160}
    return {}


def _leer_monitor(n: str) -> Valores:
    m = re.search(r"\bcada (\d+) segundos?\b", n)
    return {"cada": max(1, int(m.group(1)))} if m else {}


def _leer_gastos(n: str) -> Valores:
    if re.search(r"\b(?:dolares|dolar|usd)\b", n):
        return {"moneda": "$"}
    if re.search(r"\bpesos\b", n):
        return {"moneda": "pesos"}
    return {}


# ----------------------------------------------------------------------
# El catálogo
# ----------------------------------------------------------------------
PLANTILLAS: List[Plantilla] = [
    Plantilla(
        clave="calculadora",
        titulo="Calculadora",
        archivo="calculadora",
        descripcion="una calculadora: escribes una cuenta (2 + 3 * 4, raiz(81), 2 ^ 10...) y te da el resultado",
        uso="Escribe una cuenta y pulsa Intro; «salir» para terminar.",
        codigo=herramientas.CALCULADORA,
        nombres=("calculadora", "calculador", "calculadora cientifica"),
        pistas=("calcular", "calcule", "hacer cuentas", "haga cuentas", "operaciones", "sume y reste", "sumar y restar"),
    ),
    Plantilla(
        clave="adivina",
        titulo="Adivina el número",
        archivo="adivina_el_numero",
        descripcion="un juego en el que el ordenador piensa un número y tú lo adivinas",
        uso="Escribe un número en cada intento; te dice si es más grande o más pequeño.",
        codigo=juegos.ADIVINA,
        nombres=("adivina el numero", "adivinar el numero", "adivinar numeros", "adivina un numero",
                 "adivinar un numero", "adivine el numero", "adivine un numero", "adivinanza de numeros",
                 "numero secreto", "adivinar"),
        pistas=("adivine", "adivina", "piense un numero"),
        valores={"minimo": 1, "maximo": 100, "intentos": None},
        leer=_leer_adivina,
        detalle=lambda v: "del %d al %d, con %d intentos" % (v["minimo"], v["maximo"], v["intentos"]),
        juego=True,
    ),
    Plantilla(
        clave="contrasenas",
        titulo="Generador de contraseñas",
        archivo="contrasenas",
        descripcion="un generador de contraseñas seguras al azar",
        uso="Cada vez que lo ejecutas te da contraseñas nuevas.",
        codigo=herramientas.CONTRASENAS,
        nombres=("generador de contrasenas", "generador de claves", "contrasenas", "contrasena", "claves seguras",
                 "passwords", "password"),
        pistas=("clave segura", "claves"),
        valores={"largo": 16, "cuantas": 5},
        leer=_leer_contrasenas,
        detalle=lambda v: "%d contraseñas de %d caracteres" % (v["cuantas"], v["largo"]),
    ),
    Plantilla(
        clave="temporizador",
        titulo="Temporizador",
        archivo="temporizador",
        descripcion="un temporizador: cuenta atrás y avisa con un pitido al acabar",
        uso="Ejecútalo y espera; también se le puede dar otro tiempo: python3 temporizador.py 90",
        codigo=herramientas.TEMPORIZADOR,
        nombres=("temporizador", "cuenta atras", "cuenta regresiva", "alarma", "timer"),
        pistas=("avise cuando", "avise en", "me avise"),
        valores={"segundos": 300, "texto_tiempo": "5 minutos"},
        leer=_leer_temporizador,
        detalle=lambda v: "de %s" % v["texto_tiempo"],
    ),
    Plantilla(
        clave="cronometro",
        titulo="Cronómetro",
        archivo="cronometro",
        descripcion="un cronómetro con vueltas",
        uso="Intro para empezar, Intro para cada vuelta y «p» para parar.",
        codigo=herramientas.CRONOMETRO,
        nombres=("cronometro", "stopwatch"),
        pistas=("mida el tiempo", "medir el tiempo", "cuanto tardo", "cuanto tarda"),
    ),
    Plantilla(
        clave="reloj",
        titulo="Reloj",
        archivo="reloj",
        descripcion="un reloj que enseña la hora y la fecha en la terminal, cada segundo",
        uso="Ctrl+C para pararlo.",
        codigo=herramientas.RELOJ,
        nombres=("reloj", "reloj digital"),
        pistas=("hora en tiempo real", "la hora cada segundo"),
    ),
    Plantilla(
        clave="pomodoro",
        titulo="Pomodoro",
        archivo="pomodoro",
        descripcion="un temporizador Pomodoro: ratos de trabajo con descansos",
        uso="Ejecútalo al empezar a trabajar; avisa con un pitido en cada cambio.",
        codigo=herramientas.POMODORO,
        nombres=("pomodoro", "temporizador pomodoro"),
        pistas=("tiempo de estudio", "descansos"),
        valores={"trabajo": 25, "descanso": 5, "vueltas": 4},
        leer=_leer_pomodoro,
        detalle=lambda v: "%d minutos de trabajo y %d de descanso, %d veces" % (v["trabajo"], v["descanso"], v["vueltas"]),
    ),
    Plantilla(
        clave="tabla",
        titulo="Tabla de multiplicar",
        archivo="tabla_de_multiplicar",
        descripcion="la tabla de multiplicar de un número, con preguntas para practicar",
        uso="Te enseña la tabla y luego, si quieres, te pregunta.",
        codigo=herramientas.TABLA,
        nombres=("tabla de multiplicar", "tablas de multiplicar", "tabla del"),
        pistas=("multiplicar",),
        valores={"numero": 0, "hasta": 10},
        leer=_leer_tabla,
        detalle=lambda v: ("del %d" % v["numero"]) if v["numero"] else "",
    ),
    Plantilla(
        clave="conversor",
        titulo="Conversor de unidades",
        archivo="conversor",
        descripcion="un conversor de medidas: longitud, peso, volumen, tiempo, datos y temperatura",
        uso="Escribe por ejemplo «100 km a millas» o «30 c a f»; «salir» para terminar.",
        codigo=herramientas.CONVERSOR,
        nombres=("conversor de unidades", "convertidor de unidades", "conversor", "convertidor",
                 "convertir unidades", "conversor de medidas"),
        pistas=("convierta", "convertir", "kilometros a millas", "grados"),
    ),
    Plantilla(
        clave="escaner",
        titulo="Escáner de puertos",
        archivo="escaner_de_puertos",
        descripcion="un escáner de puertos: mira qué puertos tiene abiertos un aparato de la red",
        uso="Ejecútalo y dile qué aparato mirar (o pásaselo: python3 escaner_de_puertos.py 192.168.1.1).",
        codigo=herramientas.ESCANER,
        nombres=("escaner de puertos", "escaner de red", "escanear puertos", "escanee los puertos", "escanee puertos",
                 "analizador de puertos", "scanner de puertos", "port scanner", "escaner"),
        pistas=("puertos", "puerto", "escanee", "escanear", "escanea"),
        valores={"equipo": "127.0.0.1", "desde": 1, "hasta": 1024},
        leer=_leer_escaner,
        detalle=lambda v: "para %s, puertos del %d al %d" % (v["equipo"], v["desde"], v["hasta"]),
    ),
    Plantilla(
        clave="servidor",
        titulo="Servidor web",
        archivo="servidor_web",
        descripcion="un servidor web que comparte una carpeta en tu red",
        uso="Ejecútalo y abre en el navegador la dirección que sale; Ctrl+C para pararlo.",
        codigo=herramientas.SERVIDOR,
        nombres=("servidor web", "servidor http", "servidor de archivos", "servidor", "server web", "web server"),
        pistas=("comparta archivos", "compartir archivos", "pagina web local"),
        valores={"puerto": 8000, "carpeta": "."},
        leer=_leer_servidor,
        detalle=lambda v: "en el puerto %d" % v["puerto"],
    ),
    Plantilla(
        clave="monitor",
        titulo="Monitor del sistema",
        archivo="monitor",
        descripcion="un monitor que enseña cómo van el procesador, la memoria y el disco",
        uso="Se actualiza solo; Ctrl+C para pararlo.",
        codigo=herramientas.MONITOR,
        nombres=("monitor del sistema", "monitor de sistema", "monitor de recursos", "monitor del ordenador",
                 "administrador de tareas"),
        pistas=("uso de la cpu", "uso del procesador", "memoria ram", "rendimiento", "monitor"),
        valores={"cada": 2},
        leer=_leer_monitor,
    ),
    Plantilla(
        clave="tareas",
        titulo="Lista de tareas",
        archivo="tareas",
        descripcion="una lista de tareas que se guarda entre una vez y otra",
        uso="Órdenes: añadir <tarea>, ver, hecha <número>, borrar <número>, salir.",
        codigo=herramientas.TAREAS,
        nombres=("lista de tareas", "gestor de tareas", "tareas pendientes", "lista de pendientes", "todo list",
                 "lista de cosas que hacer", "tareas"),
        pistas=("pendientes", "apuntar tareas"),
        valores={"datos": "tareas.json"},
    ),
    Plantilla(
        clave="agenda",
        titulo="Agenda de contactos",
        archivo="agenda",
        descripcion="una agenda de contactos (nombre, teléfono y correo) que se guarda",
        uso="Órdenes: añadir, ver, buscar <texto>, borrar <nombre>, salir.",
        codigo=herramientas.AGENDA,
        nombres=("agenda de contactos", "agenda", "contactos", "libreta de direcciones", "agenda telefonica"),
        pistas=("telefonos", "guardar contactos"),
        valores={"datos": "contactos.json"},
    ),
    Plantilla(
        clave="diario",
        titulo="Diario",
        archivo="diario",
        descripcion="un diario o bloc de notas que apunta lo que escribes con la fecha",
        uso="Escribe lo que quieras apuntar; «ver» para leerlo y «salir» para terminar.",
        codigo=herramientas.DIARIO,
        nombres=("diario", "bloc de notas", "cuaderno de notas", "apuntes", "notas"),
        pistas=("apuntar cosas", "escribir notas"),
        valores={"datos": "diario.txt"},
    ),
    Plantilla(
        clave="gastos",
        titulo="Control de gastos",
        archivo="gastos",
        descripcion="un control de gastos: apuntas lo que gastas y te dice el total por categorías",
        uso="Escribe «12,50 comida pan y leche» para apuntar; «total», «mes», «ver» o «salir».",
        codigo=herramientas.GASTOS,
        nombres=("control de gastos", "gestor de gastos", "gastos", "presupuesto", "finanzas personales",
                 "contabilidad", "cuentas de casa"),
        pistas=("dinero", "ahorrar", "gaste"),
        valores={"datos": "gastos.csv", "moneda": "€"},
        leer=_leer_gastos,
    ),
    Plantilla(
        clave="organizador",
        titulo="Organizador de archivos",
        archivo="organizador",
        descripcion="un organizador que ordena los archivos de una carpeta en subcarpetas por tipo",
        uso="Te enseña lo que va a mover y pregunta antes de hacerlo.",
        codigo=herramientas.ORGANIZADOR,
        nombres=("organizador de archivos", "organizador", "ordenar archivos", "ordene archivos", "ordene los archivos",
                 "organice archivos", "organice los archivos", "organizar archivos", "organizar los archivos",
                 "clasificar archivos", "clasifique los archivos", "ordenar los archivos", "limpiar descargas"),
        pistas=("por tipo", "descargas"),
        valores={"carpeta": ""},
        leer=_leer_organizador,
        detalle=lambda v: ("para la carpeta %s" % v["carpeta"]) if v["carpeta"] else "",
    ),
    Plantilla(
        clave="copia",
        titulo="Copia de seguridad",
        archivo="copia_de_seguridad",
        descripcion="una copia de seguridad: guarda una carpeta en un .zip con la fecha",
        uso="Ejecútalo cada vez que quieras una copia; guarda las últimas y borra las viejas.",
        codigo=herramientas.COPIA,
        nombres=("copia de seguridad", "copias de seguridad", "backup", "backups", "respaldo"),
        pistas=("copie la carpeta", "haga copias"),
        valores={"carpeta": "", "destino": "copias_de_seguridad", "guardar": 10},
        leer=_leer_copia,
        detalle=lambda v: ("de la carpeta %s" % v["carpeta"]) if v["carpeta"] else "",
    ),
    Plantilla(
        clave="buscador",
        titulo="Buscador de texto",
        archivo="buscador",
        descripcion="un buscador de texto en todos los archivos de una carpeta",
        uso="Ejecútalo y dile qué buscar (o: python3 buscador.py hola carpeta).",
        codigo=herramientas.BUSCADOR,
        nombres=("buscador de texto", "buscador de palabras", "buscador", "buscar texto en archivos",
                 "busque texto en archivos", "buscar palabras en archivos", "grep"),
        pistas=("busque", "buscar"),
        valores={"carpeta": "."},
    ),
    Plantilla(
        clave="contador",
        titulo="Contador de palabras",
        archivo="contador_de_palabras",
        descripcion="un contador de líneas, palabras y letras de un archivo, con las palabras más repetidas",
        uso="Ejecútalo y dile qué archivo contar.",
        codigo=herramientas.CONTADOR,
        nombres=("contador de palabras", "contar palabras", "cuente las palabras", "cuente palabras",
                 "contar las palabras", "contador de letras"),
        pistas=("palabras",),
        valores={"datos": ""},
        leer=_leer_contador,
    ),
    Plantilla(
        clave="renombrador",
        titulo="Renombrador de archivos",
        archivo="renombrador",
        descripcion="un renombrador que cambia el nombre de muchos archivos a la vez",
        uso="Te enseña cómo quedarán los nombres y pregunta antes de cambiarlos.",
        codigo=herramientas.RENOMBRADOR,
        nombres=("renombrador", "renombrar archivos", "renombre archivos", "renombre los archivos",
                 "renombrar los archivos", "cambiar el nombre de los archivos", "cambie el nombre de los archivos"),
        pistas=("renombrar", "renombre"),
        valores={"carpeta": ".", "prefijo": "archivo", "extension": ""},
        leer=_leer_renombrador,
    ),
    Plantilla(
        clave="dados",
        titulo="Dados",
        archivo="dados",
        descripcion="un lanzador de dados",
        uso="Intro para tirar, o escribe «2d20»; «salir» para terminar.",
        codigo=juegos.DADOS,
        nombres=("dados", "dado", "tirar dados", "tire dados", "lanzar dados", "lanzador de dados"),
        pistas=("tirada",),
        valores={"cuantos": 2, "caras": 6},
        leer=_leer_dados,
        detalle=lambda v: "%d de %d caras" % (v["cuantos"], v["caras"]),
        juego=True,
    ),
    Plantilla(
        clave="sorteo",
        titulo="Sorteo",
        archivo="sorteo",
        descripcion="un sorteo: elige al azar entre las cosas que le digas",
        uso="Escribe las opciones separadas por comas.",
        codigo=juegos.SORTEO,
        nombres=("sorteo", "sorteador", "elegir al azar", "elija al azar", "ruleta de nombres"),
        pistas=("al azar", "aleatorio"),
    ),
    Plantilla(
        clave="piedra",
        titulo="Piedra, papel o tijera",
        archivo="piedra_papel_tijera",
        descripcion="el juego de piedra, papel o tijera contra el ordenador",
        uso="Escribe piedra, papel o tijera; «salir» para terminar.",
        codigo=juegos.PIEDRA_PAPEL_TIJERA,
        nombres=("piedra papel tijera", "piedra papel o tijera", "piedra papel y tijera", "piedra papel tijeras",
                 "piedra papel o tijeras"),
        pistas=("piedra",),
        juego=True,
    ),
    Plantilla(
        clave="ahorcado",
        titulo="El ahorcado",
        archivo="ahorcado",
        descripcion="el juego del ahorcado",
        uso="Escribe una letra (o la palabra entera) en cada turno.",
        codigo=juegos.AHORCADO,
        nombres=("ahorcado",),
        pistas=("adivinar palabras", "adivine la palabra", "adivinar la palabra"),
        juego=True,
    ),
    Plantilla(
        clave="tres_en_raya",
        titulo="Tres en raya",
        archivo="tres_en_raya",
        descripcion="el tres en raya contra el ordenador",
        uso="Elige casilla con un número del 1 al 9.",
        codigo=juegos.TRES_EN_RAYA,
        nombres=("tres en raya", "tres en linea", "3 en raya", "3 en linea", "tic tac toe", "tateti", "tres en ralla"),
        juego=True,
    ),
    Plantilla(
        clave="preguntas",
        titulo="Preguntas de cultura general",
        archivo="preguntas",
        descripcion="un juego de preguntas de cultura general",
        uso="Contesta con a, b, c o d.",
        codigo=juegos.PREGUNTAS,
        nombres=("juego de preguntas", "preguntas y respuestas", "trivial", "quiz", "concurso de preguntas",
                 "test de cultura", "cultura general"),
        pistas=("preguntas",),
        valores={"cuantas": 10},
        leer=_leer_preguntas,
        juego=True,
    ),
    Plantilla(
        clave="serpiente",
        titulo="La serpiente",
        archivo="serpiente",
        descripcion="el juego de la serpiente en la terminal",
        uso="Muévela con las flechas; «q» para salir.",
        codigo=juegos.SERPIENTE,
        nombres=("serpiente", "snake", "culebra", "viborita"),
        valores={"velocidad": 100},
        leer=_leer_serpiente,
        juego=True,
    ),
]

_POR_CLAVE = {p.clave: p for p in PLANTILLAS}


def plantilla(clave: str) -> Plantilla:
    return _POR_CLAVE[clave]


def _aparece(frase: str, n: str) -> bool:
    return re.search(r"(?<!\w)%s(?!\w)" % re.escape(frase), n) is not None


def buscar_plantilla(n: str, con_pistas: bool = False) -> Optional[Plantilla]:
    """La plantilla que nombra la frase (ya pasada por :func:`llano`).

    Con ``con_pistas`` también valen sus pistas («un programa que escanee los
    puertos»), que solo se usan si la frase no se entiende de otra manera.
    """
    mejor: Optional[Plantilla] = None
    largo = 0
    for candidata in PLANTILLAS:
        frases = candidata.nombres + (candidata.pistas if con_pistas else ())
        for frase in frases:
            if len(frase) > largo and _aparece(frase, n):
                mejor, largo = candidata, len(frase)
    return mejor


def juegos_que_se_saben() -> List[Plantilla]:
    return [p for p in PLANTILLAS if p.juego]
