"""Ayudas que usa el código traducido mientras se ejecuta (se llaman ``_es``).

El código que sale de las frases en español llama a estas funciones cuando
Python, tal cual, no hace lo que espera una persona: mostrar «verdadero» en
vez de ``True`` o «3,5» en vez de ``3.5``, contar de 1 a 10 incluyendo el 10,
pedir un dato y quedarse con un número si se escribe un número...
"""

from __future__ import annotations

import builtins
import enum
import math
import re
import sys
import types
from typing import Any, Callable, Dict, Iterable, List, Optional

__all__ = ["Ayudas", "crear_espacio"]

_RE_ENTERO = re.compile(r"^[-+]?\d+$")
_RE_DECIMAL = re.compile(r"^[-+]?(?:\d+[.,]\d*|[.,]\d+)$")


def _es_clave(valor: Any) -> bool:
    """Un texto o un número (o varios juntos): sirve de clave, no tiene datos dentro."""
    return valor is None or isinstance(valor, (str, int, float, complex, bytes, tuple, frozenset))


class _Datos:
    """Los datos de una ficha o de un objeto: ``_es.datos(persona)['edad'] = 30``."""

    __slots__ = ("_ayudas", "_objeto", "_mapa")

    def __init__(self, ayudas: Any, objeto: Any, mapa: Any = None) -> None:
        self._ayudas = ayudas
        self._objeto = objeto
        self._mapa = mapa

    def __getitem__(self, clave: Any) -> Any:
        return self._ayudas.dato(self._objeto, clave, self._mapa)

    def __setitem__(self, clave: Any, valor: Any) -> None:
        self._ayudas.poner_dato(self._objeto, clave, valor, self._mapa)

    def __delitem__(self, clave: Any) -> None:
        if self._mapa is not None and _es_clave(self._objeto):
            del self._mapa[self._objeto]
        elif isinstance(self._objeto, dict):
            del self._objeto[clave]
        else:
            delattr(self._objeto, clave)


class ErrorEs(Exception):
    """Un error con el mensaje ya en español."""


def _numero_de_texto(texto: str) -> Any:
    """``"5"`` → 5, ``"3,5"`` → 3.5; si no es un número, el texto tal cual."""
    limpio = texto.strip()
    if _RE_ENTERO.match(limpio):
        return int(limpio)
    if _RE_DECIMAL.match(limpio):
        return float(limpio.replace(",", "."))
    return texto


def _decimal(valor: float) -> str:
    if math.isinf(valor):
        return "infinito" if valor > 0 else "menos infinito"
    if math.isnan(valor):
        return "no es un número"
    if valor == int(valor) and abs(valor) < 1e16:
        return str(int(valor))
    texto = repr(valor)
    # Como una calculadora: 10 / 3 → 3,33333333333 y 0,1 + 0,2 → 0,3.
    corto = "%.12g" % valor
    if ("e" in corto) == ("e" in texto):
        texto = corto
    return texto.replace(".", ",")


def _tiene_decimales(valores: Iterable[Any]) -> bool:
    for v in valores:
        if isinstance(v, float) and not (v == int(v) if math.isfinite(v) else False):
            return True
    return False


class Nombres(list):
    """Nombres de archivos o carpetas: una lista que se enseña con un nombre en cada línea."""


class _Pantalla:
    """Hace de salida estándar para un programa de Python: escribe por donde la sesión."""

    def __init__(self, ayudas: "Ayudas") -> None:
        self._ayudas = ayudas

    def write(self, texto: str) -> int:
        self._ayudas.escribir(texto)
        return len(texto)

    def flush(self) -> None:
        pass

    def isatty(self) -> bool:
        return False


#: Marca de «todavía no se ha enseñado nada» (None también es un valor).
SIN_ENSENAR: Any = object()


