"""Los pasos con los que se montan las herramientas.

Cada paso es una función ``paso(h, aj, entrada)``:

* ``h`` es la :class:`~.base.Herramienta` (decir, avisar, mover, preguntar...),
* ``aj`` son los ajustes (lo que la persona puede cambiar) y lo fijo, que
  empieza por «_» (lo que se pidió y no se pregunta: «por tipo», «menos de»),
* ``entrada`` es lo que devolvió el paso anterior.

Lo que va de un paso a otro es siempre una de estas cosas:

* una lista de archivos (rutas),
* una lista de filas (diccionarios: lo que sale en una tabla),
* una medida: ``{"que", "valor", "texto", "cumple", "aviso"}`` (``cumple`` es
  None si no se ha pedido ninguna condición),
* un texto.

La fábrica copia en cada herramienta los pasos que usa (cambiándoles el
nombre a ``paso_1``, ``paso_2``...) y las funciones de aquí, de
:mod:`.utiles` y de :mod:`.base` que necesitan.
"""

import csv
import datetime
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile

from .base import extensiones_de, llano, numero, ruta, tamano_legible, texto_intervalo, tipo_de
from .utiles import (
    FORMATOS_DE_AUDIO,
    FORMATOS_DE_IMAGEN,
    FORMATOS_DE_OFICINA,
    FORMATOS_DE_VIDEO,
    PATRONES,
    SERVICIOS,
    abrir_algo,
    convertir_con_programa,
    texto_de_documento,
    bajar_archivo,
    bateria,
    cerrar_proceso,
    cpu_uso,
    disco_uso,
    dispositivos_de_la_red,
    duracion,
    escanear_puertos,
    fecha_objetivo,
    ip_local,
    leer_html,
    leer_tabla,
    leer_web,
    memoria_uso,
    numero_de,
    ping,
    proceso_abierto,
    procesos,
    puerta_de_enlace,
    resumen_de_cambios,
    temperatura,
    tiempo_encendido,
)


# ======================================================================
# Ayudas de los pasos
# ======================================================================
def _junto_a_la_herramienta(h, nombre):
    """Una ruta relativa se deja junto a la herramienta; una completa (o «~/...») se respeta."""
    nombre = os.path.expanduser(str(nombre))
    if os.path.isabs(nombre):
        return nombre
    if re.match(r"^(?:descargas|documentos|escritorio|imagenes|fotos|musica|videos)(?:[/\\]|$)", llano(nombre)):
        primera, _, resto = nombre.replace("\\", "/").partition("/")
        return os.path.join(ruta(primera), resto) if resto else ruta(primera)
    return os.path.join(os.path.dirname(h.archivo), nombre)


def _hoy(formato="%Y-%m-%d"):
    return datetime.datetime.now().strftime(formato)


def _cumple(valor, umbral, sentido):
    """¿Se cumple la condición? None si no se ha pedido ninguna (o no hay valor)."""
    if umbral in (None, "") or not sentido or valor is None:
        return None
    if sentido == "menos":
        return valor < float(umbral)
    if sentido == "igual":
        return valor == float(umbral)
    if sentido == "minimo":
        return valor >= float(umbral)
    if sentido == "maximo":
        return valor <= float(umbral)
    return valor > float(umbral)


def _medida(que, valor, texto, umbral=None, sentido=None, unidad="", aviso=""):
    cumple = _cumple(valor, umbral, sentido)
    if cumple and not aviso:
        aviso = "%s (%s %s%s)" % (texto, "por debajo de" if sentido == "menos" else "por encima de",
                                  numero(umbral), unidad)
    return {"que": que, "valor": valor, "texto": texto, "cumple": cumple, "aviso": aviso or texto}


def _es_medida(elemento):
    return isinstance(elemento, dict) and "texto" in elemento and "cumple" in elemento


def _filas_de(entrada):
    """Lo que llega, como filas de una tabla (para enseñarlo o guardarlo)."""
    ahora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if entrada is None:
        return []
    if isinstance(entrada, (list, tuple)) and entrada and all(_es_medida(e) for e in entrada):
        return [{"fecha": ahora, "que": e.get("que", ""), "valor": e.get("valor", ""), "texto": e.get("texto", "")}
                for e in entrada]
    if isinstance(entrada, dict):
        if "texto" in entrada:
            return [{"fecha": ahora, "que": entrada.get("que", ""), "valor": entrada.get("valor", ""),
                     "texto": entrada.get("texto", "")}]
        return [dict({"fecha": ahora}, **entrada)]
    if isinstance(entrada, str):
        return [{"fecha": ahora, "texto": linea} for linea in entrada.splitlines() if linea.strip()]
    if isinstance(entrada, (list, tuple)):
        filas = []
        for elemento in entrada:
            if isinstance(elemento, dict):
                filas.append(elemento)
            elif isinstance(elemento, str) and os.path.exists(elemento):
                try:
                    datos = os.stat(elemento)
                    filas.append({"archivo": os.path.basename(elemento), "ocupa": tamano_legible(datos.st_size),
                                  "modificado": datetime.datetime.fromtimestamp(datos.st_mtime).strftime("%Y-%m-%d %H:%M"),
                                  "carpeta": os.path.dirname(elemento)})
                except OSError:
                    filas.append({"archivo": elemento})
            else:
                filas.append({"valor": elemento})
        return filas
    return [{"fecha": ahora, "valor": entrada}]


def _texto_de(entrada, maximo=6):
    """Lo que llega, dicho en una frase (para los avisos y para hablar)."""
    if entrada is None:
        return ""
    if isinstance(entrada, dict):
        return str(entrada.get("aviso") or entrada.get("texto") or entrada)
    if isinstance(entrada, str):
        return entrada.strip().splitlines()[0][:300] if entrada.strip() else ""
    if isinstance(entrada, (list, tuple)) and entrada and all(_es_medida(e) for e in entrada):
        return "; ".join(str(e.get("aviso") or e.get("texto")) for e in entrada)
    if isinstance(entrada, (list, tuple)):
        if not entrada:
            return "No hay nada."
        nombres = []
        for elemento in entrada[:maximo]:
            if isinstance(elemento, str):
                nombres.append(os.path.basename(elemento) or elemento)
            elif isinstance(elemento, dict):
                nombres.append(" ".join(str(v) for v in list(elemento.values())[:2]))
            else:
                nombres.append(str(elemento))
        mas = " y %d más" % (len(entrada) - maximo) if len(entrada) > maximo else ""
        return "%d: %s%s" % (len(entrada), ", ".join(nombres), mas)
    return str(entrada)


def _si_no_toca(h, entrada):
    """Si lo anterior es una condición que no se cumple, en esta vuelta no se hace nada más."""
    if isinstance(entrada, dict) and entrada.get("cumple") is False:
        h.parar()
    if isinstance(entrada, (list, tuple)) and entrada and all(_es_medida(e) for e in entrada):
        if not any(e.get("cumple") for e in entrada) and any(e.get("cumple") is False for e in entrada):
            h.parar()
    elif isinstance(entrada, (list, tuple)) and not entrada:
        h.parar()


def _archivos_de(entrada):
    return [a for a in (entrada or []) if isinstance(a, str) and os.path.isfile(a)]


_DOCUMENTOS = (".pdf", ".docx", ".odt", ".ods", ".odp", ".pptx", ".xlsx", ".epub", ".rtf")


def _texto_del_archivo(h, archivo):
    """El texto de un archivo de texto o de un documento (PDF, Word, LibreOffice...); None si no tiene."""
    if os.path.splitext(archivo)[1].lower() in _DOCUMENTOS:
        try:
            return texto_de_documento(archivo)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
            h.decir("  No he podido leer %s: %s" % (os.path.basename(archivo), error))
            return None
    if not _es_texto(archivo):
        return None
    return h.leer(archivo)


def _es_texto(archivo):
    try:
        with open(archivo, "rb") as f:
            trozo = f.read(2048)
        return b"\0" not in trozo
    except OSError:
        return False


