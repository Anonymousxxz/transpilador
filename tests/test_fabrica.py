"""La fábrica de herramientas: entiende el pedido, monta un .py que funciona solo y lo guarda (o lo prueba antes).

Las herramientas se ejecutan de verdad, pero dentro de una carpeta personal
falsa (``HOME`` en una carpeta temporal) y con webs servidas aquí mismo
(127.0.0.1). Las que apagan, cierran programas o miran la red de casa solo se
montan: no se ejecutan nunca en las pruebas.
"""

from __future__ import annotations

import ast
import functools
import http.server
import io
import os
import re
import subprocess
import sys
import tempfile
import threading
import zipfile
import zlib

import pytest

from transpilador.fabrica import Borrador, Pregunta, Propuesta, guardar, proponer, ruta_libre, sugerencias
from transpilador.fabrica import utiles
from transpilador.fabrica.consola import Fabrica
from transpilador.fabrica.entender import entender
from transpilador.fabrica.escribir import montar

#: Pedidos de todo tipo: todos se tienen que entender enteros y dar una herramienta que funcione.
PEDIDOS = [
    "crea una herramienta que mueva los pdf de descargas a documentos",
    "organiza mis descargas por tipo",
    "cada vez que llegue un archivo a descargas, ponlo en su carpeta según su tipo",
    "borra los archivos de más de 30 días de la carpeta temporal",
    "haz una copia de seguridad de documentos cada día a las 22:00 en /media/usb/copias",
    "avísame si la batería baja del 20%",
    "comprueba cada 5 minutos si https://ejemplo.com funciona y avísame si se cae",
    "recuérdame beber agua cada hora",
    "busca las fotos repetidas en imágenes y mándalas a la papelera",
    'vigila el archivo servidor.log y avísame cuando aparezca "ERROR"',
    "cada 5 minutos apunta la memoria usada en memoria.csv",
    "avísame si se conecta un aparato nuevo a mi red",
    "vigila el precio de https://tienda.example.com/tele y avísame si baja de 300",
    "apaga el ordenador a las 23:30",
    'una alarma a las 7:30 de lunes a viernes que diga "levántate"',
    "quiero que me avises cuando llegue un pdf a descargas",
    "crea un programa llamado limpiador que borre los archivos temporales sin preguntar",
    "muestra los 10 archivos más grandes de mi carpeta personal",
    "copia las fotos nuevas de descargas a imágenes",
    "si el disco pasa del 90%, vacía la papelera",
    "cree la carpeta copias y luego copie los pdf de descargas a copias",
    "dentro de 10 minutos recuérdame sacar la pizza",
    "cada lunes a las 9 borra los archivos de la papelera",
    "cada 10 minutos muestra la cpu, la memoria y el disco",
    "avísame si el router deja de responder",
    "renombra las fotos de imágenes con la fecha",
    "comprime los txt de la carpeta clientes en un zip",
    "convierte las imágenes png de escritorio a jpg",
    "une los csv de la carpeta ventas en total.csv",
    "cuenta las líneas de los archivos py de la carpeta proyecto",
    'busca la palabra "factura" en los pdf de documentos',
    "enséñame los puertos abiertos de mi ordenador",
    "descarga https://ejemplo.com/informe.pdf cada día a las 8:00",
    "avísame si cambia la página https://ejemplo.com/noticias",
    "saca los correos de los txt de la carpeta clientes y guárdalos en correos.csv",
    "cierra el navegador a las 23:00",
    "cuenta atrás de 5 minutos",
    "sincroniza la carpeta documentos con /media/usb/documentos",
    "busca los archivos duplicados en descargas",
    "borra las carpetas vacías de descargas",
    "muestra cuánto ocupa la carpeta descargas",
    "lista los procesos que más memoria usan",
    "avísame si la temperatura pasa de 80 grados",
    'reemplaza "hola" por "adiós" en los txt de la carpeta textos',
    "enséñame los titulares de https://ejemplo.com",
    "un temporizador de 25 minutos",
    "cada día a las 23:00 apunta la fecha en diario.txt",
]


