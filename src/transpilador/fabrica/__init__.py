"""La fábrica de herramientas: le pides una herramienta en español y te la crea.

Una herramienta es un archivo ``.py`` que funciona solo (con Python 3.8 o más
moderno y nada más): tiene un menú, ajustes que se guardan, un modo
automático (cada cierto tiempo, a una hora, vigilando una carpeta...),
avisos, un registro de lo que hace y un simulacro para ver lo que haría sin
tocar nada.

Cómo se decide qué crear, todo con reglas escritas a mano (sin ningún
modelo ni servicio de fuera):

1. Se entiende el pedido con :func:`.entender.entender`: qué pasos, con qué
   datos y cuándo. Si se entiende entero, se monta la herramienta con
   :func:`.escribir.montar`.
2. Si se pide algo que ya se sabe hacer como programa completo (una
   calculadora, el juego del ahorcado, un servidor web...), se usa ese.
3. Si es un programa que se describe («que pida dos números y muestre la
   suma»), se escribe con el español telegráfico del transpilador.
4. Si no, se dice qué parte no se ha entendido, con ejemplos de cómo pedirlo.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Union

from ..mente.crear import Pregunta
from .entender import Plan, entender

__all__ = ["Propuesta", "Pregunta", "proponer", "guardar", "carpeta_de_herramientas", "sugerencias", "EJEMPLOS"]

#: Ejemplos de pedidos (los que salen en la ayuda y cuando algo no se entiende).
EJEMPLOS = [
    "organiza mis descargas por tipo",
    "cada vez que llegue un pdf a descargas, muévelo a documentos",
    "haz una copia de seguridad de documentos cada día a las 22:00 en /media/usb/copias",
    "avísame si la batería baja del 20%",
    "comprueba cada 5 minutos si https://mi-web.es funciona y avísame si se cae",
    "busca las fotos repetidas en imágenes y mándalas a la papelera",
    "recuérdame beber agua cada hora",
    "un temporizador de 25 minutos",
]

#: Programas del catálogo de :mod:`..mente.catalogo` que la fábrica hace mejor con sus pasos
#: (con menú, ajustes y modo automático).
_SUSTITUIDAS = {"organizador", "copia", "buscador", "renombrador", "monitor", "temporizador", "escaner"}


@dataclass
class Propuesta:
    """Una herramienta lista para probarse y guardarse."""

    #: El nombre de su archivo («organizar_descargas.py»).
    archivo: str
    titulo: str
    #: Lo que hace, en una frase.
    descripcion: str
    #: Lo que hace, paso a paso.
    explicacion: List[str]
    #: Lo que preguntará la primera vez (porque no se ha dicho).
    preguntara: List[str]
    #: Hace cambios (mueve, borra, apaga...): la prueba sin terminal se hace en simulacro.
    cambia: bool
    #: Cómo se usa, en líneas («python3 x.py --auto: lo hace solo»...).
    uso: List[str]
    #: «plan» (una herramienta de la fábrica), «plantilla» (un programa del catálogo) o «programa» (descrito).
    origen: str
    #: Te pregunta cosas mientras se usa (la prueba solo se puede ver en una terminal).
    interactiva: bool = False
    #: Cuándo lo hace («Cada día a las 22:00»...), si es una herramienta de la fábrica.
    cuando: str = ""
    plan: Optional[Plan] = None
    _hacer: Optional[Callable[[str], str]] = field(default=None, repr=False)

    def codigo(self, archivo: str = "") -> str:
        """El código, sabiendo ya cómo se llama su archivo (lo dice en su ayuda)."""
        assert self._hacer is not None
        return self._hacer(os.path.basename(archivo or self.archivo))


# ======================================================================
# Decidir qué herramienta crear
# ======================================================================
def proponer(texto: str) -> Union[Propuesta, Pregunta]:
    """La herramienta que se pide (:class:`Propuesta`), o una :class:`Pregunta` si falta saber algo."""
    from ..mente.catalogo import buscar_plantilla, cifras, llano

    texto = " ".join(str(texto or "").split())
    if not texto:
        return Pregunta("¿Qué herramienta quieres?", "descripcion", EJEMPLOS[:4])
    plan = entender(texto)
    # El programa se nombra con palabras, no dentro de un archivo, una web o unas comillas («servidor.log»)
    nombrado = re.sub(r"[\"«“][^\"»”]*[\"»”]", " ", texto)
    nombrado = re.sub(r"\S+://\S+|\S*[/\\]\S*|\S+\.(?!py\b)[A-Za-z0-9]{1,5}\b", " ", nombrado)
    try:
        n = llano(cifras(nombrado))
    except Exception:  # noqa: BLE001 - una frase rara no debe romper nada: se busca tal cual
        n = llano(nombrado)
    plantilla = buscar_plantilla(n)
    explicitos = [p for p in plan.pasos if not p.implicito]
    hacen = [p for p in explicitos if p.clave != "codigo" and p.accion.papel != "salida"]
    solo_codigo = bool(explicitos) and all(p.clave == "codigo" for p in explicitos)
    # Un programa del catálogo que se nombra («una calculadora», «el juego del ahorcado»), si no se pide más
    if plantilla is not None and plantilla.clave not in _SUSTITUIDAS and not plan.automatico and len(hacen) <= 1:
        return _de_plantilla(plantilla, texto)
    # Una herramienta de la fábrica, si se ha entendido entera
    if plan.completo and not (solo_codigo and not plan.automatico):
        return _de_plan(plan)
    # Un programa que se describe («que pida dos números y muestre la suma»)
    resultado = _de_mente(texto)
    if isinstance(resultado, Propuesta):
        return resultado
    if plan.completo:
        return _de_plan(plan)
    if isinstance(resultado, Pregunta) and resultado.tipo == "juego":
        return resultado
    if plan.no_entendido:
        return Pregunta("No sé hacer todavía esta parte: %s." % "; ".join("«%s»" % t for t in plan.no_entendido),
                        "no_entendido", sugerencias(texto), list(plan.no_entendido))
    return Pregunta("No he entendido qué tiene que hacer la herramienta.", "descripcion", sugerencias(texto))


def _de_plan(plan: Plan) -> Propuesta:
    from .escribir import montar, nombre_de

    archivo = nombre_de(plan) + ".py"
    montada = montar(plan, archivo)
    uso = ["python3 %s              enseña un menú (hacerlo ahora, ajustes, que lo haga solo...)" % archivo,
           "python3 %s --auto       lo hace solo, sin preguntar nada" % archivo,
           "python3 %s --una-vez    lo hace una vez y termina" % archivo]
    if montada.cambia:
        uso.append("python3 %s --simulacro  dice lo que haría, sin tocar nada" % archivo)
    uso.append("python3 %s --ayuda      todas las opciones" % archivo)
    return Propuesta(
        archivo=archivo, titulo=montada.titulo, descripcion=montada.descripcion, explicacion=list(montada.explicacion),
        preguntara=list(montada.preguntara), cambia=montada.cambia, uso=uso, origen="plan", cuando=plan.cuando,
        plan=plan, _hacer=lambda nombre: montar(plan, nombre).codigo,
    )


def _de_plantilla(plantilla, texto: str) -> Propuesta:
    from ..mente.crear import Pedido, _programa_de_plantilla

    programa = _programa_de_plantilla(plantilla, Pedido(texto=texto))
    explicacion = [programa.descripcion] + ([programa.detalle] if programa.detalle else [])
    archivo = programa.archivo
    return Propuesta(
        archivo=archivo, titulo=plantilla.titulo, descripcion=programa.descripcion, explicacion=explicacion,
        preguntara=[], cambia=False, uso=["python3 %s    %s" % (archivo, programa.uso)], origen="plantilla",
        interactiva=True, _hacer=programa.codigo,
    )


def _de_mente(texto: str) -> Union[Propuesta, Pregunta, None]:
    """Un programa descrito o del catálogo, con lo que ya sabía crear el transpilador."""
    from ..mente.crear import Programa, entender_pedido, nombre_de_archivo, programa_para

    pedido = entender_pedido(texto) or entender_pedido(texto, relajado=True)
    if pedido is None or not (pedido.descripcion or pedido.cosa):
        pedido = entender_pedido("crea un programa que " + texto)
    if pedido is None:
        return None
    try:
        resultado = programa_para(pedido)
    except Exception:  # noqa: BLE001 - si no se puede escribir así, se dice que no se ha entendido
        return None
    if not isinstance(resultado, Programa):
        return resultado
    archivo = nombre_de_archivo(pedido.archivo or resultado.archivo)
    descripcion = resultado.descripcion[:1].upper() + resultado.descripcion[1:]
    pide = "pedir" in resultado.codigo_python or "input(" in resultado.codigo_python or resultado.plantilla is not None
    return Propuesta(
        archivo=archivo, titulo=descripcion, descripcion=descripcion,
        explicacion=[descripcion] + ([resultado.detalle] if resultado.detalle else []),
        preguntara=[], cambia=False, uso=["python3 %s    %s" % (archivo, resultado.uso)],
        origen="plantilla" if resultado.plantilla is not None else "programa", interactiva=pide,
        _hacer=resultado.codigo,
    )


def sugerencias(texto: str, cuantas: int = 4) -> List[str]:
    """Ejemplos de pedidos parecidos a ``texto`` (de las acciones que más se le parecen)."""
    from . import acciones as A
    from .entender import corregir
    from .lectura import Frase

    try:
        frase = Frase(corregir(texto))
    except Exception:  # noqa: BLE001 - si la corrección falla, con la frase tal cual
        frase = Frase(texto)
    puntuadas = []
    for a in A.ACCIONES:
        if not a.reglas or not a.ejemplos:
            continue
        puntos = 0
        for regla, peso in a.reglas:
            try:
                if frase.buscar(regla):
                    puntos += peso
            except re.error:
                continue
        palabras = set(re.findall(r"\w{4,}", frase.n))
        puntos += len(palabras & set(re.findall(r"\w{4,}", " ".join(a.ejemplos).lower()))) * 0.5
        if puntos > 0:
            puntuadas.append((puntos, a.ejemplos[0]))
    puntuadas.sort(key=lambda p: -p[0])
    elegidos = list(dict.fromkeys(e for _, e in puntuadas))[:cuantas]
    for ejemplo in EJEMPLOS:
        if len(elegidos) >= cuantas:
            break
        if ejemplo not in elegidos:
            elegidos.append(ejemplo)
    return elegidos


# ======================================================================
# Guardar
# ======================================================================
def carpeta_de_herramientas(carpeta: str = "") -> str:
    """La carpeta donde se guardan: la que se diga, la de TRANSPILADOR_HERRAMIENTAS o «herramientas» (aquí)."""
    return os.path.abspath(os.path.expanduser(carpeta or os.environ.get("TRANSPILADOR_HERRAMIENTAS") or "herramientas"))


def ruta_libre(ruta: str) -> str:
    """La ruta si no existe; si existe, la misma con _2, _3... (nunca se pisa una herramienta)."""
    if not os.path.exists(ruta):
        return ruta
    base, extension = os.path.splitext(ruta)
    i = 2
    while os.path.exists("%s_%d%s" % (base, i, extension)):
        i += 1
    return "%s_%d%s" % (base, i, extension)


def escribir_en(propuesta: Propuesta, ruta: str) -> str:
    """Escribe la herramienta en ``ruta`` (tal cual) y la deja lista para ejecutarse."""
    carpeta = os.path.dirname(os.path.abspath(ruta))
    os.makedirs(carpeta, exist_ok=True)
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        f.write(propuesta.codigo(ruta))
    try:
        os.chmod(ruta, os.stat(ruta).st_mode | 0o111)
    except OSError:
        pass  # en algunos sistemas no se puede: se usa igual con «python3 archivo.py»
    return ruta


def guardar(propuesta: Propuesta, carpeta: str = "") -> str:
    """Guarda la herramienta en la carpeta de herramientas (sin pisar ninguna) y devuelve dónde ha quedado."""
    carpeta = carpeta_de_herramientas(carpeta)
    return escribir_en(propuesta, ruta_libre(os.path.join(carpeta, propuesta.archivo)))


class Borrador:
    """Una herramienta escrita en una carpeta temporal, para probarla antes de guardarla (o tirarla)."""

    def __init__(self, propuesta: Propuesta, carpeta: str = "") -> None:
        self.propuesta = propuesta
        self.carpeta = carpeta_de_herramientas(carpeta)
        self.nombre = os.path.basename(ruta_libre(os.path.join(self.carpeta, propuesta.archivo)))
        self.temporal = tempfile.mkdtemp(prefix="herramienta_")
        self.ruta = escribir_en(propuesta, os.path.join(self.temporal, self.nombre))

    def quedarsela(self) -> str:
        """La pasa (con lo que haya creado al probarla: sus ajustes, su registro...) a la carpeta de herramientas."""
        os.makedirs(self.carpeta, exist_ok=True)
        final = ruta_libre(os.path.join(self.carpeta, self.nombre))
        viejo = os.path.splitext(self.nombre)[0]
        nuevo = os.path.splitext(os.path.basename(final))[0]
        for entrada in sorted(os.listdir(self.temporal)):
            origen = os.path.join(self.temporal, entrada)
            if entrada == self.nombre:
                destino = final
            elif entrada.startswith(viejo + ".") and viejo != nuevo:
                destino = ruta_libre(os.path.join(self.carpeta, nuevo + entrada[len(viejo):]))
            else:
                destino = ruta_libre(os.path.join(self.carpeta, entrada))
            shutil.move(origen, destino)
        shutil.rmtree(self.temporal, ignore_errors=True)
        return final

    def tirarla(self) -> None:
        shutil.rmtree(self.temporal, ignore_errors=True)