# ======================================================================
# Archivos: elegir
# ======================================================================
def seleccionar(h, aj, entrada):
    """Los archivos de la carpeta (o los que acaban de llegar), con los filtros pedidos."""
    if isinstance(entrada, dict) or (isinstance(entrada, list) and entrada and all(_es_medida(e) for e in entrada)):
        _si_no_toca(h, entrada)
    if aj.get("_nuevos") and h.nuevos is not None:
        lista = [a for a in h.nuevos if os.path.isfile(a)]
    else:
        lista = list(h.archivos(aj["carpeta"], aj.get("subcarpetas", False)))
    extensiones = tuple(extensiones_de(aj.get("extensiones") or []))
    nombre = str(aj.get("nombre") or "").strip()
    ahora = time.time()
    elegidos = []
    for archivo in lista:
        try:
            datos = os.stat(archivo)
        except OSError:
            continue
        base = os.path.basename(archivo)
        if extensiones and not base.lower().endswith(extensiones):
            continue
        if nombre:
            if any(c in nombre for c in "*?["):
                if not fnmatch.fnmatch(base.lower(), nombre.lower()):
                    continue
            elif llano(nombre) not in llano(base):
                continue
        if aj.get("mas_de_dias") and ahora - datos.st_mtime < float(aj.get("mas_de_dias")) * 86400:
            continue
        if aj.get("menos_de_dias") and ahora - datos.st_mtime > float(aj.get("menos_de_dias")) * 86400:
            continue
        if aj.get("mayor_que") and datos.st_size <= int(aj.get("mayor_que")):
            continue
        if aj.get("menor_que") and datos.st_size >= int(aj.get("menor_que")):
            continue
        if aj.get("_vacios") and datos.st_size != 0:
            continue
        elegidos.append(archivo)
    if not elegidos and not (aj.get("_nuevos") and h.nuevos is not None):
        h.decir("  No hay archivos así en %s." % ruta(aj["carpeta"]))
    return elegidos


def duplicados(h, aj, entrada):
    """Los archivos repetidos (mismo contenido): deja el más antiguo de cada grupo y devuelve las copias."""
    archivos = _archivos_de(entrada)
    por_tamano = {}
    for archivo in archivos:
        try:
            tamano = os.path.getsize(archivo)
        except OSError:
            continue
        if tamano > 0:
            por_tamano.setdefault(tamano, []).append(archivo)
    copias = []
    grupos = 0
    for mismos in por_tamano.values():
        if len(mismos) < 2:
            continue
        por_huella = {}
        for archivo in mismos:
            try:
                por_huella.setdefault(h.huella(archivo), []).append(archivo)
            except OSError:
                continue
        for iguales in por_huella.values():
            if len(iguales) > 1:
                grupos += 1
                iguales.sort(key=lambda a: (os.path.getmtime(a), len(a)))
                h.decir("  Iguales: %s (se queda) = %s" % (os.path.basename(iguales[0]),
                                                           ", ".join(os.path.basename(a) for a in iguales[1:])))
                copias.extend(iguales[1:])
    h.decir("  %d grupo(s) de archivos repetidos; %d copia(s) de más." % (grupos, len(copias)))
    return copias


def ordenar_archivos(h, aj, entrada):
    """Los archivos ordenados (por tamaño, fecha o nombre) y, si se ha dicho, solo los primeros."""
    archivos = _archivos_de(entrada)
    por = aj.get("_por", "tamano")
    if por == "fecha":
        archivos.sort(key=os.path.getmtime, reverse=not aj.get("_al_reves"))
    elif por == "nombre":
        archivos.sort(key=lambda a: llano(os.path.basename(a)), reverse=bool(aj.get("_al_reves")))
    else:
        archivos.sort(key=os.path.getsize, reverse=not aj.get("_al_reves"))
    cuantos = int(aj.get("cuantos") or 0)
    return archivos[:cuantos] if cuantos else archivos


def carpetas_vacias(h, aj, entrada):
    """Las carpetas que no tienen nada dentro."""
    vacias = []
    for actual, carpetas, archivos in os.walk(ruta(aj["carpeta"]), topdown=False):
        if not carpetas and not archivos and os.path.abspath(actual) != ruta(aj["carpeta"]):
            vacias.append(actual)
    return vacias


def contar_archivos(h, aj, entrada):
    """Cuántos archivos hay (con la condición, si se ha pedido)."""
    cuantos = len(entrada or [])
    texto = "Hay %d archivo%s" % (cuantos, "" if cuantos == 1 else "s")
    return _medida("archivos", cuantos, texto, aj.get("umbral"), aj.get("_sentido"), "")


def tamano_carpeta(h, aj, entrada):
    """Lo que ocupa una carpeta (con todo lo que tiene dentro)."""
    total = 0
    for actual, _, archivos in os.walk(ruta(aj["carpeta"])):
        for nombre in archivos:
            try:
                total += os.path.getsize(os.path.join(actual, nombre))
            except OSError:
                pass
    texto = "La carpeta %s ocupa %s" % (os.path.basename(ruta(aj["carpeta"])) or ruta(aj["carpeta"]), tamano_legible(total))
    umbral = aj.get("umbral")
    cumple = None if not umbral or not aj.get("_sentido") else (total > umbral if aj.get("_sentido") != "menos" else total < umbral)
    aviso = "%s (más de %s)" % (texto, tamano_legible(umbral)) if cumple else texto
    return {"que": "tamaño", "valor": total, "texto": texto, "cumple": cumple, "aviso": aviso}


# ======================================================================
# Archivos: hacer cosas con ellos
# ======================================================================
def mover(h, aj, entrada):
    """Mueve los archivos a la carpeta de destino (sin pisar ninguno)."""
    _si_no_toca(h, entrada)
    return [h.mover(archivo, ruta(aj["destino"])) for archivo in _archivos_de(entrada)]


def copiar(h, aj, entrada):
    """Copia los archivos a la carpeta de destino (sin pisar ninguno)."""
    _si_no_toca(h, entrada)
    return [h.copiar(archivo, ruta(aj["destino"])) for archivo in _archivos_de(entrada)]


def borrar(h, aj, entrada):
    """Manda los archivos (o carpetas) a la papelera; o los borra para siempre, si se pidió."""
    _si_no_toca(h, entrada)
    lista = [a for a in (entrada or []) if isinstance(a, str) and os.path.exists(a)]
    if aj.get("_definitivo"):
        if not h.confirmar("¿Borro para siempre %d elemento(s)? No se podrán recuperar." % len(lista)):
            return []
    for elemento in lista:
        h.borrar(elemento, definitivo=bool(aj.get("_definitivo")))
    return lista


def renombrar(h, aj, entrada):
    """Cambia el nombre de los archivos: con la fecha, numerados, en minúsculas, sin espacios..."""
    _si_no_toca(h, entrada)
    forma = aj.get("_forma", "fecha")
    nuevos = []
    for numero, archivo in enumerate(sorted(_archivos_de(entrada)), 1):
        base, extension = os.path.splitext(os.path.basename(archivo))
        if forma == "fecha":
            fecha = datetime.datetime.fromtimestamp(os.path.getmtime(archivo)).strftime("%Y-%m-%d")
            nuevo = base if base.startswith(fecha) else "%s %s" % (fecha, base)
        elif forma == "numerar":
            nuevo = "%s%03d" % (aj.get("texto") or "", numero) if aj.get("texto") else "%03d %s" % (numero, base)
        elif forma == "minusculas":
            nuevo, extension = base.lower(), extension.lower()
        elif forma == "mayusculas":
            nuevo = base.upper()
        elif forma == "sin_espacios":
            nuevo = re.sub(r"\s+", "_", base.strip())
        elif forma == "sin_tildes":
            nuevo = llano(base) if base == base.lower() else "".join(
                c if not llano(c) else (llano(c).upper() if c.isupper() else llano(c)) for c in base)
        elif forma == "prefijo":
            nuevo = base if base.startswith(aj.get("texto") or "") else (aj.get("texto") or "") + base
        elif forma == "sufijo":
            nuevo = base if base.endswith(aj.get("texto") or "") else base + (aj.get("texto") or "")
        elif forma == "reemplazar":
            nuevo = base.replace(aj.get("texto") or "", aj.get("por") or "") if aj.get("texto") else base
        else:
            nuevo = base
        nuevos.append(h.renombrar(archivo, nuevo + extension))
    return nuevos