# ======================================================================
# Ayudas de las pruebas
# ======================================================================
def _casa(raiz) -> str:
    """Una carpeta personal falsa, con archivos de prueba."""
    casa = os.path.join(str(raiz), "casa")
    for carpeta in ("Descargas", "Documentos", "ventas", "proyecto", "clientes", "textos", "tmp"):
        os.makedirs(os.path.join(casa, carpeta))
    for ruta, texto in (
        ("Descargas/a.pdf", "%PDF-1.4 uno"), ("Descargas/b.pdf", "%PDF-1.4 dos"), ("Descargas/nota.txt", "hola"),
        ("Descargas/foto.jpg", "JPG"), ("Descargas/foto copia.jpg", "JPG"),
        ("ventas/enero.csv", "producto,total\nmesa,10\n"), ("ventas/febrero.csv", "producto,total\nsilla,5\n"),
        ("proyecto/a.py", "print(1)\nprint(2)\n"), ("clientes/c1.txt", "ana@ejemplo.com y luis@ejemplo.org"),
        ("clientes/c2.txt", "pepe@ejemplo.net"), ("textos/t.txt", "hola mundo\nhola\n"),
        ("Documentos/factura1.txt", "Factura número 1"), ("Documentos/informe.txt", "nada que ver"),
    ):
        with open(os.path.join(casa, ruta), "w", encoding="utf-8") as f:
            f.write(texto)
    return casa


def _entorno(casa: str) -> dict:
    entorno = dict(os.environ, HOME=casa, USERPROFILE=casa, TMPDIR=os.path.join(casa, "tmp"), PYTHONIOENCODING="utf-8")
    for variable in list(entorno):
        if variable.startswith("XDG_") or variable.lower().endswith("_proxy"):
            entorno.pop(variable)
    entorno["NO_PROXY"] = entorno["no_proxy"] = "127.0.0.1,localhost"
    return entorno


def _herramienta(casa: str, pedido: str) -> str:
    """Monta la herramienta del pedido en casa/herramientas y devuelve su ruta."""
    plan = entender(pedido)
    assert plan.completo, (pedido, plan.no_entendido)
    montada = montar(plan)
    carpeta = os.path.join(casa, "herramientas")
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, montada.archivo)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(montada.codigo)
    return ruta


def _correr(casa: str, ruta: str, *argumentos: str) -> str:
    hecho = subprocess.run([sys.executable, ruta] + list(argumentos), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True, encoding="utf-8", timeout=90, cwd=casa,
                           env=_entorno(casa))
    assert hecho.returncode == 0, hecho.stdout
    assert "Traceback" not in hecho.stdout, hecho.stdout
    return hecho.stdout


@pytest.fixture
def casa(tmp_path):
    return _casa(tmp_path)


@pytest.fixture
def web(tmp_path):
    """Una web de prueba en 127.0.0.1 (nada sale de este ordenador)."""
    carpeta = tmp_path / "web"
    carpeta.mkdir()
    (carpeta / "index.html").write_text(
        "<html><head><title>Prueba</title></head><body><h1>Noticias</h1><h2>Titular uno</h2><h2>Titular dos</h2>"
        "<p>Precio: 249,99 €</p><a href='/otra.html'>otra página</a></body></html>", encoding="utf-8")

    class Manejador(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *argumentos):
            pass

    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Manejador, directory=str(carpeta)))
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    try:
        yield "http://127.0.0.1:%d/" % servidor.server_address[1]
    finally:
        servidor.shutdown()
        servidor.server_close()


def _respuestas(*respuestas: str):
    """Como ``input``, contestando esto (y luego como si se cerrara la entrada)."""
    pendientes = list(respuestas)

    def leer(_pregunta: str = "") -> str:
        if not pendientes:
            raise EOFError
        return pendientes.pop(0)

    return leer


@pytest.fixture
def temporales(tmp_path, monkeypatch):
    """Las carpetas temporales de los borradores van aquí, para ver que no queda ninguna."""
    carpeta = tmp_path / "temporales"
    carpeta.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(carpeta))
    return carpeta


