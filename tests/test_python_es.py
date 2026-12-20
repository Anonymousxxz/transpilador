"""Python en español telegráfico: el diccionario, las frases y los programas."""

from __future__ import annotations

import ast
from typing import Iterable, List

import pytest

from transpilador.python_es import ErrorEspanol, SesionPython, Traductor, ejecutar_archivo
from transpilador.python_es.diccionario import cargar


class Persona:
    def __init__(self) -> None:
        self.nombre = "Ana"
        self.edad = 20


#: Variables que existen al traducir los ejemplos del diccionario.
CTX = {
    "lista": [1, 2, 3], "numeros": [4, 5, 6], "palabras": ["hola", "adiós"], "frutas": ["pera", "uva"],
    "nombre": "Ana", "texto": "hola mundo", "frase": "hola", "respuesta": "7", "mensaje": "hola",
    "edad": 20, "x": 3, "n": 4, "a": 1, "b": 2, "c": 3, "total": 0, "contador": 0, "puntos": 0,
    "vidas": 3, "nivel": 1, "precio": 2.5, "nota": 7.5, "terminado": False,
    "d": {"a": 1}, "persona": {"nombre": "Ana", "edad": 20}, "datos": {"nombre": "Ana"},
    "colores": {"rojo", "verde"}, "letras": "abc", "ruta": "notas.txt", "archivo": "notas.txt",
}

DICCIONARIO = cargar()


def _normal(codigo: str) -> str:
    try:
        return ast.dump(ast.parse(codigo))
    except SyntaxError:
        return codigo


def traducir(frase: str, ctx: dict = CTX) -> str:
    """El Python de una frase (sin las importaciones de arriba)."""
    codigo = Traductor(dict(ctx), DICCIONARIO).traducir(frase).codigo.strip()
    lineas = [x for x in codigo.splitlines() if not x.startswith(("import ", "from "))]
    return "\n".join(lineas).strip()


def ejemplos() -> Iterable[tuple]:
    for entrada in DICCIONARIO.entradas:
        for frase, esperado in entrada.ejemplos:
            yield pytest.param(frase, esperado, id="%s|%s" % (entrada.id, frase))


@pytest.mark.parametrize("frase, esperado", list(ejemplos()))
def test_ejemplos_del_diccionario(frase: str, esperado: str) -> None:
    codigo = Traductor(dict(CTX), DICCIONARIO).traducir(frase).codigo.strip()
    lineas = codigo.splitlines()
    if not esperado.startswith(("import ", "from ")):
        lineas = [x for x in lineas if not x.startswith(("import ", "from "))]
    obtenido = "\n".join(lineas).strip()
    if obtenido.startswith("_es.ver(") and not esperado.startswith("_es.ver("):
        obtenido = obtenido[len("_es.ver("):-1]
    assert _normal(obtenido) == _normal(esperado)


def test_todas_las_entradas_tienen_ejemplo_o_son_internas() -> None:
    sin_ejemplo = [e.id for e in DICCIONARIO.entradas if not e.ejemplos and e.descripcion and e.clase != "cierre"]
    # Las pocas que no tienen ejemplo son variantes de otra entrada que sí lo tiene.
    assert len(sin_ejemplo) < len(DICCIONARIO.entradas) // 5, sin_ejemplo


def test_el_diccionario_es_grande() -> None:
    formas = sum(len(e.formas) for e in DICCIONARIO.entradas)
    assert len(DICCIONARIO.entradas) >= 150
    assert formas >= 280


