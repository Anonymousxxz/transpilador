"""Montar el archivo .py de una herramienta a partir de su plan (:class:`~.entender.Plan`).

La herramienta que sale funciona sola, con Python 3.8 o más moderno y nada más:
lleva dentro sus pasos (copiados de :mod:`.pasos`, con el nombre ``paso_1``,
``paso_2``...), las ayudas que usan (de :mod:`.pasos` y :mod:`.utiles`) y la
parte común de todas (:mod:`.base`: el menú, los ajustes, el modo automático,
los avisos y el registro).

Cada paso lee sus datos de ``aj`` (los ajustes). Si dos pasos usan el mismo
dato con valores distintos (dos carpetas, dos destinos), al segundo se le
cambia el nombre (``carpeta_2``) dentro de su paso.
"""

from __future__ import annotations

import ast
import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from . import acciones as A
from .entender import Paso, Plan

__all__ = ["Montada", "montar", "nombre_de", "titulo_de"]

_AQUI = os.path.dirname(os.path.abspath(__file__))
_MARCA_BASE = "\n# === BASE ===\n"


@dataclass
class _Modulo:
    texto: str
    arbol: ast.Module
    #: nombre → (nodo, texto) de lo que se define arriba del todo (funciones, clases, constantes).
    definiciones: Dict[str, Tuple[ast.AST, str]] = field(default_factory=dict)
    orden: List[str] = field(default_factory=list)
    importaciones: List[str] = field(default_factory=list)


_CARGADOS: Dict[str, _Modulo] = {}


def _modulo(nombre: str) -> _Modulo:
    if nombre not in _CARGADOS:
        with open(os.path.join(_AQUI, nombre + ".py"), encoding="utf-8") as f:
            texto = f.read()
        arbol = ast.parse(texto)
        m = _Modulo(texto, arbol)
        for nodo in arbol.body:
            if isinstance(nodo, (ast.FunctionDef, ast.ClassDef)):
                m.definiciones[nodo.name] = (nodo, ast.get_source_segment(texto, nodo))
                m.orden.append(nodo.name)
            elif isinstance(nodo, ast.Assign):
                for objetivo in nodo.targets:
                    if isinstance(objetivo, ast.Name):
                        m.definiciones[objetivo.id] = (nodo, ast.get_source_segment(texto, nodo))
                        m.orden.append(objetivo.id)
            elif isinstance(nodo, ast.Import):
                m.importaciones.extend("import %s" % a.name for a in nodo.names)
            elif isinstance(nodo, ast.ImportFrom) and not nodo.level and nodo.module != "__future__":
                m.importaciones.append(ast.get_source_segment(texto, nodo))
        _CARGADOS[nombre] = m
    return _CARGADOS[nombre]


def _usados(nodo: ast.AST) -> Set[str]:
    return {n.id for n in ast.walk(nodo) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def _ayudas_que_hacen_falta(nombres: Set[str]) -> List[Tuple[str, str]]:
    """Las funciones y constantes de pasos.py y utiles.py que usan ``nombres`` (y las que usan esas)."""
    pasos, utiles = _modulo("pasos"), _modulo("utiles")
    pendientes = list(nombres)
    vistas: Set[str] = set()
    while pendientes:
        nombre = pendientes.pop()
        if nombre in vistas:
            continue
        vistas.add(nombre)
        for modulo in (pasos, utiles):
            if nombre in modulo.definiciones:
                pendientes.extend(_usados(modulo.definiciones[nombre][0]) - vistas)
                break
    salida: List[Tuple[str, str]] = []
    for modulo in (utiles, pasos):
        hechos: Set[int] = set()
        for nombre in modulo.orden:
            nodo, texto = modulo.definiciones[nombre]
            if nombre in vistas and id(nodo) not in hechos:
                hechos.add(id(nodo))
                salida.append((nombre, texto))
    return salida


# ======================================================================
# El nombre de la herramienta
# ======================================================================
_PALABRAS_VACIAS = {"y", "e", "o", "u", "de", "del", "la", "el", "los", "las", "un", "una", "unos", "unas", "que",
                    "a", "al", "en", "con", "su", "sus", "por", "para", "lo", "le", "les", "me", "mi", "mis", "tu",
                    "tus", "se", "https", "http", "www"}

#: Para el título: las palabras del nombre del archivo con sus tildes («tamano» → «tamaño»).
_CON_TILDE = {
    "tamano": "tamaño", "imagenes": "imágenes", "mas": "más", "atras": "atrás", "bateria": "batería",
    "musica": "música", "videos": "vídeos", "dias": "días", "numero": "número", "numeros": "números",
    "contrasenas": "contraseñas", "ip": "IP", "cpu": "CPU", "csv": "CSV", "pdf": "PDF", "json": "JSON",
    "html": "HTML", "zip": "ZIP", "url": "URL", "lineas": "líneas", "codigo": "código", "pagina": "página",
    "electronicos": "electrónicos", "informacion": "información", "fotografias": "fotografías",
    "cancion": "canción", "telefono": "teléfono", "camara": "cámara", "graficos": "gráficos", "rapido": "rápido",
    "ultimos": "últimos", "ultimas": "últimas", "papelera": "papelera", "dispositivos": "dispositivos",
    "levantate": "levántate", "recuerdame": "recuérdame", "avisame": "avísame", "jpg": "JPG", "png": "PNG",
    "mp3": "MP3", "mp4": "MP4", "txt": "TXT", "ram": "RAM", "usb": "USB",
}


def _sencillo(texto: Any) -> str:
    texto = str(texto)
    texto = os.path.basename(texto.rstrip("/\\")) or texto
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9]+", "_", sin_tildes).strip("_").lower()