# ======================================================================
# Entender el pedido
# ======================================================================
@pytest.mark.parametrize(
    "pedido, pasos, modo",
    [
        ("organiza mis descargas por tipo", ["seleccionar", "organizar"], "una_vez"),
        ("cada vez que llegue un pdf a descargas, muévelo a documentos", ["seleccionar", "mover"], "vigilar"),
        ("avísame si la batería baja del 20%", ["bateria", "mostrar", "avisar"], "cada"),
        ("cada 5 minutos apunta la memoria usada en memoria.csv", ["memoria", "guardar"], "cada"),
        ("recuérdame beber agua cada hora", ["recordatorio"], "cada"),
        ("un temporizador de 25 minutos", ["temporizador"], "una_vez"),
        ("une los csv de la carpeta ventas en total.csv", ["seleccionar", "unir"], "una_vez"),
        ("comprueba cada 5 minutos si https://mi-web.es funciona y avísame si se cae",
         ["web_funciona", "mostrar", "avisar"], "cada"),
    ],
)
def test_entiende_los_pasos_y_cuando(pedido, pasos, modo):
    plan = entender(pedido)
    assert plan.completo
    assert [p.clave for p in plan.pasos] == pasos
    assert plan.modo == modo


def test_entiende_los_datos_del_pedido():
    plan = entender("haz una copia de seguridad de documentos cada día a las 22:00 en /media/usb/copias")
    assert (plan.modo, plan.intervalo, plan.a_las) == ("cada", 86400, "22:00")
    copia = plan.pasos[0]
    assert copia.clave == "copia_de_seguridad"
    assert copia.valores["origen"] == "documentos" and copia.valores["destino"] == "/media/usb/copias"
    assert entender("cada 5 minutos apunta la memoria usada en memoria.csv").intervalo == 300
    assert entender("un temporizador de 25 minutos").pasos[0].valores["duracion"] == 1500
    assert entender("avísame si la batería baja del 20%").pasos[0].valores["umbral"] == 20


def test_entiende_con_faltas_de_ortografia():
    assert [p.clave for p in entender("kiero ke organize mis descargas por tipo").pasos][-1] == "organizar"
    assert entender("avisame si la batria vaja del 15%").pasos[0].clave == "bateria"


@pytest.mark.parametrize(
    "pedido, origen, archivo",
    [
        ("organiza mis descargas por tipo", "plan", "organizar_descargas.py"),
        ("un temporizador de 25 minutos", "plan", "temporizador.py"),
        ("una calculadora", "plantilla", "calculadora.py"),
        ("el juego del ahorcado", "plantilla", "ahorcado.py"),
        # Si mira varias cosas del ordenador, el nombre las dice todas
        ("un monitor del uso del procesador y la memoria ram", "plan", "vigilar_procesador_y_memoria.py"),
        ("cada 10 minutos muestra la cpu, la memoria y el disco", "plan", "vigilar_ordenador.py"),
        ("muestra el uso del procesador", "plan", "vigilar_procesador.py"),
    ],
)
def test_elige_que_herramienta_crear(pedido, origen, archivo):
    propuesta = proponer(pedido)
    assert isinstance(propuesta, Propuesta)
    assert (propuesta.origen, propuesta.archivo) == (origen, archivo)
    assert propuesta.titulo and propuesta.descripcion and propuesta.explicacion


def test_un_programa_descrito():
    propuesta = proponer("un programa que pida dos números y muestre la suma")
    assert isinstance(propuesta, Propuesta)
    assert propuesta.origen in ("programa", "plantilla") and propuesta.interactiva
    compile(propuesta.codigo(), propuesta.archivo, "exec")


def test_lo_que_no_entiende_lo_dice_con_ejemplos():
    pregunta = proponer("haz magia")
    assert isinstance(pregunta, Pregunta) and pregunta.ejemplos
    assert "haz magia" in pregunta.texto
    assert proponer("un juego").tipo == "juego"
    assert isinstance(proponer(""), Pregunta)
    assert len(sugerencias("ordenar las fotos")) == 4


# ======================================================================
# Montar la herramienta
# ======================================================================
@pytest.mark.parametrize("pedido", PEDIDOS)
def test_todas_se_montan_y_funcionan_con_python_3_8(pedido):
    plan = entender(pedido)
    assert plan.completo, plan.no_entendido
    montada = montar(plan)
    assert montada.archivo.endswith(".py") and " " not in montada.archivo
    ast.parse(montada.codigo, feature_version=(3, 8))
    compile(montada.codigo, montada.archivo, "exec")
    assert 'if __name__ == "__main__":' in montada.codigo
    assert montada.explicacion and montada.titulo


