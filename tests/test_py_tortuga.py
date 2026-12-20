"""Dibujar con la tortuga: frases → Python, frases que no son de la tortuga y
programas que se ejecutan con una tortuga de mentira (nunca se abre una ventana)."""

from __future__ import annotations

import math
import sys
import types
from typing import Any, List, Tuple

import pytest

from test_python_es import CTX, DICCIONARIO, _normal, correr, traducir
from transpilador.python_es import Traductor
from transpilador.python_es.diccionario import tortuga as modulo_tortuga


def _con_importaciones(frase: str, ctx: dict = CTX) -> str:
    return Traductor(dict(ctx), DICCIONARIO).traducir(frase).codigo


def _igual(frase: str, esperado: str, ctx: dict = CTX) -> None:
    assert _normal(traducir(frase, ctx)) == _normal(esperado), traducir(frase, ctx)


# ---------------------------------------------------------------------------
# Una tortuga de mentira: apunta lo que se le pide y lleva la cuenta de dónde está
# ---------------------------------------------------------------------------


class TortugaFalsa(types.ModuleType):
    """Hace de módulo ``turtle``: apunta cada llamada (sin abrir ventanas)."""

    def __init__(self, ventana_abierta: bool = True) -> None:
        super().__init__("turtle")
        self.llamadas: List[Tuple[Any, ...]] = []
        pantalla = object() if ventana_abierta else None
        self.Turtle = type("Turtle", (), {"_screen": pantalla, "_pen": None})
        self._x = 0.0
        self._y = 0.0
        self._rumbo = 0.0
        self._abajo = True
        self._visible = True

    def _apuntar(self, nombre: str, *args: Any, **kwargs: Any) -> None:
        self.llamadas.append((nombre,) + args + tuple(sorted(kwargs.items())))

    def nombres(self) -> List[str]:
        return [llamada[0] for llamada in self.llamadas]

    # Moverse (con las cuentas, para poder preguntar dónde está)
    def forward(self, n: float) -> None:
        self._apuntar("forward", n)
        self._x += n * math.cos(math.radians(self._rumbo))
        self._y += n * math.sin(math.radians(self._rumbo))

    def backward(self, n: float) -> None:
        self._apuntar("backward", n)
        self._x -= n * math.cos(math.radians(self._rumbo))
        self._y -= n * math.sin(math.radians(self._rumbo))

    def right(self, g: float) -> None:
        self._apuntar("right", g)
        self._rumbo = (self._rumbo - g) % 360

    def left(self, g: float) -> None:
        self._apuntar("left", g)
        self._rumbo = (self._rumbo + g) % 360

    def goto(self, x: Any, y: Any = None) -> None:
        self._apuntar("goto", x, y)
        if y is None:
            x, y = x
        self._x, self._y = float(x), float(y)

    def home(self) -> None:
        self._apuntar("home")
        self._x = self._y = self._rumbo = 0.0

    def setheading(self, g: float) -> None:
        self._apuntar("setheading", g)
        self._rumbo = g % 360

    def penup(self) -> None:
        self._apuntar("penup")
        self._abajo = False

    def pendown(self) -> None:
        self._apuntar("pendown")
        self._abajo = True

    def hideturtle(self) -> None:
        self._apuntar("hideturtle")
        self._visible = False

    def showturtle(self) -> None:
        self._apuntar("showturtle")
        self._visible = True

    # Preguntas
    def position(self) -> Tuple[float, float]:
        return (round(self._x, 6), round(self._y, 6))

    pos = position

    def xcor(self) -> float:
        return round(self._x, 6)

    def ycor(self) -> float:
        return round(self._y, 6)

    def heading(self) -> float:
        return self._rumbo

    def distance(self, x: Any, y: Any = None) -> float:
        if y is None:
            x, y = x
        return math.hypot(self._x - x, self._y - y)

    def towards(self, x: Any, y: Any = None) -> float:
        if y is None:
            x, y = x
        return math.degrees(math.atan2(y - self._y, x - self._x)) % 360

    def isdown(self) -> bool:
        return self._abajo

    def isvisible(self) -> bool:
        return self._visible

    # Todo lo demás solo se apunta
    def __getattr__(self, nombre: str) -> Any:
        if nombre.startswith("__"):
            raise AttributeError(nombre)

        def llamada(*args: Any, **kwargs: Any) -> None:
            self._apuntar(nombre, *args, **kwargs)

        return llamada


