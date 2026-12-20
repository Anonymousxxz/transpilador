# Adivina el número: un juego escrito en español telegráfico.
# Para jugar: «ejecuta adivina.es» dentro del transpilador.

secreto vale un número al azar entre 1 y 10
veces vale 0
muestra He pensado un número del 1 al 10. ¿Cuál es?
repite siempre:
    pide un número y guárdalo en intento
    suma 1 a veces
    si intento igual a secreto:
        muestra ¡Acertaste en veces intentos!
        rompe el bucle
    si intento menor que secreto:
        muestra Más alto.
    si no:
        muestra Más bajo.