def test_solo_usan_lo_que_trae_python():
    nombres = getattr(sys, "stdlib_module_names", None)
    if nombres is None:
        pytest.skip("hace falta Python 3.10 para saber qué trae Python")
    for pedido in PEDIDOS:
        arbol = ast.parse(montar(entender(pedido)).codigo)
        for nodo in ast.walk(arbol):
            modulos = []
            if isinstance(nodo, ast.Import):
                modulos = [a.name for a in nodo.names]
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0:
                modulos = [nodo.module or ""]
            for modulo in modulos:
                assert modulo.split(".")[0] in nombres or modulo == "__future__", (pedido, modulo)


def test_las_que_no_salen_a_internet_no_llevan_la_red():
    codigo = montar(entender("organiza mis descargas por tipo")).codigo
    assert "urllib" not in codigo and "import socket" not in codigo
    assert "urllib" in montar(entender("enséñame los titulares de https://ejemplo.com")).codigo


def test_la_ayuda_de_una_herramienta(casa):
    for pedido in ("organiza mis descargas por tipo", "avísame si la batería baja del 20%", "un temporizador de 25 minutos"):
        texto = _correr(casa, _herramienta(casa, pedido), "--ayuda")
        assert "--auto" in texto and "--una-vez" in texto


# ======================================================================
# Ejecutarlas (en una carpeta personal falsa)
# ======================================================================
def test_mover_archivos(casa):
    texto = _correr(casa, _herramienta(casa, "mueve los pdf de descargas a documentos"), "--auto", "--una-vez")
    assert "a.pdf" in texto
    assert sorted(os.listdir(os.path.join(casa, "Documentos"))) == ["a.pdf", "b.pdf", "factura1.txt", "informe.txt"]
    assert "a.pdf" not in os.listdir(os.path.join(casa, "Descargas"))


def test_el_simulacro_no_toca_nada(casa):
    antes = sorted(os.listdir(os.path.join(casa, "Descargas")))
    texto = _correr(casa, _herramienta(casa, "organiza mis descargas por tipo"), "--simulacro")
    assert "simulacro" in texto.lower()
    assert sorted(os.listdir(os.path.join(casa, "Descargas"))) == antes
    texto = _correr(casa, _herramienta(casa, 'reemplaza "hola" por "adiós" en los txt de la carpeta textos'), "--simulacro")
    assert "simulacro" in texto.lower()
    with open(os.path.join(casa, "textos", "t.txt"), encoding="utf-8") as f:
        assert f.read() == "hola mundo\nhola\n"


def test_unir_csv(casa):
    ruta = _herramienta(casa, "une los csv de la carpeta ventas en total.csv")
    _correr(casa, ruta, "--auto", "--una-vez")
    with open(os.path.join(os.path.dirname(ruta), "total.csv"), encoding="utf-8") as f:
        texto = f.read()
    assert "mesa" in texto and "silla" in texto


def test_sacar_correos(casa):
    ruta = _herramienta(casa, "saca los correos de los txt de la carpeta clientes y guárdalos en correos.csv")
    _correr(casa, ruta, "--auto", "--una-vez")
    with open(os.path.join(os.path.dirname(ruta), "correos.csv"), encoding="utf-8") as f:
        texto = f.read()
    for correo in ("ana@ejemplo.com", "luis@ejemplo.org", "pepe@ejemplo.net"):
        assert correo in texto


def test_comprimir_y_convertir(casa):
    ruta = _herramienta(casa, "comprime los txt de la carpeta clientes en un zip")
    _correr(casa, ruta, "--auto", "--una-vez")
    zips = [f for f in os.listdir(os.path.dirname(ruta)) if f.endswith(".zip")]
    assert len(zips) == 1
    with zipfile.ZipFile(os.path.join(os.path.dirname(ruta), zips[0])) as z:
        assert sorted(os.path.basename(n) for n in z.namelist()) == ["c1.txt", "c2.txt"]
    _correr(casa, _herramienta(casa, "convierte los csv de ventas a json"), "--auto", "--una-vez")
    assert {"enero.json", "febrero.json"} <= set(os.listdir(os.path.join(casa, "ventas")))