def organizar(h, aj, entrada):
    """Pone cada archivo en una carpeta según su tipo (Imágenes, Documentos...), su fecha o su extensión."""
    _si_no_toca(h, entrada)
    por = aj.get("_por", "tipo")
    colocados = []
    for archivo in _archivos_de(entrada):
        base = ruta(aj.get("destino") or os.path.dirname(archivo))
        if por == "fecha":
            fecha = datetime.datetime.fromtimestamp(os.path.getmtime(archivo))
            carpeta = os.path.join(base, fecha.strftime("%Y"), fecha.strftime("%m"))
        elif por == "extension":
            carpeta = os.path.join(base, (os.path.splitext(archivo)[1][1:] or "sin extensión").upper())
        elif por == "tamano":
            tamano = os.path.getsize(archivo)
            grupo = "Pequeños (menos de 1 MB)" if tamano < 1024 ** 2 else (
                "Medianos (1 MB a 100 MB)" if tamano < 100 * 1024 ** 2 else "Grandes (más de 100 MB)")
            carpeta = os.path.join(base, grupo)
        elif por == "nombre":
            letra = llano(os.path.basename(archivo))[:1].upper()
            carpeta = os.path.join(base, letra if letra.isalpha() else "0-9")
        else:
            carpeta = os.path.join(base, tipo_de(archivo))
        if os.path.abspath(os.path.dirname(archivo)) == os.path.abspath(carpeta):
            continue
        colocados.append(h.mover(archivo, carpeta))
    if not colocados:
        h.decir("  Todo estaba ya en su sitio.")
    return colocados


def comprimir(h, aj, entrada):
    """Mete los archivos en un .zip (con la fecha en el nombre, para no pisar los anteriores)."""
    _si_no_toca(h, entrada)
    archivos = _archivos_de(entrada)
    nombre = (aj.get("zip") or "archivos_{fecha}.zip").replace("{fecha}", _hoy("%Y-%m-%d_%H%M"))
    if not nombre.lower().endswith(".zip"):
        nombre += ".zip"
    destino = h._libre(_junto_a_la_herramienta(h, os.path.join(aj.get("destino") or "", nombre)))
    if h.simulacro:
        h.contar("(simulacro) Metería %d archivo(s) en %s" % (len(archivos), destino))
        return [destino]
    os.makedirs(os.path.dirname(destino) or ".", exist_ok=True)
    comun = os.path.commonpath([os.path.dirname(a) for a in archivos]) if archivos else ""
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zz:
        for archivo in archivos:
            zz.write(archivo, os.path.relpath(archivo, comun) if comun else os.path.basename(archivo))
    h.contar("Comprimido: %d archivo(s) en %s (%s)" % (len(archivos), destino, tamano_legible(os.path.getsize(destino))))
    return [destino]


def descomprimir(h, aj, entrada):
    """Saca lo que hay dentro de los .zip, .tar, .tar.gz... (cada uno en su carpeta)."""
    _si_no_toca(h, entrada)
    sacados = []
    for archivo in _archivos_de(entrada):
        nombre = os.path.basename(archivo)
        base = re.sub(r"(\.tar)?\.(zip|tar|gz|tgz|bz2|xz)$", "", nombre, flags=re.IGNORECASE)
        carpeta = h._libre(os.path.join(ruta(aj.get("destino") or os.path.dirname(archivo)), base))
        if h.simulacro:
            h.contar("(simulacro) Sacaría %s en %s" % (nombre, carpeta))
            continue
        try:
            shutil.unpack_archive(archivo, carpeta)
        except (shutil.ReadError, ValueError, OSError) as error:
            h.decir("  No he podido abrir %s: %s" % (nombre, error))
            continue
        h.contar("Descomprimido: %s -> %s" % (nombre, carpeta))
        sacados.append(carpeta)
    return sacados


def copia_de_seguridad(h, aj, entrada):
    """Copia una carpeta entera (en un .zip con la fecha) y deja solo las últimas copias."""
    origen = ruta(aj["origen"])
    destino = ruta(aj["destino"])
    if not os.path.isdir(origen):
        raise FileNotFoundError("No existe la carpeta %s" % origen)
    if os.path.abspath(destino).startswith(os.path.abspath(origen) + os.sep):
        raise ValueError("Las copias no pueden guardarse dentro de la carpeta que se copia.")
    nombre = "%s_%s" % (os.path.basename(origen.rstrip("/\\")) or "copia", _hoy("%Y-%m-%d_%H%M"))
    if h.simulacro:
        h.contar("(simulacro) Copiaría %s en %s" % (origen, os.path.join(destino, nombre)))
        return []
    os.makedirs(destino, exist_ok=True)
    if aj.get("comprimida", True):
        hecho = shutil.make_archive(os.path.join(destino, nombre), "zip", origen)
    else:
        hecho = os.path.join(destino, nombre)
        shutil.copytree(origen, hecho)
    h.contar("Copia de seguridad: %s" % hecho)
    guardar = int(aj.get("cuantas") or 0)
    if guardar:
        prefijo = os.path.basename(origen.rstrip("/\\")) + "_"
        anteriores = sorted(n for n in os.listdir(destino) if n.startswith(prefijo))
        for viejo in anteriores[:-guardar]:
            completo = os.path.join(destino, viejo)
            if os.path.isdir(completo):
                shutil.rmtree(completo)
            else:
                os.remove(completo)
            h.contar("Quitada la copia vieja %s" % viejo)
    return [hecho]


def sincronizar(h, aj, entrada):
    """Deja en el destino lo mismo que en el origen: copia lo nuevo y lo que ha cambiado."""
    origen, destino = ruta(aj["origen"]), ruta(aj["destino"])
    if not os.path.isdir(origen):
        raise FileNotFoundError("No existe la carpeta %s" % origen)
    copiados = []
    for actual, carpetas, archivos in os.walk(origen):
        carpetas[:] = [c for c in carpetas if not c.startswith(".")]
        relativa = os.path.relpath(actual, origen)
        for nombre in archivos:
            desde = os.path.join(actual, nombre)
            hasta = os.path.normpath(os.path.join(destino, relativa, nombre))
            try:
                a, b = os.stat(desde), os.stat(hasta) if os.path.exists(hasta) else None
            except OSError:
                continue
            if b is not None and a.st_size == b.st_size and int(a.st_mtime) <= int(b.st_mtime):
                continue
            if h.simulacro:
                h.contar("(simulacro) Copiaría %s" % os.path.join(relativa, nombre))
            else:
                os.makedirs(os.path.dirname(hasta), exist_ok=True)
                shutil.copy2(desde, hasta)
                h.contar("Al día: %s" % os.path.normpath(os.path.join(relativa, nombre)))
            copiados.append(hasta)
    if aj.get("_borrar_sobrantes"):
        for actual, _, archivos in os.walk(destino):
            relativa = os.path.relpath(actual, destino)
            for nombre in archivos:
                if not os.path.exists(os.path.join(origen, relativa, nombre)):
                    h.borrar(os.path.join(actual, nombre))
    if not copiados:
        h.decir("  Ya estaba todo igual.")
    return copiados