def _corto(texto: Any, palabras: int = 4) -> str:
    """Lo que se pone en el nombre de un archivo: sin tildes, sin «de», «la»..., y como mucho 4 palabras."""
    partes = [p for p in _sencillo(texto).split("_") if p]
    utiles = [p for p in partes if p not in _PALABRAS_VACIAS] or partes
    return "_".join(utiles[:palabras])


def titulo_de(nombre: str) -> str:
    """«tamano_de_descargas» → «Tamaño de descargas»."""
    palabras = [p for p in re.split(r"[_\s]+", os.path.splitext(os.path.basename(nombre))[0]) if p]
    titulo = " ".join(_CON_TILDE.get(p.lower(), p) for p in palabras).strip()
    return (titulo[:1].upper() + titulo[1:]) if titulo else "Herramienta"


#: Pasos que no dicen qué hace la herramienta (de dónde coge las cosas, quitar las ya vistas...).
_GENERICOS = {"seleccionar", "solo_nuevos", "filtrar_lineas", "huellas", "codigo"}
#: Lo que se mide del ordenador: si se piden varias cosas, el nombre las dice todas.
_MEDIDAS = ("cpu", "memoria", "disco", "bateria", "temperatura")


def nombre_de(plan: Plan) -> str:
    """El nombre del archivo (sin «.py»): el pedido o uno que diga lo que hace («organizar_descargas»)."""
    if plan.nombre:
        return _sencillo(plan.nombre) or "herramienta"
    explicitos = [p for p in plan.pasos if not p.implicito]
    # Lo que hace (mover, convertir, contar...) dice más que de dónde coge los archivos
    concretos = [p for p in explicitos if p.clave not in _GENERICOS and p.accion.papel != "salida"]
    principales = ([p for p in explicitos if p.accion.papel == "accion" and p.clave != "codigo"] or concretos
                   or [p for p in plan.principales if p.clave != "codigo"] or plan.principales or explicitos or plan.pasos)
    if not principales:
        return "herramienta"
    paso = principales[0]
    if paso.clave == "codigo":
        return _corto(paso.valores.get("_frase", "")) or "herramienta"
    if paso.clave in _MEDIDAS:
        medidas: List[str] = []
        for p in explicitos:
            nombre_medida = "procesador" if p.clave == "cpu" else p.clave
            if p.clave in _MEDIDAS and nombre_medida not in medidas:
                medidas.append(nombre_medida)
        if len(medidas) >= 3:
            return "vigilar_ordenador"
        if len(medidas) == 2:
            return "vigilar_%s_y_%s" % (medidas[0], medidas[1])
    claves = {p.clave for p in plan.pasos}
    if paso.clave == "borrar" and "carpetas_vacias" in claves:
        return "borrar_carpetas_vacias"
    if plan.modo == "vigilar" and paso.accion.papel in ("salida", "fuente", "filtro"):
        return ("vigilar_" + _corto(plan.vigila or "carpeta", 2)).strip("_")
    valores: Dict[str, Any] = {}
    seleccion = next((p for p in plan.pasos if p.clave == "seleccionar"), None)
    if seleccion is not None:
        valores.update(seleccion.valores)
    valores.update(paso.valores)
    if plan.vigila:
        valores.setdefault("carpeta", plan.vigila)

    def poner(m: "re.Match[str]") -> str:
        valor = valores.get(m.group(1))
        if isinstance(valor, (list, tuple)):
            valor = "_".join(str(v).lstrip(".") for v in valor[:2])
        return _corto(valor, 3) if valor not in (None, "", []) else ""

    plantilla = paso.accion.archivo
    if paso.clave == "borrar" and "duplicados" in claves:
        plantilla = "borrar_duplicados_{carpeta}"
    elif paso.clave == "borrar" and not valores.get("carpeta"):
        plantilla = "borrar_archivos"
    nombre = re.sub(r"\{(\w+)\}", poner, plantilla)
    nombre = re.sub(r"_+", "_", nombre).strip("_")
    nombre = re.sub(r"_(?:a|de|en)$", "", nombre)
    if plan.modo == "vigilar" and not nombre.startswith("vigilar"):
        nombre = nombre or "vigilar"
    return nombre[:60].strip("_") or "herramienta"