def test_buscar_y_contar(casa):
    texto = _correr(casa, _herramienta(casa, 'busca la palabra "factura" en los txt de documentos'), "--auto", "--una-vez")
    assert "factura1.txt" in texto and "informe.txt" not in texto
    texto = _correr(casa, _herramienta(casa, "cuenta las líneas de los archivos py de la carpeta proyecto"),
                    "--auto", "--una-vez")
    assert "a.py" in texto and "2" in texto
    texto = _correr(casa, _herramienta(casa, "busca los archivos duplicados en descargas"), "--auto", "--una-vez")
    assert "foto" in texto


def test_escribir_en_un_archivo(casa):
    ruta = _herramienta(casa, "cada día a las 23:00 apunta la fecha en diario.txt")
    _correr(casa, ruta, "--auto", "--una-vez")
    with open(os.path.join(os.path.dirname(ruta), "diario.txt"), encoding="utf-8") as f:
        assert f.read().strip()


def test_temporizador(casa):
    texto = _correr(casa, _herramienta(casa, "un temporizador de 1 minuto"), "--auto", "--una-vez", "--duracion", "1s")
    assert "Se acabó el tiempo" in texto


def test_el_ordenador_sin_romper_nada(casa):
    _correr(casa, _herramienta(casa, "avísame si la batería baja del 20%"), "--auto", "--una-vez")
    _correr(casa, _herramienta(casa, "muestra cuánto ocupa la carpeta descargas"), "--auto", "--una-vez")


def test_los_numeros_con_coma():
    from transpilador.fabrica.base import numero

    assert (numero(3.5), numero(4.0), numero(12), numero(0.25)) == ("3,5", "4", "12", "0,25")


def test_el_disco_en_espanol(casa):
    texto = _correr(casa, _herramienta(casa, "muestra el disco"), "--auto", "--una-vez")
    assert re.search(r"Disco al \d+(,\d+)? % \(libres ", texto), texto


def test_una_web_que_funciona(casa, web):
    texto = _correr(casa, _herramienta(casa, "comprueba si %s funciona" % web), "--auto", "--una-vez")
    assert "funciona" in texto.lower()
    texto = _correr(casa, _herramienta(casa, "enséñame los titulares de %s" % web), "--auto", "--una-vez")
    assert "Titular uno" in texto and "Titular dos" in texto


def test_el_precio_de_una_web(casa, web):
    texto = _correr(casa, _herramienta(casa, "vigila el precio de %s y avísame si baja de 300" % web), "--auto", "--una-vez")
    assert "249,99" in texto
    assert "AVISO" in texto


# ======================================================================
# Leer documentos sin programas aparte
# ======================================================================
def test_lee_un_pdf_sencillo():
    contenido = (b"BT /F1 12 Tf 72 712 Td (Hola mundo) Tj 0 -14 Td [(Fac) -20 (tura) -300 (n\\372mero) 250 (5)] TJ "
                 b"T* (Tercera l\\355nea) Tj ET BT 1 0 0 1 72 600 Tm (Otra) Tj 1 0 0 1 110 600 Tm (palabra) Tj ET")
    flujo = zlib.compress(contenido)
    pdf = (b"%PDF-1.4\n1 0 obj << /Length " + str(len(flujo)).encode() + b" /Filter /FlateDecode >>\nstream\n"
           + flujo + b"\nendstream\nendobj\n%%EOF")
    texto = utiles._texto_de_pdf(pdf)
    lineas = texto.splitlines()
    assert lineas[0] == "Hola mundo"
    assert lineas[1].startswith("Factura número")
    assert "Tercera línea" in lineas
    assert "Otra palabra" in texto


def test_lee_word_y_libreoffice(tmp_path):
    docx = tmp_path / "carta.docx"
    with zipfile.ZipFile(str(docx), "w") as z:
        z.writestr("word/document.xml",
                   '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                   "<w:p><w:r><w:t>Factura número 7</w:t></w:r></w:p><w:p><w:r><w:t>Total: 30 €</w:t></w:r></w:p>"
                   "</w:body></w:document>")
    texto = utiles.texto_de_documento(str(docx))
    assert "Factura número 7" in texto and "Total: 30 €" in texto
    odt = tmp_path / "nota.odt"
    with zipfile.ZipFile(str(odt), "w") as z:
        z.writestr("content.xml",
                   '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
                   'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:text>'
                   "<text:p>Primera línea</text:p><text:p>Segunda &amp; última</text:p></office:text></office:body>"
                   "</office:document-content>")
    texto = utiles.texto_de_documento(str(odt))
    assert "Primera línea" in texto and "Segunda & última" in texto