def convertir(h, aj, entrada):
    """Convierte archivos de un formato a otro: CSV ↔ JSON, CSV → HTML, a UTF-8, documentos a texto; y fotos,
    música, vídeos y documentos de oficina con los programas que haya en el ordenador (ImageMagick, ffmpeg, LibreOffice)."""
    _si_no_toca(h, entrada)
    a = aj.get("_a", "json")
    hechos = []
    con_programa = a in FORMATOS_DE_IMAGEN + FORMATOS_DE_AUDIO + FORMATOS_DE_VIDEO + FORMATOS_DE_OFICINA
    for archivo in _archivos_de(entrada):
        base, extension = os.path.splitext(archivo)
        extension = extension.lower()
        if extension.lstrip(".") == a or (a == "jpg" and extension == ".jpeg"):
            continue  # ya está en ese formato
        destino = h._libre(base + "." + a) if a != "utf8" else archivo
        if con_programa or (a == "txt" and extension in _DOCUMENTOS):
            if h.simulacro:
                h.contar("(simulacro) Convertiría %s a %s" % (os.path.basename(archivo), a.upper()))
                continue
            if a == "txt":
                texto = _texto_del_archivo(h, archivo)
                if texto is None:
                    continue
                h.escribir(destino, texto)
                problema = ""
            else:
                problema = convertir_con_programa(archivo, destino)
            if problema:
                h.decir("  No he podido convertir %s: %s" % (os.path.basename(archivo), problema))
                continue
            h.contar("Convertido: %s -> %s" % (os.path.basename(archivo), os.path.basename(destino)))
            hechos.append(destino)
            continue
        try:
            if extension in (".csv", ".tsv") and a == "json":
                datos = leer_tabla(archivo)
                texto = json.dumps(datos, ensure_ascii=False, indent=2)
            elif extension == ".json" and a == "csv":
                with open(archivo, encoding="utf-8") as f:
                    datos = json.load(f)
                if isinstance(datos, dict):
                    datos = next((v for v in datos.values() if isinstance(v, list)), [datos])
                columnas = list(dict.fromkeys(c for fila in datos if isinstance(fila, dict) for c in fila))
                from io import StringIO
                salida = StringIO()
                escritor = csv.DictWriter(salida, fieldnames=columnas)
                escritor.writeheader()
                escritor.writerows([fila for fila in datos if isinstance(fila, dict)])
                texto = salida.getvalue()
            elif extension in (".csv", ".tsv") and a == "html":
                filas = leer_tabla(archivo)
                columnas = list(filas[0].keys()) if filas else []
                import html as _html
                celdas = "".join("<tr>%s</tr>\n" % "".join("<td>%s</td>" % _html.escape(str(f.get(c, ""))) for c in columnas)
                                 for f in filas)
                texto = ("<!DOCTYPE html>\n<meta charset='utf-8'>\n<title>%s</title>\n<table border='1'>\n<tr>%s</tr>\n%s</table>\n"
                         % (os.path.basename(base), "".join("<th>%s</th>" % _html.escape(c) for c in columnas), celdas))
            elif a == "utf8":
                texto = h.leer(archivo)
            elif a == "txt" and extension in (".html", ".htm"):
                texto = leer_html(h.leer(archivo))["texto"]
            else:
                h.decir("  No sé convertir %s a %s." % (os.path.basename(archivo), a))
                continue
        except (OSError, ValueError) as error:
            h.decir("  No he podido convertir %s: %s" % (os.path.basename(archivo), error))
            continue
        if h.simulacro:
            h.contar("(simulacro) Convertiría %s -> %s" % (os.path.basename(archivo), os.path.basename(destino)))
            continue
        h.escribir(destino, texto)
        h.contar("Convertido: %s -> %s" % (os.path.basename(archivo), os.path.basename(destino)))
        hechos.append(destino)
    return hechos


def unir(h, aj, entrada):
    """Junta los archivos de texto (o los CSV, con una sola cabecera) en uno."""
    _si_no_toca(h, entrada)
    archivos = sorted(_archivos_de(entrada))
    destino = _junto_a_la_herramienta(h, (aj.get("archivo") or "unidos_{fecha}.txt").replace("{fecha}", _hoy()))
    partes = []
    cabecera = None
    for archivo in archivos:
        if os.path.abspath(archivo) == os.path.abspath(destino) or not _es_texto(archivo):
            continue
        texto = h.leer(archivo)
        if destino.lower().endswith(".csv") and archivo.lower().endswith(".csv"):
            lineas = texto.splitlines()
            if lineas and cabecera is None:
                cabecera = lineas[0]
                partes.append(cabecera)
            partes.extend(l for l in lineas[1:] if l.strip())
        else:
            partes.append("===== %s =====\n%s" % (os.path.basename(archivo), texto.rstrip()))
    if h.simulacro:
        h.contar("(simulacro) Juntaría %d archivo(s) en %s" % (len(archivos), destino))
        return []
    h.escribir(destino, "\n".join(partes) + "\n")
    h.contar("Unidos %d archivo(s) en %s" % (len(archivos), destino))
    return [destino]


def reemplazar(h, aj, entrada):
    """Cambia un texto por otro dentro de los archivos."""
    _si_no_toca(h, entrada)
    buscar, poner = aj.get("buscar") or "", aj.get("poner") or ""
    if not buscar:
        raise ValueError("No se ha dicho qué texto cambiar.")
    tocados = [a for a in _archivos_de(entrada) if _es_texto(a) and buscar in h.leer(a)]
    if not tocados:
        h.decir("  «%s» no aparece en ningún archivo." % buscar)
        return []
    if not h.confirmar("¿Cambio «%s» por «%s» en %d archivo(s)?" % (buscar, poner, len(tocados))):
        return []
    for archivo in tocados:
        texto = h.leer(archivo)
        veces = texto.count(buscar)
        if h.simulacro:
            h.contar("(simulacro) Cambiaría %d vez/veces en %s" % (veces, os.path.basename(archivo)))
            continue
        h.escribir(archivo, texto.replace(buscar, poner))
        h.contar("Cambiado %d vez/veces en %s" % (veces, os.path.basename(archivo)))
    return tocados


def buscar_texto(h, aj, entrada):
    """Las líneas de los archivos donde aparece el texto: [{"archivo", "línea", "texto"}]."""
    buscado = str(aj.get("texto") or "")
    if not buscado:
        raise ValueError("No se ha dicho qué texto buscar.")
    patron = re.compile(re.escape(buscado), 0 if aj.get("_mayusculas") else re.IGNORECASE)
    encontrados = []
    for archivo in _archivos_de(entrada):
        texto = _texto_del_archivo(h, archivo)
        if texto is None:
            continue
        for numero, linea in enumerate(texto.splitlines(), 1):
            if patron.search(linea):
                encontrados.append({"archivo": os.path.basename(archivo), "línea": numero, "texto": linea.strip()[:120]})
    return encontrados


def contar_texto(h, aj, entrada):
    """Líneas, palabras y letras de cada archivo de texto."""
    filas = []
    for archivo in _archivos_de(entrada):
        texto = _texto_del_archivo(h, archivo)
        if texto is None:
            continue
        filas.append({"archivo": os.path.basename(archivo), "líneas": len(texto.splitlines()),
                      "palabras": len(texto.split()), "letras": len(texto)})
    if len(filas) > 1:
        filas.append({"archivo": "TOTAL", "líneas": sum(f["líneas"] for f in filas),
                      "palabras": sum(f["palabras"] for f in filas), "letras": sum(f["letras"] for f in filas)})
    return filas


def huellas(h, aj, entrada):
    """La huella (SHA-256) de cada archivo, para comprobar que no ha cambiado."""
    return [{"archivo": os.path.basename(a), "sha256": h.huella(a)} for a in _archivos_de(entrada)]


def extraer(h, aj, entrada):
    """Saca de los archivos (o del texto que llega) los correos, las webs, las IP, los teléfonos..."""
    que = aj.get("_que", "emails")
    patron = re.compile(PATRONES.get(que, PATRONES["emails"]), re.IGNORECASE)
    vistos = {}
    textos = [(None, entrada)] if isinstance(entrada, str) else [(a, _texto_del_archivo(h, a)) for a in _archivos_de(entrada)]
    for archivo, texto in textos:
        for encontrado in patron.findall(texto or ""):
            encontrado = encontrado.strip().rstrip(".,;")
            if que == "ips" and any(int(p) > 255 for p in encontrado.split(".")):
                continue
            vistos.setdefault(encontrado, os.path.basename(archivo) if archivo else "")
    return [{"encontrado": e, "archivo": a} if a else {"encontrado": e} for e, a in vistos.items()]