# ======================================================================
# Los pasos con sus datos
# ======================================================================
_RE_CLAVE = re.compile(r'(\baj\[\s*")(\w+)("\s*\])|(\baj\.get\(\s*")(\w+)(")')


def _claves_de(texto: str) -> Set[str]:
    return {m.group(2) or m.group(5) for m in _RE_CLAVE.finditer(texto)}


def _con_claves(texto: str, mapa: Dict[str, str]) -> str:
    def cambiar(m: "re.Match[str]") -> str:
        if m.group(2):
            return m.group(1) + mapa.get(m.group(2), m.group(2)) + m.group(3)
        return m.group(4) + mapa.get(m.group(5), m.group(5)) + m.group(6)

    return _RE_CLAVE.sub(cambiar, texto)


def _texto_seguro(texto: str) -> str:
    """Texto que puede ir dentro de la explicación de arriba (entre triples comillas) tal cual."""
    return str(texto).replace("\\", "\\\\").replace('"""', '\\"\\"\\"')


def _paso_copiado(numero: int, paso: Paso, mapa: Dict[str, str], guarda: bool) -> str:
    """La función del paso, con su nombre (paso_N), su explicación y sus datos con el nombre que les toca."""
    nodo, texto = _modulo("pasos").definiciones[paso.accion.paso]
    assert isinstance(nodo, ast.FunctionDef)
    lineas = texto.splitlines()
    cuerpo = nodo.body
    tiene_doc = cuerpo and isinstance(cuerpo[0], ast.Expr) and isinstance(getattr(cuerpo[0], "value", None), ast.Constant) \
        and isinstance(cuerpo[0].value.value, str)
    primera = nodo.lineno
    if tiene_doc:
        desde = cuerpo[0].end_lineno - primera + 1
    else:
        desde = 1
    resto = lineas[desde:]
    explicacion = _texto_seguro(paso.explicacion.rstrip("."))
    cabeza = "def paso_%d(h, aj, entrada):" % numero
    doc = '    """%s."""' % explicacion
    nuevas = [cabeza, doc]
    if guarda:
        nuevas.append("    _si_no_toca(h, entrada)  # si lo que se mira no se cumple, en esta vuelta no se hace nada más")
    return _con_claves("\n".join(nuevas + resto), mapa)


@dataclass
class _Dato:
    clave: str
    valor: Any
    pregunta: str = ""
    tipo: str = "texto"
    fijo: bool = False


def _repartir_claves(pasos: List[Paso]) -> Tuple[List[Dict[str, str]], Dict[str, _Dato], List[str]]:
    """Qué nombre tiene cada dato en cada paso, todos los datos con su valor y los que hacen falta sí o sí."""
    usados: Dict[str, _Dato] = {}
    mapas: List[Dict[str, str]] = []
    obligatorios: List[str] = []
    for paso in pasos:
        _, texto = _modulo("pasos").definiciones[paso.accion.paso]
        claves = _claves_de(texto) | set(paso.valores)
        mapa: Dict[str, str] = {}
        for clave in sorted(claves):
            tiene = clave in paso.valores
            valor = paso.valores.get(clave)
            obligatorio = clave in paso.accion.obligatorios
            if not tiene and not obligatorio:
                if clave in usados:  # otro paso tiene un valor con ese nombre: este usa uno libre
                    mapa[clave] = _libre(clave, usados)
                    usados[mapa[clave]] = _Dato(mapa[clave], None, fijo=True)
                continue
            ajuste = paso.accion.ajustes.get(clave)
            fijo = clave.startswith("_") or ajuste is None
            nombre = clave
            if clave in usados:
                anterior = usados[clave]
                if not (anterior.valor == valor and anterior.fijo == fijo and (tiene or anterior.valor is None)):
                    nombre = _libre(clave, usados)
            if nombre not in usados:
                usados[nombre] = _Dato(nombre, valor if tiene else ("" if not fijo else None),
                                       ajuste.pregunta if ajuste else "", ajuste.tipo if ajuste else "texto", fijo)
            mapa[clave] = nombre
            if obligatorio and nombre not in obligatorios:
                obligatorios.append(nombre)
        mapas.append(mapa)
    # Preguntas repetidas: se dice de qué paso son
    vistas: Dict[str, int] = {}
    for dato in usados.values():
        if dato.fijo or not dato.pregunta:
            continue
        vistas[dato.pregunta] = vistas.get(dato.pregunta, 0) + 1
        if vistas[dato.pregunta] > 1:
            dato.pregunta = "%s (%d)" % (dato.pregunta, vistas[dato.pregunta])
    return mapas, usados, obligatorios