# ======================================================================
# Guardar sin pisar nada, y el borrador de la prueba
# ======================================================================
def test_guardar_no_pisa_nada(tmp_path):
    propuesta = proponer("organiza mis descargas por tipo")
    carpeta = str(tmp_path / "herramientas")
    primera = guardar(propuesta, carpeta)
    segunda = guardar(propuesta, carpeta)
    assert [os.path.basename(primera), os.path.basename(segunda)] == ["organizar_descargas.py", "organizar_descargas_2.py"]
    assert os.access(primera, os.X_OK) or os.name == "nt"
    assert ruta_libre(primera).endswith("organizar_descargas_3.py")


def test_el_borrador_se_queda_con_lo_que_creo_la_prueba(tmp_path, temporales):
    carpeta = str(tmp_path / "herramientas")
    borrador = Borrador(proponer("organiza mis descargas por tipo"), carpeta)
    assert os.path.dirname(borrador.ruta) == borrador.temporal and not os.path.exists(carpeta)
    with open(os.path.join(borrador.temporal, "organizar_descargas.registro.txt"), "w", encoding="utf-8") as f:
        f.write("probada")
    # Mientras se probaba, se ha guardado otra con el mismo nombre: no se pisa, y lo suyo cambia de nombre con ella
    os.makedirs(carpeta)
    with open(os.path.join(carpeta, "organizar_descargas.py"), "w", encoding="utf-8") as f:
        f.write("# otra\n")
    final = borrador.quedarsela()
    assert os.path.basename(final) == "organizar_descargas_2.py"
    assert sorted(os.listdir(carpeta)) == ["organizar_descargas.py", "organizar_descargas_2.py",
                                           "organizar_descargas_2.registro.txt"]
    assert not os.path.exists(borrador.temporal) and os.listdir(str(temporales)) == []


def test_el_borrador_se_tira(tmp_path, temporales):
    borrador = Borrador(proponer("organiza mis descargas por tipo"), str(tmp_path / "herramientas"))
    assert os.path.exists(borrador.ruta)
    borrador.tirarla()
    assert os.listdir(str(temporales)) == [] and not os.path.exists(str(tmp_path / "herramientas"))


# ======================================================================
# La consola: explicar, probar y guardar (o borrar)
# ======================================================================
def _fabrica(tmp_path, *respuestas: str):
    salida = io.StringIO()
    fabrica = Fabrica(carpeta=str(tmp_path / "herramientas"), entrada=_respuestas(*respuestas), salida=salida,
                      color=False, terminal=False)
    return fabrica, salida


@pytest.fixture
def en_casa(casa, monkeypatch):
    """Las pruebas de la consola ponen en marcha herramientas: que vean la carpeta personal falsa."""
    for variable, valor in _entorno(casa).items():
        if os.environ.get(variable) != valor:
            monkeypatch.setenv(variable, valor)
    for variable in list(os.environ):
        if variable.startswith("XDG_") or variable.lower().endswith("_proxy"):
            monkeypatch.delenv(variable)
    monkeypatch.chdir(casa)
    return casa


def test_pruebo_y_me_la_quedo(tmp_path, en_casa, temporales):
    fabrica, salida = _fabrica(tmp_path, "s", "s")
    assert fabrica.crear("cuenta las líneas de los archivos py de la carpeta proyecto") == 0
    texto = salida.getvalue()
    assert "Lo que hace:" in texto and "La pruebo una vez" in texto
    assert "│" in texto and "a.py" in texto
    assert "Guardada en" in texto
    assert "contar_texto_proyecto.py" in os.listdir(fabrica.carpeta)
    assert os.listdir(str(temporales)) == []