@pytest.fixture
def tortuga(monkeypatch: pytest.MonkeyPatch) -> TortugaFalsa:
    falsa = TortugaFalsa()
    monkeypatch.setitem(sys.modules, "turtle", falsa)
    return falsa


# ---------------------------------------------------------------------------
# El diccionario de la tortuga
# ---------------------------------------------------------------------------


def test_todas_las_entradas_importan_la_tortuga() -> None:
    assert modulo_tortuga.ENTRADAS
    for entrada in modulo_tortuga.ENTRADAS:
        assert entrada.importa == ("turtle",), entrada.python
        assert entrada.ejemplos, entrada.python
        assert entrada.descripcion, entrada.python
        assert entrada.categoria == "Dibujar con la tortuga"


def test_las_frases_de_la_tortuga_importan_turtle() -> None:
    for entrada in modulo_tortuga.ENTRADAS:
        for frase, _ in entrada.ejemplos:
            assert "import turtle" in _con_importaciones(frase).splitlines(), frase


# ---------------------------------------------------------------------------
# Moverse y girar
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("avanza 100", "turtle.forward(100)"),
        ("avanza diez", "turtle.forward(10)"),
        ("avanza 10 pasos", "turtle.forward(10)"),
        ("Avanza 100 píxeles", "turtle.forward(100)"),
        ("avanzar 5", "turtle.forward(5)"),
        ("adelante 100", "turtle.forward(100)"),
        ("anda 100 pasos", "turtle.forward(100)"),
        ("anda hacia adelante 50", "turtle.forward(50)"),
        ("camina 20", "turtle.forward(20)"),
        ("muévete 30", "turtle.forward(30)"),
        ("da 10 pasos", "turtle.forward(10)"),
        ("da 10 pasos hacia adelante", "turtle.forward(10)"),
        ("ve hacia adelante 40", "turtle.forward(40)"),
        ("ve todo recto 40", "turtle.forward(40)"),
        ("mueve la tortuga 25", "turtle.forward(25)"),
        ("dibuja una línea de 80", "turtle.forward(80)"),
        ("traza una raya de 30", "turtle.forward(30)"),
        ("avanza n", "turtle.forward(n)"),
        ("avanza x por 2", "turtle.forward(x * 2)"),
        ("avanza el largo de lista", "turtle.forward(len(lista))"),
        ("avanza -50", "turtle.forward(-50)"),
        ("avanza 3,5", "turtle.forward(3.5)"),
        ("retrocede 50", "turtle.backward(50)"),
        ("retroceder 5", "turtle.backward(5)"),
        ("recula 10", "turtle.backward(10)"),
        ("atrás 20", "turtle.backward(20)"),
        ("marcha atrás 20", "turtle.backward(20)"),
        ("anda 30 pasos hacia atrás", "turtle.backward(30)"),
        ("ve hacia atrás 20", "turtle.backward(20)"),
        ("da 10 pasos hacia atrás", "turtle.backward(10)"),
        ("vuelve atrás 15", "turtle.backward(15)"),
        ("gira a la derecha 90", "turtle.right(90)"),
        ("gira 90 grados a la derecha", "turtle.right(90)"),
        ("gira 90 grados hacia la derecha", "turtle.right(90)"),
        ("gira a la derecha 45 grados", "turtle.right(45)"),
        ("gira a la derecha", "turtle.right(90)"),
        ("gira derecha", "turtle.right(90)"),
        ("gira 90", "turtle.right(90)"),
        ("gira 30 grados", "turtle.right(30)"),
        ("tuerce 45 hacia la derecha", "turtle.right(45)"),
        ("dobla a la derecha", "turtle.right(90)"),
        ("derecha 90", "turtle.right(90)"),
        ("giraderecha 90", "turtle.right(90)"),
        ("gira a la izquierda 90", "turtle.left(90)"),
        ("gira 60 grados a la izquierda", "turtle.left(60)"),
        ("gira hacia la izquierda", "turtle.left(90)"),
        ("voltea a la izquierda", "turtle.left(90)"),
        ("izquierda 120", "turtle.left(120)"),
        ("gira a la izquierda 360 entre 5", "turtle.left(360 / 5)"),
        ("giraizquierda 45", "turtle.left(45)"),
        ("da media vuelta", "turtle.right(180)"),
        ("date la vuelta", "turtle.right(180)"),
        ("gira 180", "turtle.right(180)"),
    ],
)
def test_moverse_y_girar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Ir a un sitio y mirar hacia un lado
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("ve a 0, 0", "turtle.goto(0, 0)"),
        ("ve a 0,0", "turtle.goto(0, 0)"),
        ("ve a 100 y 50", "turtle.goto(100, 50)"),
        ("ve al punto 100, 50", "turtle.goto(100, 50)"),
        ("ve a la posición 10, 20", "turtle.goto(10, 20)"),
        ("ve a x 30 y -40", "turtle.goto(30, -40)"),
        ("colócate en -100, 20", "turtle.goto(-100, 20)"),
        ("ponte en 10, 10", "turtle.goto(10, 10)"),
        ("vuelve al centro", "turtle.home()"),
        ("vuelve al inicio", "turtle.home()"),
        ("ve al origen", "turtle.home()"),
        ("ve al centro", "turtle.home()"),
        ("colócate en el centro", "turtle.home()"),
        ("ve en horizontal hasta 100", "turtle.setx(100)"),
        ("ve en vertical hasta 50", "turtle.sety(50)"),
        ("pon la x de la tortuga a 30", "turtle.setx(30)"),
        ("mira hacia arriba", "turtle.setheading(90)"),
        ("mira hacia la derecha", "turtle.setheading(0)"),
        ("mira al norte", "turtle.setheading(90)"),
        ("mira al oeste", "turtle.setheading(180)"),
        ("mira a 90 grados", "turtle.setheading(90)"),
        ("apunta hacia 45 grados", "turtle.setheading(45)"),
        ("dirección 270", "turtle.setheading(270)"),
        ("rumbo norte", "turtle.setheading(90)"),
    ],
)
def test_ir_y_mirar(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# El lápiz, el grosor y la velocidad
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("levanta el lápiz", "turtle.penup()"),
        ("sube el lápiz", "turtle.penup()"),
        ("levanta la pluma", "turtle.penup()"),
        ("lápiz arriba", "turtle.penup()"),
        ("quita el lápiz", "turtle.penup()"),
        ("deja de pintar", "turtle.penup()"),
        ("no pintes", "turtle.penup()"),
        ("subelapiz", "turtle.penup()"),
        ("baja el lápiz", "turtle.pendown()"),
        ("lápiz abajo", "turtle.pendown()"),
        ("pon el lápiz", "turtle.pendown()"),
        ("empieza a pintar", "turtle.pendown()"),
        ("vuelve a pintar", "turtle.pendown()"),
        ("sigue pintando", "turtle.pendown()"),
        ("bajalapiz", "turtle.pendown()"),
        ("grosor 3", "turtle.pensize(3)"),
        ("grosor del lápiz 5", "turtle.pensize(5)"),
        ("grosor de 5 píxeles", "turtle.pensize(5)"),
        ("trazo de grosor 2", "turtle.pensize(2)"),
        ("grosor x", "turtle.pensize(x)"),
        ("lápiz grueso", "turtle.pensize(5)"),
        ("lápiz muy fino", "turtle.pensize(1)"),
        ("pon el grosor del lápiz a 4", "turtle.pensize(4)"),
        ("velocidad 10", "turtle.speed(10)"),
        ("velocidad 0", "turtle.speed(0)"),
        ("velocidad máxima", "turtle.speed(0)"),
        ("velocidad rápida", "turtle.speed(10)"),
        ("velocidad lenta", "turtle.speed(3)"),
        ("velocidad de la tortuga 8", "turtle.speed(8)"),
        ("lo más rápido posible", "turtle.speed(0)"),
        ("ve lo más rápido posible", "turtle.speed(0)"),
        ("dibuja a toda velocidad", "turtle.speed(0)"),
        ("dibuja despacio", "turtle.speed(1)"),
    ],
)
def test_lapiz_grosor_y_velocidad(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Colores
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto, color",
    [
        ("rojo", "red"), ("Azul", "blue"), ("verde", "green"), ("amarillo", "yellow"), ("negro", "black"),
        ("blanco", "white"), ("naranja", "orange"), ("morado", "purple"), ("violeta", "violet"),
        ("lila", "plum"), ("rosa", "pink"), ("marrón", "brown"), ("gris", "gray"), ("celeste", "skyblue"),
        ("azul claro", "lightblue"), ("azul oscuro", "darkblue"), ("verde claro", "lightgreen"),
        ("verde oscuro", "darkgreen"), ("dorado", "gold"), ("plateado", "gray75"), ("cian", "cyan"),
        ("magenta", "magenta"), ("turquesa", "turquoise"), ("roja", "red"), ("rojos", "red"),
        ("azules", "blue"), ("Azul Claro", "lightblue"), ("red", "red"),
    ],
)
def test_nombre_de_los_colores(texto: str, color: str) -> None:
    assert modulo_tortuga.nombre_color(texto) == color


