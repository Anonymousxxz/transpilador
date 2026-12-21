"""Faltas de ortografía: palabras escritas como suenan.

«archibo» suena igual que «archivo», «aser» que «hacer», «ora» que «hora» y
«ai» que «hay»: en español muchas letras suenan igual (la b y la v; la c, la s
y la z; la h, que no suena; la ll y la y...). Para cada palabra que no está en
el diccionario se busca la palabra del diccionario que suena igual; si hay una
sola, se cambia. Si no suena igual a ninguna, se mira si está a una letra de
una sola (una letra de más, de menos o dada la vuelta: «carpta», «muestar»).

No hay ningún modelo detrás: son las reglas de cómo suena el español, escritas
a mano. La frase corregida se prueba con el traductor como cualquier otra, y
solo vale si se entiende entera.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Set

from ..normalizar import normalizar

__all__ = ["clave_fonetica", "corregir"]

#: Abreviaturas de mensaje y palabras cortas que se escriben como suenan.
_CORTAS = {
    "ai": "hay", "ay": "hay", "as": "haz", "q": "que", "k": "que", "ke": "que", "qe": "que", "xq": "porque",
    "pq": "porque", "porq": "porque", "tb": "también", "tmb": "también", "ase": "hace", "aora": "ahora",
    "bale": "vale", "boi": "voy",
}
#: Palabras que no están en las formas del diccionario pero se dicen al pedir cosas («quiero saber…»).
_HABLADAS = (
    "quiero necesito quisiera gustaria puedes podrias sabes saber conocer averiguar enterarme dime decirme digas "
    "hagas pongas ensename ensenarme ver mirar mira echale vistazo tener tengo hay hazme creame ponme dame "
    "busques crees abras borres cierres muestres digame hacerlo ayuda ayudame salir adios gracias"
).split()

def clave_fonetica(palabra: str) -> str:
    """Cómo suena una palabra, escrita siempre igual: ``archibo`` y ``archivo`` dan ``arxibo``."""
    p = normalizar(palabra)
    p = p.replace("ch", "X")                    # la «ch» suena a «ch» (antes de quitar las haches)
    p = p.replace("ll", "y")                    # «yamar» = «llamar»
    p = re.sub(r"qu(?=[ei])", "k", p)           # «que», «quien»
    p = p.replace("qu", "k")
    p = re.sub(r"gu(?=[ei])", "G", p)           # «guerra», «guitarra»: g dura
    p = re.sub(r"g(?=[ei])", "j", p)            # «gente» = «jente»
    p = p.replace("G", "g")
    p = re.sub(r"c(?=[ei])", "s", p)            # «cero» = «sero»
    p = p.replace("z", "s")
    p = p.replace("c", "k")                     # «casa» = «kasa»
    p = p.replace("v", "b").replace("w", "b")   # «vale» = «bale»
    p = p.replace("h", "")                      # la h no suena
    p = re.sub(r"y(?![aeiou])", "i", p)         # «hoy» = «oi», «muy» = «mui»
    p = re.sub(r"n(?=[bp])", "m", p)            # «enviar» = «embiar»
    p = re.sub(r"(.)\1+", r"\1", p)             # «carrpeta», «arroz» = «aros»
    return p.replace("X", "ch")


class _Vocabulario:
    """Las palabras conocidas y, para cada manera de sonar, cuáles suenan así."""

    def __init__(self, palabras: Iterable[str]) -> None:
        self.palabras: Set[str] = {normalizar(p) for p in palabras if p and p.isalpha()}
        self.por_sonido: Dict[str, Set[str]] = {}
        for palabra in self.palabras:
            if len(palabra) >= 3:
                self.por_sonido.setdefault(clave_fonetica(palabra), set()).add(palabra)

    def que_suena_igual(self, palabra: str) -> Optional[str]:
        iguales = self.por_sonido.get(clave_fonetica(palabra), set())
        return next(iter(iguales)) if len(iguales) == 1 else None

    def parecida(self, palabra: str) -> Optional[str]:
        """La única palabra del diccionario a una letra de distancia (de más, de menos, cambiada o
        dos letras dadas la vuelta: «carpta», «muestar»), escrita o sonando («archibos» → «archivos»)."""
        if len(palabra) < 5:
            return None
        cerca = {p for p in _a_una_letra(palabra) if p in self.palabras}
        if len(cerca) == 1:
            return cerca.pop()
        if cerca:
            return None  # dos igual de cerca: no se sabe cuál es
        sonando: Set[str] = set()
        for clave in _a_una_letra(clave_fonetica(palabra)):
            sonando |= self.por_sonido.get(clave, set())
        return sonando.pop() if len(sonando) == 1 else None


_LETRAS = "abcdefghijklmnopqrstuvwxyz"


def _a_una_letra(palabra: str) -> Set[str]:
    """Todo lo que está a un cambio de ``palabra``: una letra quitada, puesta, cambiada o dos dadas la vuelta."""
    cortes = [(palabra[:i], palabra[i:]) for i in range(len(palabra) + 1)]
    quitadas = {a + b[1:] for a, b in cortes if b}
    vueltas = {a + b[1] + b[0] + b[2:] for a, b in cortes if len(b) > 1}
    cambiadas = {a + c + b[1:] for a, b in cortes if b for c in _LETRAS}
    puestas = {a + c + b for a, b in cortes for c in _LETRAS}
    return (quitadas | vueltas | cambiadas | puestas) - {palabra}


_CARGADO: Optional[_Vocabulario] = None


def _vocabulario() -> _Vocabulario:
    global _CARGADO
    if _CARGADO is None:
        from ..python_es.diccionario import cargar

        from ..python_es.tareas import _ALIAS_DE_PROGRAMA, PAGINAS, PROGRAMAS

        abrir = list(PAGINAS) + list(PROGRAMAS) + list(_ALIAS_DE_PROGRAMA) + ["navegador", "internet", "explorador"]
        nombres = [palabra for nombre in abrir for palabra in normalizar(nombre).split()]
        _CARGADO = _Vocabulario(list(cargar().palabras) + _HABLADAS + nombres)
    return _CARGADO


#: Lo que va pegado a un verbo: «kreame» = «crea» + «me».
_PEGADO = re.compile(r"^(?P<raiz>\w{3,}?)(?P<pegado>melo|mela|selo|sela|me|te|lo|la|le|los|las|les|nos)$")


def _corregir_palabra(palabra: str, vocabulario: _Vocabulario, conocidos: Set[str]) -> str:
    n = normalizar(palabra)
    if n in _CORTAS and n not in conocidos:
        return _CORTAS[n]
    if len(n) < 3 or not n.isalpha() or n in vocabulario.palabras or n in conocidos:
        return palabra
    igual = vocabulario.que_suena_igual(n)
    if igual:
        return igual
    m = _PEGADO.match(n)
    if m:  # «kreame», «muestramelo»: se corrige el verbo y se deja lo pegado
        raiz = vocabulario.que_suena_igual(m.group("raiz"))
        if raiz:
            return raiz + m.group("pegado")
    return vocabulario.parecida(n) or palabra


def corregir(texto: str, conocidos: Iterable[str] = ()) -> str:
    """La frase con las palabras mal escritas cambiadas por las del diccionario que suenan igual.

    No se tocan los nombres que ya existen (``conocidos``), lo que va entre
    comillas, los números ni los nombres de archivo (``notas.txt``).

    >>> corregir("muestrame los archibos")
    'muestrame los archivos'
    """
    if any(comilla in texto for comilla in "\"'«»“”‘’"):
        return texto
    vocabulario = _vocabulario()
    conocidos_n = {normalizar(c) for c in conocidos}
    trozos: List[str] = []
    for trozo in re.split(r"(\s+)", texto):
        if not trozo or trozo.isspace():
            trozos.append(trozo)
            continue
        m = re.fullmatch(r"([¿¡(]*)([^\W\d_]+)([?!.,;:)]*)", trozo)
        if not m:  # «notas.txt», «5», «a/b»: tal cual
            trozos.append(trozo)
            continue
        delante, palabra, detras = m.groups()
        trozos.append(delante + _corregir_palabra(palabra, vocabulario, conocidos_n) + detras)
    return "".join(trozos)