def seguir_archivo(h, aj, entrada):
    """Las líneas nuevas de un archivo (por ejemplo, un registro) desde la última vez."""
    archivo = ruta(aj["archivo"])
    posiciones = h.estado.setdefault("posiciones", {})
    try:
        tamano = os.path.getsize(archivo)
    except OSError:
        raise FileNotFoundError("No existe el archivo %s" % archivo)
    desde = posiciones.get(archivo)
    if desde is None:
        posiciones[archivo] = tamano  # la primera vez solo se apunta dónde acaba
        h.decir("  Empiezo a leer %s desde aquí." % os.path.basename(archivo))
        return []
    if tamano < desde:
        desde = 0  # el archivo se ha vaciado o es otro: desde el principio
    with open(archivo, "rb") as f:
        f.seek(desde)
        nuevo = f.read()
    posiciones[archivo] = desde + len(nuevo)
    return [l for l in nuevo.decode("utf-8", "replace").splitlines() if l.strip()]


def filtrar_lineas(h, aj, entrada):
    """Solo las líneas (o filas) donde aparece el texto."""
    buscado = llano(aj.get("texto") or "")
    salida = []
    for elemento in entrada or []:
        texto = elemento if isinstance(elemento, str) else " ".join(str(v) for v in elemento.values()) \
            if isinstance(elemento, dict) else str(elemento)
        if buscado in llano(texto):
            salida.append(elemento)
    return salida


def lineas(h, aj, entrada):
    """Ordena las líneas, quita las repetidas, las da la vuelta... (en un archivo nuevo junto al original)."""
    _si_no_toca(h, entrada)
    forma = aj.get("_forma", "ordenar")
    hechos = []
    for archivo in _archivos_de(entrada):
        if not _es_texto(archivo):
            continue
        todas = h.leer(archivo).splitlines()
        if forma == "unicas":
            nuevas = list(dict.fromkeys(todas))
        elif forma == "invertir":
            nuevas = todas[::-1]
        elif forma == "mayusculas":
            nuevas = [l.upper() for l in todas]
        elif forma == "minusculas":
            nuevas = [l.lower() for l in todas]
        elif forma == "sin_vacias":
            nuevas = [l for l in todas if l.strip()]
        else:
            nuevas = sorted(todas, key=llano)
        base, extension = os.path.splitext(archivo)
        destino = h._libre("%s_%s%s" % (base, {"unicas": "sin_repetidas", "invertir": "al_reves",
                                              "sin_vacias": "sin_vacias"}.get(forma, forma), extension))
        h.escribir(destino, "\n".join(nuevas) + "\n")
        h.contar("%s: %d líneas -> %s" % (os.path.basename(archivo), len(nuevas), os.path.basename(destino)))
        hechos.append(destino)
    return hechos


def resumen_csv(h, aj, entrada):
    """Para cada columna con números de los CSV: cuántos, suma, media, mínimo y máximo."""
    filas = []
    for archivo in _archivos_de(entrada):
        try:
            tabla = leer_tabla(archivo)
        except (OSError, csv.Error) as error:
            h.decir("  No he podido leer %s: %s" % (os.path.basename(archivo), error))
            continue
        columnas = [aj.get("columna")] if aj.get("columna") else (list(tabla[0].keys()) if tabla else [])
        for columna in columnas:
            numeros = [n for n in (numero_de(f.get(columna, "")) for f in tabla) if n is not None]
            if not numeros:
                continue
            filas.append({"archivo": os.path.basename(archivo), "columna": columna, "cuántos": len(numeros),
                          "suma": round(sum(numeros), 2), "media": round(sum(numeros) / len(numeros), 2),
                          "mínimo": min(numeros), "máximo": max(numeros)})
    return filas


# ======================================================================
# El ordenador
# ======================================================================
def cpu(h, aj, entrada):
    """El uso del procesador."""
    valor = cpu_uso()
    if valor is None:
        return _medida("procesador", None, "No puedo saber el uso del procesador en este ordenador.")
    return _medida("procesador", valor, "El procesador está al %s %%" % numero(valor), aj.get("umbral"), aj.get("_sentido"), "%")


def memoria(h, aj, entrada):
    """La memoria RAM que se está usando."""
    datos = memoria_uso()
    if datos is None:
        return _medida("memoria", None, "No puedo saber la memoria de este ordenador.")
    texto = "Memoria usada: %s %% (%s de %s; libres %s)" % (numero(datos["porcentaje"]), tamano_legible(datos["usada"]),
                                                          tamano_legible(datos["total"]), tamano_legible(datos["libre"]))
    return _medida("memoria", datos["porcentaje"], texto, aj.get("umbral"), aj.get("_sentido"), "%")


def disco(h, aj, entrada):
    """Lo lleno que está el disco."""
    carpeta = ruta(aj.get("carpeta") or os.path.expanduser("~"))
    datos = disco_uso(carpeta)
    texto = "Disco al %s %% (libres %s de %s)" % (numero(datos["porcentaje"]), tamano_legible(datos["libre"]),
                                                tamano_legible(datos["total"]))
    return _medida("disco", datos["porcentaje"], texto, aj.get("umbral"), aj.get("_sentido"), "%")


def bateria_(h, aj, entrada):
    """La carga de la batería."""
    datos = bateria()
    if datos is None:
        return _medida("batería", None, "Este ordenador no tiene batería (o no puedo leerla).")
    texto = "Batería al %s %% (%s)" % (numero(datos["porcentaje"]), "cargando" if datos["cargando"] else "sin cargar")
    medida = _medida("batería", datos["porcentaje"], texto, aj.get("umbral"), aj.get("_sentido"), "%")
    if medida["cumple"] and aj.get("_sentido") == "menos" and datos["cargando"]:
        medida["cumple"] = False  # si ya se está cargando, no hace falta avisar
    return medida


def temperatura_(h, aj, entrada):
    """La temperatura del ordenador."""
    valor = temperatura()
    if valor is None:
        return _medida("temperatura", None, "No puedo leer la temperatura en este ordenador.")
    return _medida("temperatura", valor, "Temperatura: %s °C" % numero(valor), aj.get("umbral"), aj.get("_sentido"), " °C")


def encendido(h, aj, entrada):
    """El tiempo que lleva encendido el ordenador."""
    segundos = tiempo_encendido()
    if segundos is None:
        return _medida("encendido", None, "No puedo saber cuánto lleva encendido.")
    horas = segundos / 3600.0
    return _medida("encendido", round(horas, 1), "Lleva encendido %s" % duracion(segundos), aj.get("umbral"),
                   aj.get("_sentido"), " horas")


def info_sistema(h, aj, entrada):
    """Lo principal del ordenador: sistema, nombre, procesadores, memoria, disco, IP."""
    import platform
    filas = [{"qué": "Sistema", "valor": "%s %s" % (platform.system(), platform.release())},
             {"qué": "Nombre del equipo", "valor": platform.node()},
             {"qué": "Procesadores", "valor": os.cpu_count()},
             {"qué": "Python", "valor": platform.python_version()},
             {"qué": "IP en la red", "valor": ip_local()}]
    datos = memoria_uso()
    if datos:
        filas.append({"qué": "Memoria", "valor": "%s (usada al %s %%)" % (tamano_legible(datos["total"]), numero(datos["porcentaje"]))})
    disco_ = disco_uso(os.path.expanduser("~"))
    filas.append({"qué": "Disco", "valor": "%s libres de %s" % (tamano_legible(disco_["libre"]), tamano_legible(disco_["total"]))})
    return filas