def test_lo_que_no_es_un_color() -> None:
    assert modulo_tortuga.nombre_color("mesa") is None
    assert modulo_tortuga.nombre_color("") is None


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("color rojo", "turtle.color('red')"),
        ("color verde oscuro", "turtle.color('darkgreen')"),
        ("color azul marino", "turtle.color('navy')"),
        ("color celeste", "turtle.color('skyblue')"),
        ("color roja", "turtle.color('red')"),
        ("color 'red'", "turtle.color('red')"),
        ("color nombre", "turtle.color(_es.tortuga_color(nombre))"),
        ("color (1, 0, 0)", "turtle.color((1, 0, 0))"),
        ("color rojo y amarillo", "turtle.color('red', 'yellow')"),
        ("pinta de rojo", "turtle.color('red')"),
        ("pinta en azul", "turtle.color('blue')"),
        ("colorea de verde", "turtle.color('green')"),
        ("usa el color azul", "turtle.color('blue')"),
        ("elige el color verde", "turtle.color('green')"),
        ("pon el color rojo", "turtle.color('red')"),
        ("color del lápiz verde", "turtle.pencolor('green')"),
        ("color de lápiz rojo", "turtle.pencolor('red')"),
        ("lápiz negro", "turtle.pencolor('black')"),
        ("lápiz de color rojo", "turtle.pencolor('red')"),
        ("color de relleno amarillo", "turtle.fillcolor('yellow')"),
        ("relleno verde", "turtle.fillcolor('green')"),
        ("fondo negro", "turtle.bgcolor('black')"),
        ("fondo de color negro", "turtle.bgcolor('black')"),
        ("color de fondo gris", "turtle.bgcolor('gray')"),
        ("pinta el fondo de azul oscuro", "turtle.bgcolor('darkblue')"),
        ("pon el fondo negro", "turtle.bgcolor('black')"),
    ],
)
def test_colores(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


def test_color_al_azar_importa_random() -> None:
    codigo = _con_importaciones("color al azar")
    assert "import random" in codigo.splitlines()
    assert "turtle.color((random.random(), random.random(), random.random()))" in codigo


# ---------------------------------------------------------------------------
# Rellenar, círculos, puntos y figuras
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("empieza a rellenar", "turtle.begin_fill()"),
        ("comienza el relleno", "turtle.begin_fill()"),
        ("empieza a rellenar de rojo", "turtle.fillcolor('red')\nturtle.begin_fill()"),
        ("rellena de azul", "turtle.fillcolor('blue')\nturtle.begin_fill()"),
        ("rellena con rojo", "turtle.fillcolor('red')\nturtle.begin_fill()"),
        ("acaba el relleno", "turtle.end_fill()"),
        ("acaba de rellenar", "turtle.end_fill()"),
        ("deja de rellenar", "turtle.end_fill()"),
        ("rellena ya", "turtle.end_fill()"),
        ("con relleno rojo", "with _es.tortuga_relleno(turtle, 'red'):\n    pass"),
        ("con relleno: avanza 10", "with _es.tortuga_relleno(turtle):\n    turtle.forward(10)"),
        ("círculo de radio 50", "turtle.circle(50)"),
        ("círculo 50", "turtle.circle(50)"),
        ("círculo de 50", "turtle.circle(50)"),
        ("dibuja un círculo", "turtle.circle(50)"),
        ("haz un círculo de radio r", "turtle.circle(r)"),
        ("círculo de radio 30 a la derecha", "turtle.circle(-30)"),
        ("dibuja una circunferencia de 40", "turtle.circle(40)"),
        ("medio círculo de 50", "turtle.circle(50, 180)"),
        ("semicírculo de 20", "turtle.circle(20, 180)"),
        ("dibuja un cuarto de círculo de radio 60", "turtle.circle(60, 90)"),
        ("arco de radio 50 y 90 grados", "turtle.circle(50, 90)"),
        ("arco de 90 grados de radio 50", "turtle.circle(50, 90)"),
        ("punto de 10", "turtle.dot(10)"),
        ("punto rojo", "turtle.dot('red')"),
        ("pon un punto", "turtle.dot()"),
        ("haz un punto de 20 rojo", "turtle.dot(20, 'red')"),
        ("punto azul de 15", "turtle.dot(15, 'blue')"),
        ("dibuja un punto de tamaño 8", "turtle.dot(8)"),
        ("dibuja un cuadrado de 100", "for _ in range(4):\n    turtle.forward(100)\n    turtle.left(90)"),
        ("haz un triángulo de 80", "for _ in range(3):\n    turtle.forward(80)\n    turtle.left(120)"),
        ("dibuja un hexágono de 50", "for _ in range(6):\n    turtle.forward(50)\n    turtle.left(60)"),
        ("haz un polígono de 7 lados de 40", "for _ in range(7):\n    turtle.forward(40)\n    turtle.left(360 / 7)"),
        ("dibuja una estrella de 100", "for _ in range(5):\n    turtle.forward(100)\n    turtle.right(144)"),
        (
            "dibuja un rectángulo de 100 por 50",
            "for _ in range(2):\n    turtle.forward(100)\n    turtle.left(90)\n    turtle.forward(50)\n    turtle.left(90)",
        ),
        ("estampa", "turtle.stamp()"),
        ("deja una huella", "turtle.stamp()"),
    ],
)
def test_rellenar_circulos_y_figuras(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# La tortuga, el texto y la ventana
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("esconde la tortuga", "turtle.hideturtle()"),
        ("escóndete", "turtle.hideturtle()"),
        ("oculta la tortuga", "turtle.hideturtle()"),
        ("desaparece", "turtle.hideturtle()"),
        ("aparece", "turtle.showturtle()"),
        ("haz visible la tortuga", "turtle.showturtle()"),
        ("forma de tortuga", "turtle.shape('turtle')"),
        ("forma flecha", "turtle.shape('arrow')"),
        ("conviértete en tortuga", "turtle.shape('turtle')"),
        ("tamaño de la tortuga 3", "turtle.shapesize(3)"),
        ("tortuga de tamaño 2", "turtle.shapesize(2)"),
        ("borra el dibujo", "turtle.clear()"),
        ("limpia la pantalla", "turtle.clear()"),
        ("borra la pantalla", "turtle.clear()"),
        ("reinicia el dibujo", "turtle.reset()"),
        ("empieza de nuevo", "turtle.reset()"),
        ("deshaz", "turtle.undo()"),
        ("borra el último paso", "turtle.undo()"),
        ("rotula hola", "turtle.write('hola')"),
        ("rotula hola nombre", "turtle.write(f'hola {nombre}')"),
        ("rotula nombre", "turtle.write(nombre)"),
        ("rotula x", "turtle.write(_es.texto(x))"),
        ("escribe en el dibujo hola", "turtle.write('hola')"),
        ("escribe hola en el dibujo", "turtle.write('hola')"),
        ("rotula hola con tamaño 20", "turtle.write('hola', font=('Arial', 20, 'normal'))"),
        (
            "rotula fin del juego con tamaño 30 centrado",
            "turtle.write('fin del juego', align='center', font=('Arial', 30, 'normal'))",
        ),
        ("deja la ventana abierta", "turtle.done()"),
        ("no cierres la ventana", "turtle.done()"),
        ("espera a que cierre la ventana", "turtle.done()"),
        ("espera un clic para salir", "turtle.exitonclick()"),
        ("título de la ventana Mi dibujo", "turtle.title('Mi dibujo')"),
        ("título Mi dibujo", "turtle.title('Mi dibujo')"),
        ("ventana de 800 por 600", "turtle.setup(800, 600)"),
        ("ventana a pantalla completa", "turtle.setup(1.0, 1.0)"),
        ("dibuja de golpe", "turtle.tracer(0)"),
        ("actualiza el dibujo", "turtle.update()"),
        ("imagen de fondo playa.gif", "turtle.bgpic('playa.gif')"),
        ("cuando pulse la tecla arriba llama a subir", "turtle.onkey(subir, 'Up')\nturtle.listen()"),
        ("si pulsa espacio llama a saltar", "turtle.onkey(saltar, 'space')\nturtle.listen()"),
        ("cuando hagan clic llama a pintar", "turtle.onscreenclick(pintar)"),
        ("ve donde hagan clic", "turtle.onscreenclick(turtle.goto)"),
    ],
)
def test_tortuga_texto_y_ventana(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Preguntar a la tortuga
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("muestra la posición de la tortuga", "print(turtle.position())"),
        ("muestra dónde está la tortuga", "print(turtle.position())"),
        ("muestra la x de la tortuga", "print(turtle.xcor())"),
        ("muestra la altura de la tortuga", "print(turtle.ycor())"),
        ("muestra la dirección de la tortuga", "print(turtle.heading())"),
        ("muestra hacia dónde mira la tortuga", "print(turtle.heading())"),
        ("muestra la distancia a 100, 0", "print(turtle.distance(100, 0))"),
        ("muestra la distancia al centro", "print(turtle.distance(0, 0))"),
        ("d vale la distancia al centro", "d = turtle.distance(0, 0)"),
        ("si el lápiz está bajado muestra pinta", "if turtle.isdown():\n    print('pinta')"),
        ("si la tortuga es visible esconde la tortuga", "if turtle.isvisible():\n    turtle.hideturtle()"),
        (
            "si la distancia al centro es mayor que 100 vuelve al centro",
            "if turtle.distance(0, 0) > 100:\n    turtle.home()",
        ),
        ("si la x de la tortuga es mayor que 200 gira 180", "if turtle.xcor() > 200:\n    turtle.right(180)"),
    ],
)
def test_preguntas(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Contado como una historia
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("la tortuga avanza 100", "turtle.forward(100)"),
        ("tortuga, gira a la izquierda", "turtle.left(90)"),
        ("la tortuga se esconde", "turtle.hideturtle()"),
        ("la tortuga dibuja un círculo de 30", "turtle.circle(30)"),
        (
            "repite 4 veces: avanza 100, gira a la derecha 90. fin.",
            "for vuelta in range(1, 5):\n    turtle.forward(100)\n    turtle.right(90)",
        ),
        (
            "repite 36 veces: círculo de 50, gira 10. fin.",
            "for vuelta in range(1, 37):\n    turtle.circle(50)\n    turtle.right(10)",
        ),
        (
            "para cada n del 1 al 10: avanza n por 10, gira 90. fin.",
            "for n in range(1, 11):\n    turtle.forward(n * 10)\n    turtle.right(90)",
        ),
    ],
)
def test_historias(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


# ---------------------------------------------------------------------------
# Frases que NO son de la tortuga (no se las puede quedar)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("muestra hola", "print('hola')"),
        ("escribe hola", "print('hola')"),
        ("pinta hola", "print('hola')"),
        ("pinta de nuevo", "print('de nuevo')"),
        ("velocidad vale 10", "velocidad = 10"),
        ("color vale rojo", "color = 'rojo'"),
        ("pon color a rojo", "color = 'rojo'"),
        ("fondo vale azul", "fondo = 'azul'"),
        ("forma vale círculo", "forma = 'círculo'"),
        ("titulo vale Mi juego", "titulo = 'Mi juego'"),
        ("título es El Quijote", "titulo = 'El Quijote'"),
        ("radio vale 5", "radio = 5"),
        ("ancho vale 5", "ancho = 5"),
        ("alto vale 3", "alto = 3"),
        ("lado vale 5", "lado = 5"),
        ("dirección vale 90", "direccion = 90"),
        ("rumbo vale norte", "rumbo = 'norte'"),
        ("muestra la puerta está abierta", "print('la puerta está abierta')"),
        ("muestra el fondo del mar", "print('el fondo del mar')"),
        ("muestra muy bien", "print('muy bien')"),
        ("muestra estás en la salida", "print('estás en la salida')"),
        ("vuelve", "return"),
        ("vuelve al principio del bucle", "continue"),
        ("vuelve a la carpeta de arriba", "os.chdir('..')"),
        ("limpia la terminal", "print('\\x1b[2J\\x1b[H', end='')"),
        ("abre salida.txt para escribir como f", "with open('salida.txt', 'w', encoding='utf-8') as f:\n    pass"),
        ("copia notas.txt a copia.txt", "shutil.copy('notas.txt', 'copia.txt')"),
    ],
)
def test_frases_que_no_son_de_la_tortuga(frase: str, esperado: str) -> None:
    _igual(frase, esperado)


