"""Unidades de medida y cómo se pasa de una a otra («5 millas en kilómetros»).

La tabla está aquí escrita: no se consulta ningún servicio. Cada unidad
dice de qué clase es (longitud, peso...) y cuántas unidades base vale.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ..normalizar import normalizar

__all__ = ["UNIDADES", "NOMBRES", "unidad_de", "convertir", "nombre_de", "ErrorMedida"]


class ErrorMedida(ValueError):
    """Dos unidades que no miden lo mismo, o una que no se conoce."""


#: clave → (clase, cuánto vale en la unidad base, singular, plural, otros nombres)
_TABLA: Tuple[Tuple[str, str, float, str, str, Tuple[str, ...]], ...] = (
    # Longitud (base: el metro)
    ("milimetro", "longitud", 0.001, "milímetro", "milímetros", ("mm",)),
    ("centimetro", "longitud", 0.01, "centímetro", "centímetros", ("cm",)),
    ("decimetro", "longitud", 0.1, "decímetro", "decímetros", ("dm",)),
    ("metro", "longitud", 1.0, "metro", "metros", ("mts",)),
    ("kilometro", "longitud", 1000.0, "kilómetro", "kilómetros", ("km", "kms")),
    ("pulgada", "longitud", 0.0254, "pulgada", "pulgadas", ()),
    ("pie", "longitud", 0.3048, "pie", "pies", ()),
    ("yarda", "longitud", 0.9144, "yarda", "yardas", ()),
    ("milla", "longitud", 1609.344, "milla", "millas", ()),
    ("milla_nautica", "longitud", 1852.0, "milla náutica", "millas náuticas", ("milla marina", "millas marinas")),
    # Peso (base: el gramo)
    ("miligramo", "peso", 0.001, "miligramo", "miligramos", ("mg",)),
    ("gramo", "peso", 1.0, "gramo", "gramos", ("gr", "grs")),
    ("kilogramo", "peso", 1000.0, "kilo", "kilos", ("kilogramo", "kilogramos", "kg", "kgs")),
    ("tonelada", "peso", 1000000.0, "tonelada", "toneladas", ()),
    ("onza", "peso", 28.349523125, "onza", "onzas", ("oz",)),
    ("libra", "peso", 453.59237, "libra", "libras", ("lb", "lbs")),
    # Tiempo (base: el segundo)
    ("milisegundo", "tiempo", 0.001, "milisegundo", "milisegundos", ("ms",)),
    ("segundo", "tiempo", 1.0, "segundo", "segundos", ("seg", "segs")),
    ("minuto", "tiempo", 60.0, "minuto", "minutos", ("min", "mins")),
    ("hora", "tiempo", 3600.0, "hora", "horas", ("hrs",)),
    ("dia", "tiempo", 86400.0, "día", "días", ()),
    ("semana", "tiempo", 604800.0, "semana", "semanas", ()),
    ("ano", "tiempo", 31536000.0, "año", "años", ()),
    # Capacidad (base: el litro)
    ("mililitro", "capacidad", 0.001, "mililitro", "mililitros", ("ml",)),
    ("centilitro", "capacidad", 0.01, "centilitro", "centilitros", ("cl",)),
    ("litro", "capacidad", 1.0, "litro", "litros", ("lts",)),
    ("metro_cubico", "capacidad", 1000.0, "metro cúbico", "metros cúbicos", ()),
    ("galon", "capacidad", 3.785411784, "galón", "galones", ()),
    # Superficie (base: el metro cuadrado)
    ("centimetro_cuadrado", "superficie", 0.0001, "centímetro cuadrado", "centímetros cuadrados", ()),
    ("metro_cuadrado", "superficie", 1.0, "metro cuadrado", "metros cuadrados", ()),
    ("hectarea", "superficie", 10000.0, "hectárea", "hectáreas", ()),
    ("kilometro_cuadrado", "superficie", 1000000.0, "kilómetro cuadrado", "kilómetros cuadrados", ()),
    ("pie_cuadrado", "superficie", 0.09290304, "pie cuadrado", "pies cuadrados", ()),
    ("acre", "superficie", 4046.8564224, "acre", "acres", ()),
    # Velocidad (base: el metro por segundo)
    ("metro_por_segundo", "velocidad", 1.0, "metro por segundo", "metros por segundo", ()),
    ("kilometro_por_hora", "velocidad", 1000.0 / 3600.0, "kilómetro por hora", "kilómetros por hora", ("kmh", "km por hora")),
    ("milla_por_hora", "velocidad", 1609.344 / 3600.0, "milla por hora", "millas por hora", ("mph",)),
    ("nudo", "velocidad", 1852.0 / 3600.0, "nudo", "nudos", ()),
    # Datos (base: el byte; de 1024 en 1024, como los cuenta el ordenador)
    ("bit", "datos", 0.125, "bit", "bits", ()),
    ("byte", "datos", 1.0, "byte", "bytes", ()),
    ("kilobyte", "datos", 1024.0, "kilobyte", "kilobytes", ("kb",)),
    ("megabyte", "datos", 1024.0 ** 2, "megabyte", "megabytes", ("mb", "mega", "megas")),
    ("gigabyte", "datos", 1024.0 ** 3, "gigabyte", "gigabytes", ("gb", "giga", "gigas")),
    ("terabyte", "datos", 1024.0 ** 4, "terabyte", "terabytes", ("tb", "tera", "teras")),
    # Temperatura: no es multiplicar, va con su fórmula (más abajo). «Grados», a secas, son Celsius.
    ("celsius", "temperatura", 1.0, "grado Celsius", "grados Celsius", (
        "celsius", "centigrado", "centigrados", "grado centigrado", "grados centigrados", "grado", "grados",
    )),
    ("fahrenheit", "temperatura", 1.0, "grado Fahrenheit", "grados Fahrenheit", ("fahrenheit", "farenheit", "grados farenheit")),
    ("kelvin", "temperatura", 1.0, "kelvin", "kelvin", ("grado kelvin", "grados kelvin", "kelvins")),
)

#: clave → (clase, factor, singular, plural)
UNIDADES: Dict[str, Tuple[str, float, str, str]] = {}
#: nombre sin tildes («kilometros», «km», «grados celsius») → clave
NOMBRES: Dict[str, str] = {}
for _clave, _clase, _factor, _singular, _plural, _otros in _TABLA:
    UNIDADES[_clave] = (_clase, _factor, _singular, _plural)
    for _nombre in (_singular, _plural) + _otros:
        NOMBRES[normalizar(_nombre)] = _clave


def unidad_de(palabras: str) -> Optional[str]:
    """La clave de la unidad que se dice con esas palabras (o None)."""
    return NOMBRES.get(" ".join(normalizar(palabras).split()))


def nombre_de(clave: str, cantidad: float = 2) -> str:
    """Cómo se dice la unidad: en singular si la cantidad es 1."""
    _, _, singular, plural = UNIDADES[clave]
    return singular if cantidad == 1 else plural


def _a_celsius(valor: float, de: str) -> float:
    if de == "fahrenheit":
        return (valor - 32.0) * 5.0 / 9.0
    if de == "kelvin":
        return valor - 273.15
    return valor


def _desde_celsius(valor: float, a: str) -> float:
    if a == "fahrenheit":
        return valor * 9.0 / 5.0 + 32.0
    if a == "kelvin":
        return valor + 273.15
    return valor


def convertir(valor: float, de: str, a: str) -> float:
    """``valor`` en la unidad ``de``, dicho en la unidad ``a`` (las dos, por su clave).

    :raises ErrorMedida: si no miden lo mismo (kilos y metros).
    """
    clase_de, factor_de = UNIDADES[de][:2]
    clase_a, factor_a = UNIDADES[a][:2]
    if clase_de != clase_a:
        raise ErrorMedida(
            "No se puede pasar de %s a %s: no miden lo mismo." % (nombre_de(de), nombre_de(a))
        )
    if clase_de == "temperatura":
        return _desde_celsius(_a_celsius(valor, de), a)
    return valor * factor_de / factor_a


def todas_las_formas() -> List[str]:
    """Todos los nombres de unidades, los más largos primero (para las formas del diccionario)."""
    return sorted(NOMBRES, key=lambda nombre: (-len(nombre.split()), nombre))