def procesos_(h, aj, entrada):
    """Los programas que más memoria (o procesador) gastan."""
    lista = procesos()
    por = aj.get("_por", "memoria")
    lista.sort(key=lambda p: (p.get(por) or 0), reverse=True)
    cuantos = int(aj.get("cuantos") or 10)
    return [{"programa": p["nombre"], "pid": p["pid"], "memoria": tamano_legible(p["memoria"]),
             "procesador": "%s %%" % numero(p["cpu"]) if p["cpu"] is not None else "-"} for p in lista[:cuantos]]


def programa_abierto(h, aj, entrada):
    """¿Está abierto el programa? (cumple si está abierto o, si se pidió, si está cerrado)."""
    abiertos = proceso_abierto(aj["programa"])
    esta = bool(abiertos)
    texto = "%s %s" % (aj["programa"], "está abierto" if esta else "no está abierto")
    cumple = (not esta) if aj.get("_sentido") == "cerrado" else esta if aj.get("_sentido") == "abierto" else None
    return {"que": "programa", "valor": esta, "texto": texto, "cumple": cumple, "aviso": texto}


def cerrar_programa(h, aj, entrada):
    """Cierra un programa (todas sus ventanas)."""
    _si_no_toca(h, entrada)
    abiertos = proceso_abierto(aj["programa"])
    if not abiertos:
        h.decir("  %s no está abierto." % aj["programa"])
        return []
    if not h.confirmar("¿Cierro %s (%d proceso/s)? Se puede perder lo que no esté guardado." % (aj["programa"], len(abiertos))):
        return []
    cerrados = []
    for proceso in abiertos:
        if h.simulacro:
            h.contar("(simulacro) Cerraría %s (pid %s)" % (proceso["nombre"], proceso["pid"]))
        elif cerrar_proceso(proceso):
            h.contar("Cerrado %s (pid %s)" % (proceso["nombre"], proceso["pid"]))
            cerrados.append(proceso["nombre"])
    return cerrados


def abrir(h, aj, entrada):
    """Abre una web, un archivo, una carpeta o un programa."""
    _si_no_toca(h, entrada)
    if h.simulacro:
        h.contar("(simulacro) Abriría %s" % aj["que"])
        return entrada
    if abrir_algo(aj["que"]):
        h.contar("Abierto: %s" % aj["que"])
    else:
        h.decir("  No he podido abrir %s." % aj["que"])
    return entrada


def apagar(h, aj, entrada):
    """Apaga, reinicia, suspende o bloquea el ordenador (preguntando antes)."""
    _si_no_toca(h, entrada)
    como = aj.get("_como", "apagar")
    ordenes = {
        "apagar": {"nt": ["shutdown", "/s", "/t", "60"], "darwin": ["osascript", "-e", 'tell app "System Events" to shut down'],
                   "otro": ["systemctl", "poweroff"]},
        "reiniciar": {"nt": ["shutdown", "/r", "/t", "60"], "darwin": ["osascript", "-e", 'tell app "System Events" to restart'],
                      "otro": ["systemctl", "reboot"]},
        "suspender": {"nt": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], "darwin": ["pmset", "sleepnow"],
                      "otro": ["systemctl", "suspend"]},
        "bloquear": {"nt": ["rundll32.exe", "user32.dll,LockWorkStation"],
                     "darwin": ["pmset", "displaysleepnow"], "otro": ["loginctl", "lock-session"]},
    }[como]
    orden = ordenes["nt"] if os.name == "nt" else ordenes["darwin"] if sys.platform == "darwin" else ordenes["otro"]
    if not h.confirmar("¿Seguro que quieres %s el ordenador ahora?" % como):
        return entrada
    if h.simulacro:
        h.contar("(simulacro) Ahora haría: %s el ordenador" % como)
        return entrada
    h.contar("Voy a %s el ordenador." % como)
    subprocess.call(orden)
    return entrada


def vaciar_papelera(h, aj, entrada):
    """Vacía la papelera (preguntando antes)."""
    carpetas = []
    casa = os.path.expanduser("~")
    if sys.platform.startswith("linux"):
        base = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(casa, ".local", "share"), "Trash")
        carpetas = [os.path.join(base, "files"), os.path.join(base, "info")]
    elif sys.platform == "darwin":
        carpetas = [os.path.join(casa, ".Trash")]
    elementos = [os.path.join(c, n) for c in carpetas if os.path.isdir(c) for n in os.listdir(c)]
    if os.name == "nt":
        if h.confirmar("¿Vacío la papelera? No se podrá recuperar lo que hay."):
            subprocess.call(["powershell", "-NoProfile", "-Command", "Clear-RecycleBin -Force"])
            h.contar("Papelera vaciada.")
        return []
    if not elementos:
        h.decir("  La papelera ya está vacía.")
        return []
    if not h.confirmar("¿Vacío la papelera (%d elementos)? No se podrá recuperar." % len(elementos)):
        return []
    for elemento in elementos:
        h.borrar(elemento, definitivo=True)
    return elementos


def ejecutar(h, aj, entrada):
    """Ejecuta una orden del sistema y enseña lo que escribe."""
    _si_no_toca(h, entrada)
    if h.simulacro:
        h.contar("(simulacro) Ejecutaría: %s" % aj["orden"])
        return ""
    resultado = subprocess.run(aj["orden"], shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               universal_newlines=True, errors="replace")
    h.contar("Ejecutado: %s (terminó con %d)" % (aj["orden"], resultado.returncode))
    return resultado.stdout


# ======================================================================
# La red
# ======================================================================
def web_funciona(h, aj, entrada):
    """¿Funciona la web? (cumple si NO funciona, para avisar cuando se cae)."""
    codigo, _, ms = leer_web(aj["url"], float(aj.get("espera") or 20))
    funciona = codigo is not None and codigo < 400
    if funciona:
        texto = "%s funciona (responde en %d ms)" % (aj["url"], ms)
    elif codigo is None:
        texto = "%s NO funciona: no se puede conectar" % aj["url"]
    else:
        texto = "%s NO funciona: da error %d" % (aj["url"], codigo)
    cumple = (not funciona) if aj.get("_sentido", "caida") == "caida" else funciona
    return {"que": "web", "valor": funciona, "texto": texto, "cumple": cumple, "aviso": texto}


def hacer_ping(h, aj, entrada):
    """¿Responde el ordenador (o el router, o la web)? Y en cuánto tiempo."""
    host = str(aj["host"]).strip()
    nombre = host
    if llano(host) in ("router", "el router", "puerta de enlace", "modem", "el modem"):
        host = puerta_de_enlace()
        if not host:
            raise RuntimeError("No sé cuál es la IP del router: ponla en los ajustes (por ejemplo 192.168.1.1)")
        nombre = "El router (%s)" % host
    responde, ms = ping(host)
    texto = "%s responde en %s ms" % (nombre, numero(ms)) if responde and ms is not None else (
        "%s responde" % nombre if responde else "%s NO responde" % nombre)
    if aj.get("umbral") and responde and ms is not None:
        return _medida("ping", ms, texto, aj.get("umbral"), "mas", " ms")
    cumple = (not responde) if aj.get("_sentido", "caida") == "caida" else responde
    return {"que": "ping", "valor": ms if responde else None, "texto": texto, "cumple": cumple, "aviso": texto}


def puertos(h, aj, entrada):
    """Los puertos abiertos de un ordenador (el tuyo, si no se dice otro)."""
    host = aj.get("host") or "127.0.0.1"
    lista = aj.get("puertos") or [21, 22, 23, 25, 53, 80, 110, 139, 143, 443, 445, 993, 995, 1433, 1883, 3306,
                                  3389, 5432, 5900, 6379, 8000, 8080, 8443, 9000, 27017]
    abiertos = escanear_puertos(host, lista)
    return [{"puerto": p, "para": SERVICIOS.get(p, "")} for p in abiertos]