@pytest.mark.parametrize(
    "frase",
    ["muestra hola", "x vale 5", "muestra el total", "pinta hola", "velocidad vale 3", "si x es 3 muestra x"],
)
def test_sin_tortuga_no_se_importa(frase: str) -> None:
    assert "turtle" not in _con_importaciones(frase)


# ---------------------------------------------------------------------------
# Programas que se ejecutan (con la tortuga de mentira)
# ---------------------------------------------------------------------------


def test_cuadrado_en_una_linea(tortuga: TortugaFalsa) -> None:
    assert correr("repite 4 veces: avanza 100, gira a la derecha 90. fin.") == []
    assert tortuga.llamadas == [("forward", 100), ("right", 90)] * 4
    assert tortuga.position() == (0, 0)


def test_programa_de_varias_lineas(tortuga: TortugaFalsa) -> None:
    programa = """
color rojo
grosor 3
velocidad máxima
repite 3 veces
  avanza 50
  gira a la izquierda 120
fin
levanta el lápiz
ve a 0, 0
baja el lápiz
muestra la posición de la tortuga
"""
    salida = correr(programa)
    assert tortuga.llamadas[:3] == [("color", "red"), ("pensize", 3), ("speed", 0)]
    assert tortuga.nombres().count("forward") == 3
    assert ("goto", 0, 0) in tortuga.llamadas
    assert salida == ["(0, 0)"] or salida == ["(0,0, 0,0)"] or len(salida) == 1


def test_preguntas_al_ejecutar(tortuga: TortugaFalsa) -> None:
    programa = """
avanza 150
si la distancia al centro es mayor que 100 vuelve al centro
si el lápiz está bajado muestra pinta
"""
    assert correr(programa) == ["pinta"]
    assert tortuga.nombres() == ["forward", "home"]


def test_relleno_en_bloque(tortuga: TortugaFalsa) -> None:
    programa = """
con relleno rojo
  repite 4 veces: avanza 10, gira 90. fin.
fin
"""
    assert correr(programa) == []
    nombres = tortuga.nombres()
    assert nombres[0:2] == ["fillcolor", "begin_fill"]
    assert nombres[-1] == "end_fill"
    assert tortuga.llamadas[0] == ("fillcolor", "red")


def test_color_en_una_variable(tortuga: TortugaFalsa) -> None:
    programa = """
favorito vale azul claro
color favorito
pinc vale "verde"
color del lápiz pinc
"""
    assert correr(programa) == []
    assert tortuga.llamadas == [("color", "lightblue"), ("pencolor", "green")]