def test_pruebo_y_no_me_la_quedo(tmp_path, en_casa, temporales):
    fabrica, salida = _fabrica(tmp_path, "s", "n")
    assert fabrica.crear("cada 5 minutos apunta la memoria usada en memoria.csv") == 0
    texto = salida.getvalue()
    assert "La pruebo una vez" in texto and "la he borrado" in texto
    assert "/herramienta_" not in texto  # lo que creó la prueba se enseña sin la carpeta temporal
    assert not os.path.exists(fabrica.carpeta)
    assert os.listdir(str(temporales)) == []


def test_lo_que_hace_cambios_se_prueba_en_simulacro(tmp_path, en_casa, temporales):
    fabrica, salida = _fabrica(tmp_path, "sí", "")
    assert fabrica.crear("mueve los pdf de descargas a documentos") == 0
    texto = salida.getvalue()
    assert "en simulacro" in texto and "Guardada en" in texto
    assert {"a.pdf", "b.pdf"} <= set(os.listdir(os.path.join(en_casa, "Descargas")))


def test_sin_prueba_se_guarda_directamente(tmp_path, en_casa, temporales):
    fabrica, salida = _fabrica(tmp_path, "no")
    assert fabrica.crear("organiza mis descargas por tipo") == 0
    texto = salida.getvalue()
    assert "La pruebo" not in texto and "Guardada en" in texto
    assert os.listdir(fabrica.carpeta) == ["organizar_descargas.py"]
    # Sin respuestas (la entrada se acaba): lo de por defecto, que es guardarla sin probar
    fabrica, salida = _fabrica(tmp_path)
    assert fabrica.crear("organiza mis descargas por tipo") == 0
    assert sorted(os.listdir(fabrica.carpeta)) == ["organizar_descargas.py", "organizar_descargas_2.py"]


def test_si_no_entiende_la_respuesta_pregunta_otra_vez(tmp_path, en_casa, temporales):
    fabrica, salida = _fabrica(tmp_path, "quizá", "n")
    assert fabrica.crear("organiza mis descargas por tipo") == 0
    assert "Contesta «s» (sí) o «n» (no)." in salida.getvalue()


def test_lo_que_pregunta_cosas_solo_se_prueba_en_una_terminal(tmp_path, en_casa, temporales):
    fabrica, salida = _fabrica(tmp_path, "s", "s")
    assert fabrica.crear("una calculadora") == 0
    texto = salida.getvalue()
    assert "solo se puede ver en una terminal" in texto
    assert os.listdir(fabrica.carpeta) == ["calculadora.py"]


def test_sin_nadie_que_conteste_no_pregunta(tmp_path, en_casa):
    salida = io.StringIO()
    fabrica = Fabrica(carpeta=str(tmp_path / "herramientas"), salida=salida, color=False, terminal=False)
    assert fabrica.crear("organiza mis descargas por tipo", preguntar=False) == 0
    assert "¿" not in salida.getvalue()
    assert os.listdir(fabrica.carpeta) == ["organizar_descargas.py"]


def test_no_entendido_no_guarda_nada(tmp_path, en_casa):
    fabrica, salida = _fabrica(tmp_path)
    assert fabrica.crear("haz magia") == 1
    assert "Prueba a pedirlo así:" in salida.getvalue()
    assert not os.path.exists(fabrica.carpeta)


def test_ayuda_y_lista(tmp_path, en_casa):
    fabrica, salida = _fabrica(tmp_path, "n")
    fabrica.procesar("ayuda")
    assert "Archivos:" in salida.getvalue() and "El ordenador:" in salida.getvalue()
    fabrica.procesar("lista")
    assert "Todavía no tienes herramientas" in salida.getvalue()
    fabrica.procesar("recuérdame beber agua cada hora")
    fabrica.procesar("¿qué herramientas tengo?")
    assert "recordar_beber_agua.py — " in salida.getvalue()


def test_el_bucle_cada_linea_desde_cero(tmp_path, en_casa):
    fabrica, salida = _fabrica(tmp_path, "organiza mis descargas por tipo", "n", "", "haz magia", "salir", "un reloj")
    assert fabrica.bucle() == 0
    texto = salida.getvalue()
    assert texto.startswith("Fábrica de herramientas")
    assert "Prueba a pedirlo así:" in texto and texto.rstrip().endswith("¡Hasta luego!")
    assert os.listdir(fabrica.carpeta) == ["organizar_descargas.py"]