class Ayudas:
    """El objeto ``_es`` que ve el código traducido.

    :param salida: función que escribe texto tal cual, sin añadir saltos de
        línea (por defecto, en la salida estándar).
    :param leer: función para pedir texto (por defecto, ``input``).
    """

    ErrorEs = ErrorEs

    def __init__(
        self,
        salida: Optional[Callable[[str], Any]] = None,
        leer: Optional[Callable[[str], str]] = None,
    ) -> None:
        self._salida = salida
        self._leer = leer
        #: Lo último que se ha enseñado en pantalla (cuando ha sido una sola
        #: cosa): la consola lo recuerda como «eso».
        self.ultimo_ensenado: Any = SIN_ENSENAR

    # ------------------------------------------------------------------
    # Mostrar
    # ------------------------------------------------------------------
    def texto(self, valor: Any, dentro: bool = False) -> str:
        """Cómo se enseña un valor a una persona."""
        if valor is True:
            return "verdadero"
        if valor is False:
            return "falso"
        if valor is None:
            return "nada"
        if isinstance(valor, float):
            return _decimal(valor)
        if isinstance(valor, enum.Enum):
            return valor.name  # una opción de una enumeración se enseña por su nombre
        if isinstance(valor, str):
            return repr(valor) if dentro else valor
        if isinstance(valor, range):
            valor = list(valor)
        if isinstance(valor, Nombres) and not dentro:
            # «muestra los archivos»: como en una terminal, uno debajo de otro.
            return "\n".join(str(x) for x in valor) if valor else "(ninguno)"
        if isinstance(valor, (list, tuple, set, frozenset)):
            elementos = list(valor)
            if isinstance(valor, (set, frozenset)):
                try:
                    elementos = sorted(elementos)
                except TypeError:
                    pass
            separador = "; " if _tiene_decimales(elementos) else ", "
            interior = separador.join(self.texto(x, True) for x in elementos)
            if isinstance(valor, tuple):
                return "(%s%s)" % (interior, "," if len(elementos) == 1 else "")
            if isinstance(valor, (set, frozenset)):
                return "{%s}" % interior if elementos else "conjunto vacío"
            return "[%s]" % interior
        if isinstance(valor, dict):
            separador = "; " if _tiene_decimales(valor.values()) else ", "
            return "{%s}" % separador.join(
                "%s: %s" % (self.texto(k, True), self.texto(v, True)) for k, v in valor.items()
            )
        if isinstance(valor, types.ModuleType):
            return "módulo %s" % valor.__name__
        if isinstance(valor, type):
            return "clase %s" % valor.__name__
        if isinstance(valor, (types.FunctionType, types.BuiltinFunctionType, types.MethodType)):
            return "función %s" % getattr(valor, "__name__", "?")
        clase = type(valor)
        if clase.__repr__ is object.__repr__ and clase.__str__ is object.__str__:
            datos = getattr(valor, "__dict__", None)
            if datos:
                return "%s(%s)" % (
                    clase.__name__,
                    ", ".join("%s=%s" % (k, self.texto(v, True)) for k, v in datos.items() if not k.startswith("_")),
                )
            return "%s()" % clase.__name__
        return str(valor) if not dentro else repr(valor)

    def imprimir(self, *valores: Any, sep: str = " ", end: str = "\n", file: Any = None, flush: bool = False) -> None:
        """``print`` en español: «verdadero», «3,5»..."""
        texto = sep.join(self.texto(v) for v in valores) + end
        if file is not None and file is not sys.stdout:
            file.write(texto)
            if flush:
                file.flush()
            return
        if len(valores) == 1:
            self.ultimo_ensenado = valores[0]
        self.escribir(texto)

    def escribir(self, texto: str) -> None:
        """Escribe texto tal cual (sin añadir un salto de línea)."""
        if self._salida is not None:
            self._salida(texto)
            return
        sys.stdout.write(texto)
        sys.stdout.flush()

    def ver(self, valor: Any) -> Any:
        """Enseña el valor de una frase que solo calcula algo («5 más 3»)."""
        if valor is not None:
            self.imprimir(valor)
        return None

    def contestar(self, valor: Any) -> Any:
        """Contesta a una pregunta: «Sí.» o «No.» si es de sí o no; si no, lo que se pide."""
        if valor is True or valor is False:
            self.escribir("Sí.\n" if valor else "No.\n")
            return None
        return self.ver(valor)

    # ------------------------------------------------------------------
    # Pedir datos
    # ------------------------------------------------------------------
    def _input(self, mensaje: Any) -> str:
        mensaje = "" if mensaje is None else str(mensaje)
        if self._leer is not None:
            return self._leer(mensaje)
        return builtins.input(mensaje)

    def _preguntar(self, mensaje: Any) -> str:
        """Hace la pregunta dejando un hueco para que lo tecleado no vaya pegado a ella."""
        mensaje = "" if mensaje is None else str(mensaje)
        if mensaje and not mensaje[-1].isspace():
            mensaje += " "
        return self._input(mensaje)

    def pedir(self, mensaje: Any = "") -> Any:
        """Pide un dato. Si la respuesta es un número, devuelve el número."""
        return _numero_de_texto(self._preguntar(mensaje))

    def pedir_texto(self, mensaje: Any = "") -> str:
        """Lo que hace ``input``: escribe el mensaje tal cual y devuelve lo tecleado."""
        return self._input(mensaje)

    def pedir_numero(self, mensaje: Any = "") -> Any:
        """Pide un número y vuelve a preguntar hasta que lo sea."""
        while True:
            respuesta = _numero_de_texto(self._preguntar(mensaje))
            if isinstance(respuesta, (int, float)):
                return respuesta
            self.imprimir("Eso no es un número. Escribe un número, por favor.")

    def numero(self, valor: Any) -> Any:
        """Convierte en número (``"3,5"`` → 3.5, ``"7"`` → 7)."""
        if isinstance(valor, bool):
            return int(valor)
        if isinstance(valor, (int, float)):
            return valor
        if isinstance(valor, str):
            resultado = _numero_de_texto(valor)
            if isinstance(resultado, (int, float)):
                return resultado
            raise ErrorEs("«%s» no es un número." % valor)
        return float(valor)

    # ------------------------------------------------------------------
    # Rangos y posiciones (contando desde 1)
    # ------------------------------------------------------------------
    def rango(self, inicio: Any, fin: Any, paso: Any = None) -> range:
        """De ``inicio`` a ``fin``, los dos incluidos; hacia atrás si hace falta."""
        inicio = self._entero(inicio)
        fin = self._entero(fin)
        if paso is None:
            paso = 1 if fin >= inicio else -1
        else:
            paso = self._entero(paso)
            if paso == 0:
                raise ErrorEs("No se puede contar de 0 en 0.")
            paso = abs(paso) if fin >= inicio else -abs(paso)
        return range(inicio, fin + (1 if paso > 0 else -1), paso)

    def _entero(self, valor: Any) -> int:
        if isinstance(valor, bool):
            return int(valor)
        if isinstance(valor, int):
            return valor
        if isinstance(valor, float) and valor == int(valor):
            return int(valor)
        if isinstance(valor, str):
            numero = _numero_de_texto(valor)
            if isinstance(numero, int):
                return numero
        raise ErrorEs("Para contar hacen falta números enteros, y «%s» no lo es." % self.texto(valor))

    def posicion(self, coleccion: Any, elemento: Any) -> int:
        """Posición (desde 1) de un elemento."""
        try:
            return coleccion.index(elemento) + 1
        except ValueError:
            raise ErrorEs("%s no está en %s." % (self.texto(elemento, True), self.texto(coleccion, True))) from None

    def elemento(self, coleccion: Any, posicion: Any) -> Any:
        """El elemento en la posición ``posicion`` (la primera es la 1)."""
        n = self._entero(posicion)
        if n == 0:
            raise ErrorEs("Las posiciones empiezan en 1 (la primera es la 1).")
        indice = n - 1 if n > 0 else n
        try:
            return coleccion[indice]
        except IndexError:
            raise ErrorEs("No hay posición %d: solo hay %d elementos." % (n, len(coleccion))) from None

    def poner_elemento(self, coleccion: Any, posicion: Any, valor: Any) -> None:
        n = self._entero(posicion)
        if n == 0:
            raise ErrorEs("Las posiciones empiezan en 1 (la primera es la 1).")
        indice = n - 1 if n > 0 else n
        try:
            coleccion[indice] = valor
        except IndexError:
            raise ErrorEs("No hay posición %d: solo hay %d elementos." % (n, len(coleccion))) from None

    def trozo(self, coleccion: Any, desde: Any = None, hasta: Any = None) -> Any:
        """Del elemento ``desde`` al ``hasta`` (desde 1, los dos incluidos)."""
        a = None if desde is None else max(self._entero(desde) - 1, 0)
        b = None if hasta is None else self._entero(hasta)
        return coleccion[a:b]

    # ------------------------------------------------------------------
    # Datos de diccionarios y objetos
    # ------------------------------------------------------------------
    def dato(self, objeto: Any, clave: Any, mapa: Any = None) -> Any:
        """«nombre de persona»: ``persona['nombre']`` o ``persona.nombre``.

        Con ``mapa`` («el precio de fruta», habiendo un diccionario «precios»):
        si «fruta» es un texto o un número, es la clave con la que se busca
        en el diccionario; si es una ficha o un objeto, se le pide su dato.
        """
        if mapa is not None and _es_clave(objeto):
            return mapa[objeto]
        if isinstance(objeto, dict):
            if clave in objeto:
                return objeto[clave]
            if isinstance(clave, str):
                for k in objeto:
                    if isinstance(k, str) and k.lower() == clave.lower():
                        return objeto[k]
            raise ErrorEs("No hay ningún dato «%s» en %s." % (clave, self.texto(objeto, True)))
        if isinstance(clave, str) and hasattr(objeto, clave):
            return getattr(objeto, clave)
        raise ErrorEs("%s no tiene ningún dato «%s»." % (self.texto(objeto, True), clave))

    def poner_dato(self, objeto: Any, clave: Any, valor: Any, mapa: Any = None) -> None:
        if mapa is not None and _es_clave(objeto):
            mapa[objeto] = valor
        elif isinstance(objeto, dict):
            objeto[clave] = valor
        else:
            setattr(objeto, clave, valor)

    def clave(self, diccionario: Any, palabra: Any, valor: Any) -> Any:
        """«quita nombre de agenda»: la clave «nombre» si la hay; si no, lo que guarda «nombre»."""
        try:
            if palabra not in diccionario and valor in diccionario:
                return valor
        except TypeError:
            pass
        return palabra

    def datos(self, objeto: Any, mapa: Any = None) -> "_Datos":
        """Para guardar en «la edad de persona» sin saber si es una ficha o un objeto."""
        return _Datos(self, objeto, mapa)

    # ------------------------------------------------------------------
    # Otros
    # ------------------------------------------------------------------
    def largo(self, valor: Any) -> int:
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            return len(str(valor).replace("-", "").replace(".", ""))
        return len(valor)

    def leer_archivo(self, ruta: Any) -> str:
        with open(str(ruta), encoding="utf-8") as archivo:
            return archivo.read()

    def lineas_archivo(self, ruta: Any) -> List[str]:
        with open(str(ruta), encoding="utf-8") as archivo:
            return archivo.read().splitlines()

    def escribir_archivo(self, ruta: Any, contenido: Any, anadir: bool = False) -> None:
        if isinstance(contenido, (list, tuple)):
            texto = "\n".join(self.texto(x) for x in contenido) + "\n"
        else:
            texto = self.texto(contenido)
            if anadir and not texto.endswith("\n"):
                texto += "\n"
        with open(str(ruta), "a" if anadir else "w", encoding="utf-8") as archivo:
            archivo.write(texto)

    def tipo(self, valor: Any) -> str:
        """El tipo de un valor, en español: «número entero», «texto»..."""
        if isinstance(valor, bool):
            return "verdadero o falso"
        nombres = {
            int: "número entero", float: "número decimal", str: "texto", list: "lista", dict: "diccionario",
            set: "conjunto", tuple: "tupla", range: "rango", type(None): "nada",
        }
        for clase, nombre in nombres.items():
            if isinstance(valor, clase):
                return nombre
        if isinstance(valor, types.ModuleType):
            return "módulo"
        if isinstance(valor, type):
            return "clase"
        if callable(valor):
            return "función"
        return type(valor).__name__

    def unir(self, elementos: Iterable[Any], separador: str = " ") -> str:
        """Une los elementos en un texto: «une lista con comas»."""
        return separador.join(self.texto(x) for x in elementos)

    def invertir(self, valor: Any) -> Any:
        if isinstance(valor, str):
            return valor[::-1]
        if isinstance(valor, tuple):
            return valor[::-1]
        return list(reversed(list(valor)))

    def al_azar(self, inicio: Any, fin: Any) -> Any:
        import random

        if isinstance(inicio, float) or isinstance(fin, float):
            return random.uniform(inicio, fin)
        a, b = self._entero(inicio), self._entero(fin)
        return random.randint(min(a, b), max(a, b))

    # Cada área del diccionario pone sus ayudas debajo de su marca.
    # --- área: texto ---
    def texto_sin_tildes(self, valor: Any) -> str:
        """El texto sin tildes ni diéresis: «canción» → «cancion» (la ñ se queda)."""
        import unicodedata

        texto = valor if isinstance(valor, str) else self.texto(valor)
        partes = []
        for letra in texto:
            if letra in "ñÑ":
                partes.append(letra)
                continue
            descompuesta = unicodedata.normalize("NFD", letra)
            partes.append("".join(c for c in descompuesta if not unicodedata.combining(c)))
        return unicodedata.normalize("NFC", "".join(partes))

    def texto_es_palindromo(self, valor: Any) -> bool:
        """Si se lee igual del derecho y del revés, sin mirar mayúsculas, espacios, signos ni tildes."""
        letras = [c for c in self.texto_sin_tildes(valor).lower() if c.isalnum()]
        return letras == letras[::-1]

    def texto_es_anagrama(self, uno: Any, otro: Any) -> bool:
        """Si dos textos tienen las mismas letras, sin mirar mayúsculas, espacios, signos ni tildes."""

        def letras(valor: Any) -> List[str]:
            return sorted(c for c in self.texto_sin_tildes(valor).lower() if c.isalnum())

        return letras(uno) == letras(otro)

    # --- área: colecciones ---
    # --- área: funciones ---
    # --- área: comprensiones ---
    # --- área: sentencias ---
    def sentencias_error(self, error: Any = None) -> str:
        """«muestra el error» dentro de un «si falla»: qué ha fallado, explicado en español."""
        if error is None:
            error = sys.exc_info()[1]
        if error is None:
            return "no ha fallado nada"
        from .errores import explicar_excepcion

        return explicar_excepcion(error)

    def sentencias_pedir_entero(self, mensaje: str = "") -> int:
        """«pide un número entero»: vuelve a preguntar hasta que se escriba uno sin decimales."""
        while True:
            respuesta = self.pedir_numero(mensaje)
            if isinstance(respuesta, int) or (isinstance(respuesta, float) and respuesta.is_integer()):
                return int(respuesta)
            self.imprimir("Eso no es un número entero. Escribe un número sin decimales, por favor.")

    # --- área: archivos y sistema ---
    def archivos_anadir(self, ruta: Any, contenido: Any) -> None:
        """Añade al final de un archivo, siempre en una línea nueva (una lista, un elemento por línea)."""
        import os

        ruta = str(ruta)
        if isinstance(contenido, (list, tuple)):
            texto = "".join(self.texto(x) + "\n" for x in contenido)
        else:
            texto = self.texto(contenido)
            if not texto.endswith("\n"):
                texto += "\n"
        if os.path.isfile(ruta) and os.path.getsize(ruta) > 0:
            # Si lo de antes no acababa en salto de línea, lo nuevo va en otra línea.
            with open(ruta, "rb") as archivo:
                archivo.seek(-1, os.SEEK_END)
                if archivo.read(1) not in (b"\n", b"\r"):
                    texto = "\n" + texto
        with open(ruta, "a", encoding="utf-8") as archivo:
            archivo.write(texto)

    def nombres(self, nombres: Iterable[Any]) -> "Nombres":
        """Nombres de archivos o carpetas, por orden alfabético (se enseñan uno en cada línea)."""
        return Nombres(sorted(str(x) for x in nombres))

    def reemplazar_en_archivo(self, ruta: Any, viejo: Any, nuevo: Any) -> None:
        """Cambia dentro de un archivo cada trozo ``viejo`` por ``nuevo``."""
        ruta = str(ruta)
        with open(ruta, encoding="utf-8") as archivo:
            texto = archivo.read()
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(texto.replace(self.texto(viejo), self.texto(nuevo)))

    def archivos_de(self, carpeta: Any = None, extension: str = "", carpetas: bool = False) -> "Nombres":
        """Los archivos (o las carpetas) de una carpeta, por orden alfabético.

        Llevan delante la carpeta («fotos/a.png»), para poder usarlos desde
        donde se está; los de la carpeta actual, solo el nombre.
        """
        import os

        aqui = carpeta is None or str(carpeta) in ("", ".") or os.path.abspath(str(carpeta)) == os.getcwd()
        base = "." if aqui else str(carpeta)
        resultado = []
        for nombre in sorted(os.listdir(base)):
            ruta = nombre if aqui else os.path.join(base, nombre)
            if carpetas != os.path.isdir(ruta):
                continue
            if extension and not nombre.lower().endswith(extension.lower()):
                continue
            resultado.append(ruta)
        return Nombres(resultado)

    def archivos_guardar_csv(self, ruta: Any, filas: Any) -> None:
        """Guarda una tabla en un archivo CSV: cada fila es una lista (o un diccionario columna → valor)."""
        import csv

        def celda(valor: Any) -> Any:
            if valor is None:
                return ""
            if isinstance(valor, (int, float, str)) and not isinstance(valor, bool):
                return valor
            return self.texto(valor)

        filas = list(filas.items()) if isinstance(filas, dict) else list(filas)
        with open(str(ruta), "w", encoding="utf-8", newline="") as archivo:
            if filas and all(isinstance(fila, dict) for fila in filas):
                columnas: List[Any] = []
                for fila in filas:
                    columnas += [c for c in fila if c not in columnas]
                escritor = csv.writer(archivo)
                escritor.writerow([celda(c) for c in columnas])
                for fila in filas:
                    escritor.writerow([celda(fila.get(c)) for c in columnas])
                return
            escritor = csv.writer(archivo)
            for fila in filas:
                if isinstance(fila, (list, tuple)):
                    escritor.writerow([celda(x) for x in fila])
                else:
                    escritor.writerow([celda(fila)])

    # --- área: modulos ---
    _MODULOS_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
    _MODULOS_MESES = (
        "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
        "noviembre", "diciembre",
    )

    def _numero_entero(self, numero: Any, para_que: str) -> int:
        """El número entero que se da (o el error, dicho en español, si no lo es)."""
        if isinstance(numero, str):
            numero = _numero_de_texto(numero)
        if isinstance(numero, float) and numero.is_integer():
            numero = int(numero)
        if isinstance(numero, bool) or not isinstance(numero, int):
            raise ErrorEs("Para %s hace falta un número entero, y «%s» no lo es." % (para_que, self.texto(numero)))
        return numero

    def en_letras(self, numero: Any) -> str:
        """El número dicho con palabras: 123 → «ciento veintitrés»; 3,5 → «tres coma cinco»."""
        from . import numeros_es

        if isinstance(numero, str):
            numero = _numero_de_texto(numero)
        if isinstance(numero, bool) or not isinstance(numero, (int, float)):
            raise ErrorEs("Para decirlo con letras hace falta un número, y «%s» no lo es." % self.texto(numero))
        try:
            if isinstance(numero, float) and not numero.is_integer():
                if not math.isfinite(numero):
                    return _decimal(numero)
                cifras = ("%.12f" % abs(numero)).rstrip("0")
                entera, _, decimales = cifras.partition(".")
                return numeros_es.decimal_en_letras(int(entera), decimales, numero < 0)
            return numeros_es.en_letras(int(numero))
        except (ValueError, OverflowError):
            raise ErrorEs("Ese número es demasiado grande para decirlo con letras.") from None

    def en_romano(self, numero: Any) -> str:
        """El número en números romanos: 2024 → «MMXXIV» (del 1 al 3999)."""
        from . import numeros_es

        entero = self._numero_entero(numero, "escribirlo en números romanos")
        try:
            return numeros_es.en_romano(entero)
        except ValueError:
            raise ErrorEs("En números romanos solo se pueden escribir los números del 1 al 3999.") from None

    def de_romano(self, texto: Any) -> int:
        """El número que dice un número romano: «MMXXIV» → 2024."""
        from . import numeros_es

        try:
            return numeros_es.de_romano(str(texto))
        except ValueError:
            raise ErrorEs("«%s» no es un número romano." % self.texto(texto)) from None

    def divisores(self, numero: Any) -> List[int]:
        """Los números que dividen justo a ``numero``: de 12, [1, 2, 3, 4, 6, 12]."""
        entero = abs(self._numero_entero(numero, "buscar sus divisores"))
        if entero == 0:
            raise ErrorEs("El cero se puede dividir entre cualquier número: no tiene una lista de divisores.")
        pequenos: List[int] = []
        grandes: List[int] = []
        divisor = 1
        while divisor * divisor <= entero:
            if entero % divisor == 0:
                pequenos.append(divisor)
                if divisor != entero // divisor:
                    grandes.append(entero // divisor)
            divisor += 1
        return pequenos + grandes[::-1]

    def convertir(self, valor: Any, de: str, a: str) -> Any:
        """Pasa una medida de una unidad a otra: 5 millas son 8,04672 kilómetros."""
        from . import medidas

        if isinstance(valor, str):
            valor = _numero_de_texto(valor)
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            raise ErrorEs("Para cambiar de unidad hace falta un número, y «%s» no lo es." % self.texto(valor))
        try:
            resultado = medidas.convertir(float(valor), de, a)
        except medidas.ErrorMedida as error:
            raise ErrorEs(str(error)) from None
        resultado = float("%.10g" % resultado)  # sin el polvo de las cuentas con decimales
        return int(resultado) if resultado.is_integer() and abs(resultado) < 1e15 else resultado

    def es_primo(self, numero: Any) -> bool:
        """Si es un número primo: un entero mayor que 1 que solo se divide entre 1 y entre sí mismo."""
        if isinstance(numero, str):
            numero = _numero_de_texto(numero)
        if isinstance(numero, bool) or not isinstance(numero, (int, float)):
            raise ErrorEs("Para saber si es primo hace falta un número, y «%s» no lo es." % self.texto(numero))
        if isinstance(numero, float):
            if not numero.is_integer():
                return False
            numero = int(numero)
        if numero < 2:
            return False
        if numero < 4:
            return True
        if numero % 2 == 0:
            return False
        divisor = 3
        while divisor * divisor <= numero:
            if numero % divisor == 0:
                return False
            divisor += 2
        return True

    def _modulos_leer_fecha(self, texto: str) -> Any:
        """«25/12/2026», «25-12-26», «2026-12-25», «25 de diciembre de 2026» o «25/12» → una fecha."""
        import datetime
        import unicodedata

        limpio = " ".join(texto.strip().lower().split())
        limpio = "".join(c for c in unicodedata.normalize("NFD", limpio) if not unicodedata.combining(c))
        limpio = re.sub(r"\s*([/.-])\s*", r"\1", limpio)
        hoy = datetime.date.today()
        m = re.match(r"^(\d{4})([/-])(\d{1,2})\2(\d{1,2})$", limpio)
        if m:
            ano, mes, dia = int(m.group(1)), int(m.group(3)), int(m.group(4))
        else:
            m = re.match(r"^(\d{1,2})([/.-])(\d{1,2})(?:\2(\d{4}|\d{2}))?$", limpio)
            if m:
                dia, mes = int(m.group(1)), int(m.group(3))
                ano = int(m.group(4)) if m.group(4) else hoy.year
                if ano < 100:
                    # «5/3/90» es de 1990 y «5/3/27», de 2027.
                    ano += 2000 if ano <= hoy.year % 100 + 10 else 1900
            else:
                m = re.match(r"^(\d{1,2}) de ([a-z]+)(?: del? (\d{4}))?$", limpio)
                nombre = "septiembre" if m and m.group(2) == "setiembre" else (m.group(2) if m else "")
                if nombre not in self._MODULOS_MESES:
                    return None
                dia, mes = int(m.group(1)), self._MODULOS_MESES.index(nombre) + 1
                ano = int(m.group(3)) if m.group(3) else hoy.year
        try:
            return datetime.date(ano, mes, dia)
        except ValueError:
            return None

    def como_fecha(self, valor: Any) -> Any:
        """Un día del calendario: una fecha tal cual, o un texto como «25/12/2026» convertido en fecha."""
        import datetime

        if isinstance(valor, datetime.date):
            return valor
        if isinstance(valor, str):
            fecha = self._modulos_leer_fecha(valor)
            if fecha is not None:
                return fecha
        raise ErrorEs("«%s» no es una fecha (se escribe así: 25/12/2026)." % self.texto(valor))

    def dia_de_la_semana(self, fecha: Any) -> str:
        """El día de la semana de una fecha, en español: «lunes», «martes»..."""
        return self._MODULOS_DIAS[self.como_fecha(fecha).weekday()]

    def nombre_del_mes(self, valor: Any) -> str:
        """El nombre del mes en español: de un número (3 → «marzo») o de una fecha."""
        if isinstance(valor, str) and _RE_ENTERO.match(valor.strip()):
            valor = int(valor)
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            if valor == int(valor) and 1 <= valor <= 12:
                return self._MODULOS_MESES[int(valor) - 1]
            raise ErrorEs("Los meses van del 1 al 12, y %s no es uno de ellos." % self.texto(valor))
        return self._MODULOS_MESES[self.como_fecha(valor).month - 1]

    def fecha_en_letra(self, fecha: Any, completa: bool = False) -> str:
        """«19 de diciembre de 2026»; con ``completa``, delante el día de la semana («sábado, 19 de...»)."""
        dia = self.como_fecha(fecha)
        texto = "%d de %s de %d" % (dia.day, self._MODULOS_MESES[dia.month - 1], dia.year)
        if completa:
            texto = "%s, %s" % (self._MODULOS_DIAS[dia.weekday()], texto)
        return texto

    def proxima_fecha(self, mes: int, dia: int) -> Any:
        """La próxima vez que llega ese día del año (hoy cuenta): para «cuánto falta para Navidad»."""
        import datetime

        hoy = datetime.date.today()
        fecha = datetime.date(hoy.year, mes, dia)
        return fecha if fecha >= hoy else datetime.date(hoy.year + 1, mes, dia)

    def decir_momento(self, que: str) -> str:
        """La hora o el día de hoy, dichos con una frase: «Son las 10:30.», «Hoy es sábado, 19 de...»."""
        import datetime

        ahora = datetime.datetime.now()
        if que == "hora":
            return "%s %d:%02d." % ("Es la" if ahora.hour == 1 else "Son las", ahora.hour, ahora.minute)
        if que == "dia":
            return "Hoy es %s." % self._MODULOS_DIAS[ahora.weekday()]
        if que == "mes":
            return "Estamos en %s." % self._MODULOS_MESES[ahora.month - 1]
        if que == "año":
            return "Estamos en %d." % ahora.year
        return "Hoy es %s." % self.fecha_en_letra(ahora.date(), True)

    def fecha_mas_meses(self, fecha: Any, meses: Any) -> Any:
        """La misma fecha unos meses después (antes, si son negativos); si ese día no existe, el último del mes."""
        import calendar

        dia = self.como_fecha(fecha)
        total = dia.year * 12 + dia.month - 1 + self._entero(meses)
        ano, mes = divmod(total, 12)
        if not 1 <= ano <= 9999:
            raise ErrorEs("Esa fecha se sale del calendario (los años van del 1 al 9999).")
        return dia.replace(year=ano, month=mes + 1, day=min(dia.day, calendar.monthrange(ano, mes + 1)[1]))

    def anos_cumplidos(self, fecha: Any, hoy: Any = None) -> int:
        """Años enteros desde una fecha hasta hoy: la edad, si es el día en que se nació."""
        import datetime

        desde = self.como_fecha(fecha)
        hasta = datetime.date.today() if hoy is None else self.como_fecha(hoy)
        anos = hasta.year - desde.year
        if (hasta.month, hasta.day) < (desde.month, desde.day):
            anos -= 1
        return anos

    # --- área: clases ---
    def clases_por_objeto(self, valor: Any) -> Any:
        """Un dato de una clase que cada objeto recibe como copia propia.

        «sus trucos valen lista vacía»: cada perro tiene su propia lista (en
        Python tal cual, todos los perros compartirían la misma).
        """
        import copy

        class PorObjeto:
            nombre = ""

            def __set_name__(self, clase: Any, nombre: str) -> None:
                self.nombre = nombre

            def __get__(self, objeto: Any, clase: Any = None) -> Any:
                if objeto is None:
                    return valor
                propio = copy.deepcopy(valor)
                if self.nombre:
                    try:
                        vars(objeto)[self.nombre] = propio  # la próxima vez ya es suyo
                    except TypeError:
                        pass
                return propio

        return PorObjeto()

    def clases_texto(self, metodo: Callable[..., Any]) -> Callable[..., str]:
        """Para «al mostrarlo»: lo que devuelva el método se enseña como texto.

        Si devuelve un número, se ve el número (Python tal cual daría un
        error). Si en vez de devolver algo lo muestra («al mostrarlo: muestra
        su nombre»), se ve eso. Si no, la clase con sus datos.
        """
        import functools

        ayudas = self

        @functools.wraps(metodo)
        def como_texto(objeto: Any) -> str:
            antes = ayudas._salida
            mostrado: List[str] = []
            ayudas._salida = mostrado.append
            try:
                valor = metodo(objeto)
            finally:
                ayudas._salida = antes
            if isinstance(valor, str):
                return valor
            if valor is None and mostrado:
                return "".join(mostrado).rstrip("\n")
            if valor is None:
                datos = getattr(objeto, "__dict__", {})
                return "%s(%s)" % (
                    type(objeto).__name__,
                    ", ".join("%s=%s" % (k, ayudas.texto(v, True)) for k, v in datos.items() if not k.startswith("_")),
                )
            return ayudas.texto(valor)

        return como_texto

    # --- área: tortuga ---
    def tortuga_color(self, valor: Any) -> Any:
        """Un color guardado en una variable, como lo entiende la ventana de dibujo.

        «azul claro» → ``lightblue``; un nombre que ya entiende se queda igual;
        tres números de 0 a 255 se pasan a la escala de 0 a 1.
        """
        if isinstance(valor, str):
            from .diccionario.tortuga import nombre_color

            return nombre_color(valor) or valor.strip()
        if (
            isinstance(valor, (tuple, list))
            and len(valor) == 3
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in valor)
        ):
            if any(c > 1 for c in valor):
                return tuple(round(max(0.0, min(1.0, c / 255)), 4) for c in valor)
            return tuple(valor)
        return valor

    # ------------------------------------------------------------------
    # Programas
    # ------------------------------------------------------------------
    def ejecutar_programa(self, ruta: Any, *argumentos: Any) -> None:
        """«ejecuta juego.es»: pone en marcha otro programa y vuelve cuando acaba.

        Los programas ``.es`` están escritos en español; los ``.py``, en Python.
        Cada uno empieza con sus propias variables.
        """
        import os

        ruta = os.fspath(ruta)
        if not os.path.isfile(ruta):
            raise ErrorEs("No encuentro el programa «%s»." % ruta)
        anteriores = sys.argv
        sys.argv = [ruta] + [str(a) for a in argumentos]
        try:
            if ruta.lower().endswith(".py"):
                import contextlib
                import runpy

                with contextlib.redirect_stdout(_Pantalla(self)):  # type: ignore[type-var]
                    try:
                        runpy.run_path(ruta, run_name="__main__")
                    except SystemExit:
                        pass
                return
            from . import modulos_es
            from .sesion import SesionPython

            with open(ruta, encoding="utf-8-sig") as archivo:
                texto = archivo.read()
            errores: List[str] = []
            sesion = SesionPython(escribir=errores.append, leer=self._leer, salida=self.escribir)
            with modulos_es.programa(ruta):  # lo que use se busca junto a él
                bien = sesion.ejecutar(texto)
            if not bien:
                detalle = " ".join(linea.strip() for linea in errores if linea.strip())
                raise ErrorEs("El programa «%s» se ha parado. %s" % (ruta, detalle))
        finally:
            sys.argv = anteriores

    # ------------------------------------------------------------------
    # El ordenador: buscar, comprimir, descargar, instalar
    # ------------------------------------------------------------------
    def buscar_en_archivo(self, ruta: Any, texto: Any) -> None:
        """«busca hola en notas.txt»: enseña las líneas donde aparece, con su número."""
        import os

        ruta = os.fspath(ruta)
        buscado = self.texto(texto)
        if os.path.isdir(ruta):
            raise ErrorEs("«%s» es una carpeta: dime en qué archivo busco." % ruta)
        with open(ruta, encoding="utf-8", errors="replace") as archivo:
            lineas = archivo.read().splitlines()
        aparece = False
        for numero, linea in enumerate(lineas, 1):
            if buscado.lower() in linea.lower():
                aparece = True
                self.escribir("%d: %s\n" % (numero, linea))
        if not aparece:
            self.escribir("«%s» no aparece en %s.\n" % (buscado, ruta))

    def comprimir(self, origen: Any, destino: Any = None) -> str:
        """«comprime la carpeta fotos»: la guarda entera en un archivo zip."""
        import os
        import shutil
        import zipfile

        origen = os.fspath(origen).rstrip("/\\") or os.fspath(origen)
        if not os.path.exists(origen):
            raise ErrorEs("No encuentro «%s»." % origen)
        if destino is None:
            base = origen if os.path.isdir(origen) else os.path.splitext(origen)[0]
            destino = base + ".zip"
        destino = os.fspath(destino)
        if not destino.lower().endswith(".zip"):
            destino += ".zip"
        if os.path.isdir(origen):
            dentro = os.path.abspath(destino).startswith(os.path.abspath(origen) + os.sep)
            if dentro:
                raise ErrorEs("El archivo comprimido no puede quedar dentro de la carpeta que se comprime.")
            shutil.make_archive(destino[:-4], "zip", os.path.dirname(os.path.abspath(origen)), os.path.basename(origen))
        else:
            with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as comprimido:
                comprimido.write(origen, os.path.basename(origen))
        return destino

    def descomprimir(self, origen: Any, destino: Any = None) -> None:
        """«descomprime fotos.zip»: saca lo que tiene dentro (aquí o en la carpeta que se diga)."""
        import os
        import shutil

        origen = os.fspath(origen)
        if not os.path.isfile(origen):
            raise ErrorEs("No encuentro el archivo «%s»." % origen)
        destino = os.fspath(destino) if destino is not None else "."
        try:
            try:
                shutil.unpack_archive(origen, destino, filter="data")
            except TypeError:  # las versiones antiguas de Python no tienen ese filtro
                shutil.unpack_archive(origen, destino)
        except (shutil.ReadError, ValueError):
            raise ErrorEs("«%s» no es un archivo comprimido que yo sepa abrir." % origen) from None

    def espacio_libre(self) -> str:
        """«cuánto espacio queda»: lo que queda libre en el disco, dicho para leerlo."""
        import shutil

        libre = shutil.disk_usage(".").free
        for unidad, tamano in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("KB", 1024)):
            if libre >= tamano:
                return "%s %s libres" % (self.texto(round(libre / tamano, 1)), unidad)
        return "%d bytes libres" % libre

    def descargar(self, direccion: Any, destino: Any = None) -> str:
        """«descarga https://...»: guarda aquí lo que hay en esa dirección de internet."""
        import os
        import urllib.error
        import urllib.parse
        import urllib.request

        direccion = self.texto(direccion).strip()
        if "://" not in direccion:
            direccion = "https://" + direccion
        if destino is None:
            destino = os.path.basename(urllib.parse.urlparse(direccion).path) or "descarga"
        destino = os.fspath(destino)
        try:
            with urllib.request.urlopen(direccion, timeout=60) as respuesta, open(destino, "wb") as archivo:
                while True:
                    trozo = respuesta.read(65536)
                    if not trozo:
                        break
                    archivo.write(trozo)
        except urllib.error.HTTPError as error:
            raise ErrorEs("No he podido descargar «%s»: esa dirección no existe o no deja entrar (%d)." % (direccion, error.code)) from None
        except (urllib.error.URLError, OSError, ValueError):
            raise ErrorEs("No he podido descargar «%s». Mira que la dirección esté bien y que haya internet." % direccion) from None
        return destino

    def pagina(self, direccion: Any) -> str:
        """«el contenido de la página https://...»: el texto que hay en esa dirección."""
        import urllib.error
        import urllib.request

        direccion = self.texto(direccion).strip()
        if "://" not in direccion:
            direccion = "https://" + direccion
        try:
            with urllib.request.urlopen(direccion, timeout=60) as respuesta:
                return respuesta.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            raise ErrorEs("No he podido leer «%s»: esa dirección no existe o no deja entrar (%d)." % (direccion, error.code)) from None
        except (urllib.error.URLError, OSError, ValueError):
            raise ErrorEs("No he podido leer «%s». Mira que la dirección esté bien y que haya internet." % direccion) from None

    def instalar(self, *nombres: Any) -> None:
        """«instala requests»: añade una librería de Python para poder usarla."""
        import importlib
        import subprocess

        for nombre in nombres:
            nombre = self.texto(nombre).strip()
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\-]*(\[[A-Za-z0-9,._\-]+\])?", nombre):
                raise ErrorEs("«%s» no parece el nombre de una librería." % nombre)
            self.escribir("Instalando %s...\n" % nombre)
            try:
                hecho = subprocess.run(
                    [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--quiet", nombre],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                )
            except OSError:
                raise ErrorEs("No he podido instalar «%s»: este ordenador no me deja instalar librerías." % nombre) from None
            if hecho.returncode != 0:
                salida = hecho.stdout.decode("utf-8", "replace")
                if "No matching distribution" in salida or "Could not find a version" in salida:
                    raise ErrorEs("No he podido instalar «%s»: no encuentro ninguna librería con ese nombre (o no hay internet)." % nombre)
                if "No module named pip" in salida:
                    raise ErrorEs("No he podido instalar «%s»: a este Python le falta el instalador de librerías." % nombre)
                raise ErrorEs("No he podido instalar «%s». Mira que el nombre esté bien y que haya internet." % nombre)
            importlib.invalidate_caches()
            self.escribir("Instalada: %s. Ya puedes usarla con «importa %s».\n" % (nombre, nombre.split("[")[0]))

    def borrar_carpeta_entera(self, ruta: Any) -> None:
        """«borra la carpeta fotos con todo lo que tiene»."""
        import os
        import shutil

        ruta = os.fspath(ruta)
        if not os.path.isdir(ruta):
            raise ErrorEs("No encuentro la carpeta «%s»." % ruta)
        if os.path.abspath(ruta) in (os.path.abspath(os.sep), os.path.abspath(os.path.expanduser("~"))):
            raise ErrorEs("Esa carpeta no la borro: es donde está todo lo tuyo.")
        shutil.rmtree(ruta)

    def tortuga_relleno(self, tortuga: Any, color: Any = None) -> Any:
        """Para ``with``: lo que se dibuja dentro sale relleno (del color que se diga)."""
        import contextlib

        @contextlib.contextmanager
        def relleno() -> Any:
            if color is not None:
                tortuga.fillcolor(self.tortuga_color(color))
            tortuga.begin_fill()
            try:
                yield
            finally:
                tortuga.end_fill()

        return relleno()


def crear_espacio(
    salida: Optional[Callable[[str], Any]] = None,
    leer: Optional[Callable[[str], str]] = None,
) -> Dict[str, Any]:
    """Espacio de variables nuevo para ejecutar código traducido."""
    ayudas = Ayudas(salida, leer)
    return {
        "__name__": "__main__",
        "__builtins__": builtins,
        "_es": ayudas,
        "print": ayudas.imprimir,
        "input": ayudas.pedir_texto,
    }