def dispositivos(h, aj, entrada):
    """Los aparatos conectados a tu red (móviles, ordenadores, televisores...)."""
    return dispositivos_de_la_red()


def descargar(h, aj, entrada):
    """Descarga un archivo de internet en la carpeta."""
    _si_no_toca(h, entrada)
    carpeta = ruta(aj.get("carpeta") or "descargas")
    nombre = ""
    if aj.get("_con_fecha"):
        url_base = os.path.basename(aj["url"].split("?")[0]) or "descarga"
        base, extension = os.path.splitext(url_base)
        nombre = "%s_%s%s" % (base, _hoy("%Y-%m-%d_%H%M"), extension)
    if h.simulacro:
        h.contar("(simulacro) Descargaría %s en %s" % (aj["url"], carpeta))
        return []
    destino = bajar_archivo(aj["url"], carpeta, nombre)
    h.contar("Descargado: %s (%s)" % (destino, tamano_legible(os.path.getsize(destino))))
    return [destino]


def cambios_web(h, aj, entrada):
    """¿Ha cambiado la página desde la última vez? Dice qué ha cambiado."""
    codigo, html_, _ = leer_web(aj["url"])
    if codigo is None or codigo >= 400:
        raise RuntimeError("No he podido leer %s (%s)" % (aj["url"], codigo or "sin conexión"))
    texto = leer_html(html_, aj["url"])["texto"]
    paginas = h.estado.setdefault("paginas", {})
    antes = paginas.get(aj["url"])
    paginas[aj["url"]] = texto
    if antes is None:
        h.decir("  Apuntado cómo está ahora %s; avisaré cuando cambie." % aj["url"])
        return {"que": "web", "valor": False, "texto": "Primera vez", "cumple": False, "aviso": ""}
    if antes == texto:
        return {"que": "web", "valor": False, "texto": "%s no ha cambiado" % aj["url"], "cumple": False, "aviso": ""}
    cambios = resumen_de_cambios(antes, texto)
    for linea in cambios:
        h.decir("    " + linea[:150])
    return {"que": "web", "valor": True, "texto": "%s ha cambiado (%d cambio/s)" % (aj["url"], len(cambios)),
            "cumple": True, "aviso": "%s ha cambiado" % aj["url"]}


def web_contiene(h, aj, entrada):
    """¿Aparece el texto en la página? (cumple si aparece o, si se pidió, si desaparece)."""
    codigo, html_, _ = leer_web(aj["url"])
    if codigo is None or codigo >= 400:
        raise RuntimeError("No he podido leer %s (%s)" % (aj["url"], codigo or "sin conexión"))
    texto = leer_html(html_, aj["url"])["texto"]
    esta = llano(aj["texto"]) in llano(texto)
    dicho = "«%s» %s en %s" % (aj["texto"], "aparece" if esta else "no aparece", aj["url"])
    cumple = (not esta) if aj.get("_sentido") == "desaparece" else esta
    return {"que": "web", "valor": esta, "texto": dicho, "cumple": cumple, "aviso": dicho}


def numero_web(h, aj, entrada):
    """Un número de una página (un precio, por ejemplo): el primero que hay después del texto que se diga."""
    codigo, html_, _ = leer_web(aj["url"])
    if codigo is None or codigo >= 400:
        raise RuntimeError("No he podido leer %s (%s)" % (aj["url"], codigo or "sin conexión"))
    texto = leer_html(html_, aj["url"])["texto"]
    desde = 0
    if aj.get("cerca_de"):
        sitio = llano(texto).find(llano(aj.get("cerca_de")))
        if sitio < 0:
            raise RuntimeError("«%s» no aparece en la página." % aj.get("cerca_de"))
        desde = sitio
    m = re.search(PATRONES["precios"], texto[desde:], re.IGNORECASE) or re.search(r"\d+(?:[.,]\d+)?", texto[desde:])
    if not m:
        raise RuntimeError("No encuentro ningún número en la página.")
    valor = numero_de(re.sub(r"[^\d.,-]", "", m.group(0)))
    dicho = "%s: %s" % (aj.get("cerca_de") or aj["url"], m.group(0).strip())
    medida = _medida("número", valor, dicho, aj.get("umbral"), aj.get("_sentido"), "")
    anterior = h.estado.get("numero_web")
    h.estado["numero_web"] = valor
    if aj.get("_sentido") == "cambia":
        medida["cumple"] = anterior is not None and anterior != valor
        medida["aviso"] = "%s (antes %s)" % (dicho, anterior)
    return medida


def enlaces_web(h, aj, entrada):
    """Los enlaces de una página."""
    codigo, html_, _ = leer_web(aj["url"])
    if codigo is None or codigo >= 400:
        raise RuntimeError("No he podido leer %s (%s)" % (aj["url"], codigo or "sin conexión"))
    vistos = {}
    for texto, url in leer_html(html_, aj["url"])["enlaces"]:
        if url.startswith(("http://", "https://")):
            vistos.setdefault(url, texto)
    return [{"texto": t[:60], "enlace": u} for u, t in vistos.items()]


def titulares_web(h, aj, entrada):
    """Los titulares (los títulos grandes) de una página."""
    codigo, html_, _ = leer_web(aj["url"])
    if codigo is None or codigo >= 400:
        raise RuntimeError("No he podido leer %s (%s)" % (aj["url"], codigo or "sin conexión"))
    return [{"titular": t} for t in dict.fromkeys(leer_html(html_, aj["url"])["titulares"])]


def texto_web(h, aj, entrada):
    """El texto de una página, sin el código."""
    codigo, html_, _ = leer_web(aj["url"])
    if codigo is None or codigo >= 400:
        raise RuntimeError("No he podido leer %s (%s)" % (aj["url"], codigo or "sin conexión"))
    return leer_html(html_, aj["url"])["texto"]


def mi_ip(h, aj, entrada):
    """La IP de este ordenador en tu red."""
    ip = ip_local()
    return {"que": "ip", "valor": ip, "texto": "Tu IP en la red es %s" % ip, "cumple": None, "aviso": ip}


def solo_nuevos(h, aj, entrada):
    """Solo lo que no había la vez anterior (la primera vez apunta lo que hay)."""
    clave = aj.get("_clave", "vistos")
    vistos = h.estado.get(clave)
    def huella_de(elemento):
        return json.dumps(elemento, sort_keys=True, ensure_ascii=False, default=str) if isinstance(elemento, dict) else str(elemento)
    actuales = [huella_de(e) for e in (entrada or [])]
    h.estado[clave] = sorted(set(actuales) | set(vistos or []))
    if vistos is None:
        if aj.get("_primera_vez") == "todo":
            return list(entrada or [])  # la primera vez vale todo; luego, solo lo nuevo
        h.decir("  Apuntado lo que hay ahora (%d); avisaré de lo nuevo." % len(actuales))
        return []
    return [e for e, hh in zip(entrada or [], actuales) if hh not in set(vistos)]


# ======================================================================
# El tiempo
# ======================================================================
def recordatorio(h, aj, entrada):
    """Recuerda algo (con un aviso)."""
    h.avisar(aj.get("mensaje") or "¡Recordatorio!")
    return aj.get("mensaje")


def cuenta_atras(h, aj, entrada):
    """Cuántos días faltan para una fecha."""
    fecha = fecha_objetivo(aj["fecha"])
    dias = (fecha - datetime.date.today()).days
    if dias == 0:
        texto = "¡Es hoy! (%s)" % fecha.strftime("%d/%m/%Y")
    else:
        texto = "Faltan %d día%s para el %s" % (dias, "" if dias == 1 else "s", fecha.strftime("%d/%m/%Y"))
    return _medida("días", dias, texto, aj.get("umbral"), aj.get("_sentido") or None, " días")


def _reloj(segundos):
    """125 → «02:05»; 3725 → «1:02:05»."""
    horas, resto = divmod(int(segundos), 3600)
    minutos, segundos = divmod(resto, 60)
    return "%d:%02d:%02d" % (horas, minutos, segundos) if horas else "%02d:%02d" % (minutos, segundos)