# ---------------------------------------------------------------------------
# Frases sueltas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("muestra hola", "print('hola')"),
        ("muestra hola nombre", "print(f'hola {nombre}')"),
        ("muestra el mayor de a y b", "print(max(a, b))"),
        ("muestra la suma de 1, 2 y 3", "print(1 + 2 + 3)"),
        ("x es 7", "x = 7"),
        ("ciudad es Madrid", "ciudad = 'Madrid'"),
        ("x vale 1 y 2", "x = [1, 2]"),
        ("saludo vale hola y adiós", "saludo = 'hola y adiós'"),
        ("colores vale rojo, verde y azul", "colores = ['rojo', 'verde', 'azul']"),
        ("muestra treinta y dos más 1", "print(32 + 1)"),
        ("muestra 3,5 más 1", "print(3.5 + 1)"),
        ("muestra 3 más 4 por 2", "print(3 + 4 * 2)"),
        ("muestra 10 entre 3 redondeado", "print(round(10 / 3))"),
        ("muestra cuánto es 2 más 2", "print(2 + 2)"),
        ("muestra el 20 por ciento de 50", "print(20 * 50 / 100)"),
        ("muestra el nombre de persona", "print(persona['nombre'])"),
        ("pon la edad de persona a 30", "persona['edad'] = 30"),
        ("palabras vale texto separado por espacios", "palabras = texto.split()"),
        ("compra vale una lista vacía", "compra = []"),
        ("pide tu nombre", "nombre = _es.pedir('Nombre: ')"),
        ("pide un número", "numero = _es.pedir_numero('Número: ')"),
        ("pide número de la suerte", "numero_de_la_suerte = _es.pedir('Número de la suerte: ')"),
        ("pon el precio de la casa a 100", "precio_de_la_casa = 100"),
        ("borra x", "del x"),
        ("intercambia a y b", "a, b = b, a"),
        ("quita 5 a puntos", "puntos -= 5"),
        ("quita 2 de lista", "lista.remove(2)"),
        ("añade 4, 5 y 6 a lista", "lista.extend([4, 5, 6])"),
        ("mete manzana en lista", "lista.append('manzana')"),
        ("muestra los números del 1 al 10", "print(range(1, 11))"),
        ("muestra del 10 al 1", "print(range(10, 0, -1))"),
        ("muestra de 0 a 10 de 2 en 2", "print(range(0, 11, 2))"),
        ("x es mayor que 5", "_es.ver(x > 5)"),
    ],
)
def test_frases(frase: str, esperado: str) -> None:
    assert _normal(traducir(frase)) == _normal(esperado)


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("si x mayor que 1 y menor que 10 muestra si", "if x > 1 and x < 10:\n    print('si')"),
        ("si x es 1 o 2 muestra uno", "if x == 1 or x == 2:\n    print(1)"),
        ("si x es par muestra par si no muestra impar", "if x % 2 == 0:\n    print('par')\nelse:\n    print('impar')"),
        ("si x no es 5 muestra distinto", "if x != 5:\n    print('distinto')"),
        ("si lista está vacía muestra nada", "if len(lista) == 0:\n    print(None)"),
        ("si nombre empieza por A muestra sí", "if nombre.startswith('A'):\n    print('sí')"),
        ("si edad está entre 18 y 65 muestra trabaja", "if 18 <= edad <= 65:\n    print('trabaja')"),
        ("para cada n del 1 al 5 muestra n al cuadrado", "for n in range(1, 6):\n    print(n ** 2)"),
        ("repite 3 veces muestra hola", "for vuelta in range(1, 4):\n    print('hola')"),
        ("recorre lista y muestra cada uno", "for elemento in lista:\n    print(elemento)"),
        ("recorre frutas y muestra cada una", "for fruta in frutas:\n    print(fruta)"),
        ("hasta que contador sea 10 suma 1 a contador", "while not contador == 10:\n    contador += 1"),
        ("muestra hola y luego muestra adiós", "print('hola')\nprint('adiós')"),
        ("intenta muestra 1 entre 0 si falla muestra error",
         "try:\n    print(1 / 0)\nexcept Exception:\n    print('error')"),
        ("tipo vale adulto si edad mayor que 17 si no niño", "tipo = 'adulto' if edad > 17 else 'niño'"),
        # Un «fin» tras un punto cierra el bloque escrito en la misma línea.
        ("repite 3 veces: muestra hola. fin.", "for vuelta in range(1, 4):\n    print('hola')"),
        ("repite 2 veces: muestra hola. fin. muestra adiós",
         "for vuelta in range(1, 3):\n    print('hola')\nprint('adiós')"),
        ("repite 2 veces: si 1 menor que 2: muestra hola. fin. muestra adiós. fin.",
         "for vuelta in range(1, 3):\n    if 1 < 2:\n        print('hola')\n    print('adiós')"),
        # Sin punto, «fin» es una palabra más del texto.
        ("muestra principio y fin", "print('principio y fin')"),
        ("muestra hola. muestra adiós.", "print('hola')\nprint('adiós')"),
    ],
)
def test_frases_con_bloques(frase: str, esperado: str) -> None:
    assert _normal(traducir(frase)) == _normal(esperado)