def _libre(clave: str, usados: Dict[str, Any]) -> str:
    i = 2
    while "%s_%d" % (clave, i) in usados:
        i += 1
    return "%s_%d" % (clave, i)


# ======================================================================
# El archivo entero
# ======================================================================
@dataclass
class Montada:
    """Una herramienta lista para escribirse."""

    archivo: str
    codigo: str
    titulo: str
    descripcion: str
    #: Lo que hace, paso a paso, en frases («Mira los archivos (.pdf) de Descargas»...).
    explicacion: List[str]
    #: Lo que preguntará la primera vez porque no se ha dicho (las preguntas).
    preguntara: List[str]
    #: Hace cambios (mueve, borra, apaga...): la prueba sin terminal se hace en simulacro.
    cambia: bool
    plan: Plan


def _frase_de_pasos(frases: List[str]) -> str:
    frases = [f[:1].lower() + f[1:] for f in frases if f]
    if not frases:
        return ""
    if len(frases) == 1:
        return frases[0]
    return ", ".join(frases[:-1]) + " y " + frases[-1]


def montar(plan: Plan, archivo: str = "") -> Montada:
    """El código de la herramienta del ``plan``.

    :param archivo: el nombre del archivo (para la ayuda); si no se da, el que le toca por lo que hace.
    """
    nombre = archivo or nombre_de(plan) + ".py"
    base_nombre = os.path.basename(nombre)
    titulo = titulo_de(plan.nombre) if plan.nombre else titulo_de(base_nombre)
    pasos = plan.pasos
    explicacion = [p.explicacion for p in pasos]
    visibles = [p.explicacion for p in pasos if not (p.implicito and p.clave == "mostrar")]
    descripcion = "%s: %s." % (plan.cuando, _frase_de_pasos(visibles))

    mapas, datos, obligatorios = _repartir_claves(pasos)
    # Lo que vigila (en el modo vigilar): la carpeta y los tipos del paso que elige los archivos nuevos
    vigila = filtro = ""
    if plan.modo == "vigilar":
        for paso, mapa in zip(pasos, mapas):
            if paso.clave == "seleccionar":
                vigila = mapa.get("carpeta", "carpeta")
                if "carpeta" not in mapa:
                    mapa["carpeta"] = vigila
                if vigila not in datos:
                    datos[vigila] = _Dato(vigila, plan.vigila or "", "¿Qué carpeta vigilo?", "carpeta")
                    if not plan.vigila:
                        obligatorios.append(vigila)
                if "extensiones" in mapa and not datos[mapa["extensiones"]].fijo:
                    filtro = mapa["extensiones"]
                break

    funciones: List[str] = []
    nombres_de_pasos: Set[str] = set()
    usa_guarda = False
    anterior: Optional[Paso] = None
    for numero, (paso, mapa) in enumerate(zip(pasos, mapas), 1):
        guarda = anterior is not None and anterior.accion.sale == "medida" and paso.accion.papel not in ("salida",) \
            and paso.clave not in ("seleccionar", "codigo")
        usa_guarda = usa_guarda or guarda
        funciones.append(_paso_copiado(numero, paso, mapa, guarda))
        nombres_de_pasos.add(paso.accion.paso)
        if paso.accion.sale != "igual" or paso.accion.papel == "medida":
            anterior = paso
    usados: Set[str] = set()
    for paso in pasos:
        usados |= _usados(_modulo("pasos").definiciones[paso.accion.paso][0])
    if usa_guarda:
        usados.add("_si_no_toca")
    ayudas = _ayudas_que_hacen_falta(usados)

    base = _modulo("base")
    corte = base.texto.index(_MARCA_BASE) + len(_MARCA_BASE)
    texto_base = "\n".join(l for l in base.texto[corte:].splitlines() if not re.match(r"^(?:import|from) \w", l))
    importaciones = sorted(set(base.importaciones) | set(_modulo("pasos").importaciones) | set(_modulo("utiles").importaciones),
                           key=lambda t: (t.startswith("from"), t))

    ajustes = [d for d in datos.values() if not d.fijo]
    fijos = {d.clave: d.valor for d in datos.values() if d.fijo and d.valor is not None}
    preguntara = [d.pregunta for d in ajustes if d.clave in obligatorios and d.valor in ("", None, [])]
    cambia = any(p.accion.cambia for p in pasos)

    cabecera = ['#!/usr/bin/env python3', '"""%s' % _texto_seguro(titulo), "",
                _texto_seguro(descripcion), "", "Lo que hace:"]
    cabecera += ["  %d. %s." % (i, _texto_seguro(e.rstrip("."))) for i, e in enumerate(explicacion, 1)]
    cabecera += ["", "Cómo se usa:",
                 "  python3 %s              enseña un menú (ajustes, hacerlo ahora, que lo haga solo...)" % base_nombre,
                 "  python3 %s --auto       lo hace solo, sin preguntar nada" % base_nombre,
                 "  python3 %s --una-vez    lo hace una vez y termina" % base_nombre]
    if cambia:
        cabecera.append("  python3 %s --simulacro  dice lo que haría, sin tocar nada" % base_nombre)
    cabecera += ["  python3 %s --ayuda      todas las opciones" % base_nombre, "",
                 "Se pidió así: «%s»" % _texto_seguro(plan.pedido), "",
                 "La creó la fábrica de herramientas del Transpilador. Funciona sola: solo necesita Python 3.",
                 '"""', ""]
    partes = ["\n".join(cabecera), "\n".join(importaciones), "", "",
              "# === Lo que hace esta herramienta ===",
              "NOMBRE = %r" % titulo,
              "DESCRIPCION = %r" % descripcion,
              "PIDIO = %r" % plan.pedido,
              "MODO = %r" % plan.modo,
              "INTERVALO = %r" % int(plan.intervalo or 0),
              "A_LAS = %r" % plan.a_las,
              "DIAS = %r" % list(plan.dias),
              "VIGILA = %r" % vigila,
              "FILTRO = %r" % filtro,
              "CAMBIA_COSAS = %r" % cambia,
              "SIN_PREGUNTAR = %r" % bool(plan.sin_preguntar),
              "#: Lo que se puede cambiar (clave, pregunta, tipo, valor): se guarda en el archivo .ajustes.json.",
              "AJUSTES = ["]
    partes += ["    (%r, %r, %r, %r)," % (d.clave, d.pregunta or d.clave, d.tipo, d.valor) for d in ajustes]
    partes += ["]", "#: Lo que se pidió y no se pregunta.", "FIJOS = {"]
    partes += ["    %r: %r," % (clave, valor) for clave, valor in fijos.items()]
    partes += ["}", "OBLIGATORIOS = %r" % obligatorios, "", ""]
    partes += [f + "\n\n" for f in funciones]
    partes += ["PASOS = [%s]" % ", ".join("paso_%d" % i for i in range(1, len(funciones) + 1)), "", ""]
    if ayudas:
        partes += ["# === Ayudas de los pasos ===", ""]
        partes += [texto + "\n\n" for _, texto in ayudas]
    partes += ["# === Lo común de todas las herramientas (no hace falta tocarlo) ===", texto_base.strip("\n"), "", "",
               'if __name__ == "__main__":',
               "    sys.exit(Herramienta(NOMBRE, DESCRIPCION, __file__, AJUSTES, PASOS, modo=MODO, intervalo=INTERVALO,",
               "                         a_las=A_LAS, vigila=VIGILA, peligrosa=CAMBIA_COSAS, pidio=PIDIO, filtro=FILTRO,",
               "                         dias=DIAS, fijos=FIJOS, obligatorios=OBLIGATORIOS,",
               "                         sin_preguntar=SIN_PREGUNTAR).main())", ""]
    codigo = "\n".join(partes)
    codigo = re.sub(r"\n{4,}", "\n\n\n", codigo)
    compile(codigo, base_nombre, "exec")  # si algo no encaja, que se vea aquí y no al usarla
    return Montada(base_nombre, codigo, titulo, descripcion, explicacion, preguntara, cambia, plan)