def temporizador(h, aj, entrada):
    """Cuenta hacia atrás el tiempo que se diga (enseñando lo que queda) y avisa al terminar."""
    total = int(aj.get("duracion") or 0)
    if total <= 0:
        raise RuntimeError("Dime cuánto tiempo cuento (por ejemplo 25m o 30s).")
    mensaje = aj.get("mensaje") or "¡Se acabó el tiempo! (%s)" % texto_intervalo(total)
    if h.simulacro:
        h.decir("  (simulacro) Contaría %s hacia atrás y luego avisaría: %s" % (texto_intervalo(total), mensaje))
        return {"que": "temporizador", "valor": total, "texto": mensaje, "cumple": True, "aviso": mensaje}
    en_linea = bool(getattr(sys.stdout, "isatty", lambda: False)())
    fin = time.time() + total
    ultimo = None
    h.decir("  Cuento %s. Pulsa Ctrl+C para pararlo." % texto_intervalo(total))
    while True:
        queda = int(fin - time.time() + 0.999)
        if queda <= 0:
            break
        if queda != ultimo:
            if en_linea:
                sys.stdout.write("\r  Quedan %s   " % _reloj(queda))
                sys.stdout.flush()
            elif ultimo is None or queda % 60 == 0 or queda <= 10:
                h.decir("  Quedan %s" % _reloj(queda))
            ultimo = queda
        time.sleep(min(0.25, max(0.01, fin - time.time())))
    if en_linea:
        sys.stdout.write("\r" + " " * 24 + "\r")
        sys.stdout.flush()
    h.avisar(mensaje)
    return {"que": "temporizador", "valor": total, "texto": mensaje, "cumple": True, "aviso": mensaje}


def decir_hora(h, aj, entrada):
    """La hora que es."""
    ahora = datetime.datetime.now()
    texto = "Son las %d:%02d" % (ahora.hour, ahora.minute)
    return {"que": "hora", "valor": ahora.strftime("%H:%M"), "texto": texto, "cumple": None, "aviso": texto}


# ======================================================================
# Enseñar, guardar y avisar
# ======================================================================
def mostrar(h, aj, entrada):
    """Enseña en la pantalla lo que ha salido."""
    if entrada is None:
        return None
    if isinstance(entrada, (list, tuple)) and entrada and all(_es_medida(e) for e in entrada):
        for medida in entrada:
            h.decir("  " + str(medida.get("texto")))
        return entrada
    if isinstance(entrada, dict):
        h.decir("  " + str(entrada.get("texto", entrada)))
    elif isinstance(entrada, str):
        for linea in entrada.splitlines()[:200] or [""]:
            h.decir("  " + linea)
    elif isinstance(entrada, (list, tuple)):
        if not entrada:
            if not h.simulacro:
                h.decir("  (no ha salido nada)")
        else:
            h.tabla(_filas_de(entrada))
            if len(entrada) > 1:
                h.decir("  Total: %d" % len(entrada))
    else:
        h.decir("  %s" % (entrada,))
    return entrada


def escribir_archivo(h, aj, entrada):
    """Crea un archivo de texto (o añade al final): {fecha} y {hora} se cambian por la fecha y la hora."""
    ahora = datetime.datetime.now()
    propio = os.path.splitext(os.path.basename(h.archivo))[0]

    def poner(texto, en_nombre):
        return (str(texto).replace("{fecha}", ahora.strftime("%Y-%m-%d"))
                .replace("{hora}", ahora.strftime("%H-%M" if en_nombre else "%H:%M")).replace("{nombre}", propio))

    destino = _junto_a_la_herramienta(h, poner(aj.get("archivo") or "notas.txt", True))
    texto = aj.get("texto")
    if texto:
        texto = poner(texto, False)
    else:
        texto = _texto_de(entrada) if entrada else poner("{fecha} {hora}", False)
    if not texto.endswith("\n"):
        texto += "\n"
    anadir = bool(aj.get("_anadir"))
    if h.simulacro:
        h.contar("(simulacro) %s %s: %s" % ("Añadiría a" if anadir else "Escribiría", destino, texto.strip()[:80]))
        return entrada
    h.escribir(destino, texto, anadir=anadir)
    h.contar("%s %s" % ("Añadido a" if anadir else "Escrito:", destino))
    return [destino]


def guardar(h, aj, entrada):
    """Guarda lo que ha salido en un archivo (CSV, JSON o texto), añadiéndolo al final."""
    filas = _filas_de(entrada)
    if filas:
        nombre = str(aj.get("archivo") or "{nombre}.csv")
        nombre = nombre.replace("{nombre}", os.path.splitext(os.path.basename(h.archivo))[0]).replace("{fecha}", _hoy())
        h.guardar(filas, _junto_a_la_herramienta(h, nombre), anadir=aj.get("_anadir", True))
    return entrada


def avisar(h, aj, entrada):
    """Avisa (en la pantalla, con un pitido y con una notificación) de lo que ha salido."""
    mensaje = aj.get("mensaje") or ""
    if isinstance(entrada, (list, tuple)) and entrada and all(_es_medida(e) for e in entrada):
        for medida in entrada:  # varias medidas: un aviso por cada una que se cumpla
            if medida.get("cumple") is None:
                continue
            if aj.get("_mientras"):
                if medida["cumple"]:
                    h.avisar(mensaje or medida.get("aviso") or medida.get("texto"))
            else:
                h.avisar_si(medida["cumple"], "%s_%s" % (aj.get("_clave", "aviso"), medida.get("que", "")),
                            mensaje or medida.get("aviso") or medida.get("texto"),
                            al_volver=("Ya está bien: %s" % medida.get("texto")) if aj.get("_al_volver", True) else "")
        return entrada
    if isinstance(entrada, dict) and entrada.get("cumple") is not None:
        if aj.get("_mientras"):
            if entrada["cumple"]:
                h.avisar(mensaje or entrada.get("aviso") or entrada.get("texto"))
        else:
            h.avisar_si(entrada["cumple"], aj.get("_clave", "aviso"), mensaje or entrada.get("aviso") or entrada.get("texto"),
                        al_volver=("Ya está bien: %s" % entrada.get("texto")) if aj.get("_al_volver", True) else "")
    elif isinstance(entrada, (list, tuple)):
        if entrada:
            h.avisar("%s%s" % (mensaje + ": " if mensaje else "", _texto_de(entrada)))
    elif entrada not in (None, False, ""):
        h.avisar(mensaje or _texto_de(entrada))
    elif mensaje and entrada is None:
        h.avisar(mensaje)
    return entrada


def hablar(h, aj, entrada):
    """Dice en voz alta lo que ha salido."""
    if isinstance(entrada, dict) and entrada.get("cumple") is False:
        return entrada
    if isinstance(entrada, (list, tuple)) and entrada and all(_es_medida(e) for e in entrada):
        if not any(e.get("cumple") for e in entrada) and any(e.get("cumple") is False for e in entrada):
            return entrada
    texto = aj.get("mensaje") or _texto_de(entrada)
    if texto:
        if h.simulacro:
            h.decir("  (simulacro) Diría: %s" % texto)
        elif not h.hablar(texto):
            h.decir("  (Este ordenador no sabe hablar: en Linux, instala «espeak-ng».) %s" % texto)
    return entrada


# ======================================================================
# Lo que se dice en español telegráfico
# ======================================================================
def codigo(h, aj, entrada):
    """Hace lo que se pidió en español telegráfico (es un programa pequeño guardado dentro de la herramienta)."""
    _si_no_toca(h, entrada)
    if h.simulacro:
        h.decir("  (simulacro) Haría: %s" % aj.get("_frase", "..."))
        return entrada
    espacio = {"__name__": "__paso__", "__file__": h.archivo}
    exec(compile(aj["_codigo"], "<%s>" % aj.get("_frase", "paso"), "exec"), espacio)
    return entrada