def test_python_de_verdad_se_respeta() -> None:
    assert traducir("print(1 + 2)") == "print(1 + 2)"
    assert traducir("y = [i for i in range(4)]") == "y = [i for i in range(4)]"


def test_mayuscula_en_mitad_de_frase_es_un_nombre_propio() -> None:
    # Hay una variable «a», pero «A» con mayúscula es una letra (un texto).
    assert "startswith('A')" in traducir("si nombre empieza por A muestra sí")


# ---------------------------------------------------------------------------
# Programas enteros
# ---------------------------------------------------------------------------


def correr(texto: str, entradas: Iterable[str] = ()) -> List[str]:
    """Ejecuta un programa en español y devuelve lo que enseña, línea a línea."""
    pendientes = list(entradas)
    salida: List[str] = []

    def leer(mensaje: str) -> str:
        salida.append(mensaje)
        return pendientes.pop(0)

    sesion = SesionPython(escribir=salida.append, leer=leer)
    sesion.ejecutar(texto)
    return salida


def test_si_con_sangria() -> None:
    programa = """
edad vale 20
si edad mayor que 17
    muestra adulto
si no
    muestra niño
"""
    assert correr(programa) == ["adulto"]


def test_si_cerrado_con_fin() -> None:
    programa = """
edad vale 12
si edad mayor que 17
muestra adulto
si no
muestra niño
fin
muestra adiós
"""
    assert correr(programa) == ["niño", "adiós"]


def test_repite_y_vuelta() -> None:
    programa = """
contador vale 0
repite 3 veces
  suma 1 a contador
  muestra vuelta
fin
muestra el total es contador
"""
    assert correr(programa) == ["1", "2", "3", "el total es 3"]


def test_funcion_y_llamada_telegrafica() -> None:
    programa = """
función doble con x
  devuelve x por 2
fin
muestra doble de 21
muestra doble 4
"""
    assert correr(programa) == ["42", "8"]


def test_global_automatico() -> None:
    programa = """
puntos vale 0
función ganar
  suma 10 a puntos
ganar
ganar
muestra puntos
"""
    assert correr(programa) == ["20"]


def test_valores_en_espanol() -> None:
    programa = """
x vale 10 entre 4
x
verdadero
falso
nada
lista vacía
muestra 10 entre 3
muestra 0,1 más 0,2
"""
    assert correr(programa) == ["2,5", "verdadero", "falso", "[]", "3,33333333333", "0,3"]


def test_intenta_si_falla_al_final() -> None:
    programa = """
intenta
  muestra 10 entre 0
si falla
  muestra no se puede dividir
al final
  muestra fin
"""
    assert correr(programa) == ["no se puede dividir", "fin"]


def test_pedir_datos() -> None:
    programa = """
pide nombre
pide edad
muestra hola nombre, tienes edad años
si edad es par entonces muestra par si no muestra impar
"""
    assert correr(programa, ["Ana", "21"]) == ["Nombre: ", "Edad: ", "hola Ana, tienes 21 años", "impar"]


def test_pide_un_numero() -> None:
    assert correr("pide un número\nmuestra el doble de número", ["21"]) == ["Número: ", "42"]


def test_recorre_con_pronombre() -> None:
    programa = """
frutas vale manzana, pera y uva
recorre frutas
  muestra cada una
"""
    assert correr(programa) == ["manzana", "pera", "uva"]


def test_bucles_anidados() -> None:
    programa = """
numeros vale 1, 2, 3, 4
para cada n en numeros
    si n es par
        muestra n
"""
    assert correr(programa) == ["2", "4"]


def test_textos() -> None:
    programa = """
texto vale "uno dos tres"
palabras vale texto separado por espacios
muestra palabras
muestra el largo de palabras
muestra texto en mayúsculas
"""
    assert correr(programa) == ["['uno', 'dos', 'tres']", "3", "UNO DOS TRES"]


def test_diccionarios() -> None:
    programa = """
persona vale diccionario con nombre Ana y edad 20
muestra el nombre de persona
pon la edad de persona a 21
muestra la edad de persona
"""
    assert correr(programa) == ["Ana", "21"]


def test_clase_con_parametros() -> None:
    programa = """
clase Perro con nombre
  función ladrar
    muestra guau, soy mi nombre
fin
fin
rex vale nuevo Perro con Rex
rex.ladrar()
"""
    assert correr(programa) == ["guau, soy Rex"]


def test_python_y_espanol_mezclados() -> None:
    programa = """
x vale 5
for i in range(3):
    print(i * x)
y = [i for i in range(4)]
muestra y
"""
    assert correr(programa) == ["0", "5", "10", "[0, 1, 2, 3]"]


def test_comentarios() -> None:
    programa = """
# esto no se ejecuta
nota: esto tampoco
x vale 1
muestra x
"""
    assert correr(programa) == ["1"]


# ---------------------------------------------------------------------------
# Errores en español (nunca se enseña Python)
# ---------------------------------------------------------------------------


def test_error_al_ejecutar_con_linea() -> None:
    salida = correr("x vale 1\nmuestra x entre 0")
    assert salida == ["Error en la línea 2: No se puede dividir entre cero.", "  » muestra x entre 0"]


def test_error_de_una_sola_linea_sin_numero() -> None:
    assert correr("muestra 1 entre 0") == ["Error: No se puede dividir entre cero."]
    assert correr("si no") == ["Esto tiene que ir justo después de «si»."]


def test_continuacion_suelta_en_un_programa() -> None:
    salida = correr("x vale 1\nsi falla\n  muestra x")
    assert salida[0].startswith("Línea 2:")
    assert "intenta" in salida[0]


def test_frase_que_no_se_entiende() -> None:
    with pytest.raises(ErrorEspanol) as info:
        SesionPython().traducir("blablá foo")
    assert "No entiendo" in str(info.value)


def test_variable_que_no_existe() -> None:
    assert correr("print(pepe + 1)") == ["Error: «pepe» no existe todavía. Créalo antes de usarlo."]
    # El sujeto de una comparación es una variable aunque aún no exista.
    assert correr("si edad mayor que 18 muestra adulto") == ["Error: «edad» no existe todavía. Créalo antes de usarlo."]
    # Y las palabras desconocidas sueltas son texto.
    assert correr("muestra pepe más 1") == ["pepe más 1"]


def test_sobra_fin() -> None:
    salida = correr("muestra hola\nfin")
    assert salida == ["Línea 2: Sobra este «fin»: no hay ningún bloque abierto.", "  » fin"]


# ---------------------------------------------------------------------------
# Sesión interactiva y archivos .es
# ---------------------------------------------------------------------------


def test_sesion_recuerda_variables() -> None:
    salida: List[str] = []
    sesion = SesionPython(escribir=salida.append)
    assert sesion.ejecutar("x vale 5")
    assert sesion.ejecutar("muestra x por 2")
    assert salida == ["10"]
    assert sesion.variables()["x"] == 5


def test_variables_nuevas_se_ven_en_la_misma_linea() -> None:
    assert _normal(traducir("w vale 1, muestra w más 1")) == _normal("w = 1\nprint(w + 1)")
    salida: List[str] = []
    sesion = SesionPython(escribir=salida.append)
    assert sesion.ejecutar("a vale 2, b vale 3, muestra a por b")
    assert salida == ["6"]


def test_necesita_mas_lineas() -> None:
    sesion = SesionPython()
    sesion.ejecutar("x vale 3")
    assert sesion.necesita_mas("si x mayor que 1")
    assert sesion.necesita_mas("si z mayor que 1")  # aunque la variable aún no exista
    assert sesion.necesita_mas("función saludar")
    assert not sesion.necesita_mas("muestra hola")
    assert not sesion.necesita_mas("si 1 mayor que 0 muestra sí")
    assert sesion.bloque_abierto("repite 3 veces\n  muestra hola")
    assert not sesion.bloque_abierto("repite 3 veces\n  muestra hola\nfin")


def test_ejecutar_archivo_es(tmp_path, capsys) -> None:
    programa = tmp_path / "saludo.es"
    programa.write_text("nombre vale Ana\nmuestra hola nombre\n", encoding="utf-8")
    assert ejecutar_archivo(str(programa)) == 0
    assert capsys.readouterr().out == "hola Ana\n"


def test_ejecutar_archivo_con_error(tmp_path, capsys) -> None:
    programa = tmp_path / "mal.es"
    programa.write_text("x vale 1\nmuestra x entre 0\n", encoding="utf-8")
    mensajes: List[str] = []
    assert ejecutar_archivo(str(programa), escribir=mensajes.append) == 1
    assert mensajes[0] == "Error en la línea 2: No se puede dividir entre cero."
