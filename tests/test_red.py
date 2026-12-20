"""Pruebas de las reglas de «Red e internet» (reglas/red.py)."""

import pytest

from transpilador.motor import ErrorTraduccion
from transpilador.reglas import reglas_de

from util import comando, consola_de_prueba, ctx, es_peligrosa, regla_de, traducir

MAC = ctx(sistema="mac")
TERMUX = ctx(sistema="termux", gestor="pkg")
ROOT = ctx(es_root=True)
PROYECTO = ctx(cwd="/home/usuario/proyecto")


def es_mia(frase):
    return (regla_de(frase) or "").startswith("red.")


# ---------------------------------------------------------------------------
# Muchas formas de decir lo mismo: (frase, comando, regla)
# ---------------------------------------------------------------------------

CASOS = [
    # IP local y pública
    ("cuál es mi IP", "hostname -I", "ip_local"),
    ("mi ip", "hostname -I", "ip_local"),
    ("dime mi ip local", "hostname -I", "ip_local"),
    ("ver mi dirección ip", "hostname -I", "ip_local"),
    ("qué ip tengo", "hostname -I", "ip_local"),
    ("qué ip tiene el móvil", "hostname -I", "ip_local"),
    ("ip privada", "hostname -I", "ip_local"),
    ("dirección ip", "hostname -I", "ip_local"),
    ("ip de casa", "hostname -I", "ip_local"),
    ("mi ip pública", "curl https://icanhazip.com", "ip_publica"),
    ("cuál es mi ip externa", "curl https://icanhazip.com", "ip_publica"),
    ("ip pública", "curl https://icanhazip.com", "ip_publica"),
    ("qué ip tengo en internet", "curl https://icanhazip.com", "ip_publica"),
    ("con qué ip navego", "curl https://icanhazip.com", "ip_publica"),
    ("qué ip pública tengo", "curl https://icanhazip.com", "ip_publica"),
    # ¿hay internet?
    ("tengo internet", "ping -c 4 google.com", "internet"),
    ("¿hay conexión?", "ping -c 4 google.com", "internet"),
    ("¿va internet?", "ping -c 4 google.com", "internet"),
    ("me va el wifi?", "ping -c 4 google.com", "internet"),
    ("estoy conectado a internet?", "ping -c 4 google.com", "internet"),
    ("comprueba la conexión", "ping -c 4 google.com", "internet"),
    ("comprobar si hay internet", "ping -c 4 google.com", "internet"),
    ("el internet va bien?", "ping -c 4 google.com", "internet"),
    ("la conexión funciona?", "ping -c 4 google.com", "internet"),
    ("no tengo internet", "ping -c 4 google.com", "internet"),
    ("se ha caído el wifi", "ping -c 4 google.com", "internet"),
    ("test de conexión", "ping -c 4 google.com", "internet"),
    ("¿está el wifi funcionando?", "ping -c 4 google.com", "internet"),
    ("¿sigue la conexión funcionando?", "ping -c 4 google.com", "internet"),
    # ping
    ("haz un ping a 192.168.1.1", "ping -c 4 192.168.1.1", "ping"),
    ("lanza 3 pings a ejemplo.com", "ping -c 3 ejemplo.com", "ping"),
    ("haz ping 10 veces a 8.8.8.8", "ping -c 10 8.8.8.8", "ping"),
    ("haz ping a google.com 5 veces", "ping -c 5 google.com", "ping"),
    ("haz cinco pings a google.com", "ping -c 5 google.com", "ping"),
    ("ping a 1.1.1.1", "ping -c 4 1.1.1.1", "ping"),
    ("pinguea google.com", "ping -c 4 google.com", "ping"),
    ("comprueba si responde 192.168.1.20", "ping -c 4 192.168.1.20", "ping"),
    ("comprueba si 192.168.1.20 está encendido", "ping -c 4 192.168.1.20", "ping"),
    ("¿responde google.com?", "ping -c 4 google.com", "ping"),
    ("haz ping a internet", "ping -c 4 google.com", "ping"),
    ("haz ping a https://google.com/algo", "ping -c 4 google.com", "ping"),
    ("haz ping a usuario@servidor", "ping -c 4 servidor", "ping"),
    ("haz ping a google.com:443", "ping -c 4 google.com", "ping"),
    ("ping google.com 3 veces", "ping -c 3 google.com", "ping"),
    # DNS
    ("averigua la ip de wikipedia.org", "nslookup wikipedia.org", "dns"),
    ("resuelve ejemplo.com", "nslookup ejemplo.com", "dns"),
    ("consulta dns de ejemplo.com", "nslookup ejemplo.com", "dns"),
    ("dns de google.com", "nslookup google.com", "dns"),
    ("dns google.com", "nslookup google.com", "dns"),
    ("ip de google.com", "nslookup google.com", "dns"),
    ("qué ip tiene la página google.com", "nslookup google.com", "dns"),
    ("a qué ip apunta ejemplo.com", "nslookup ejemplo.com", "dns"),
    ("busca la ip del dominio https://ejemplo.com/x", "nslookup ejemplo.com", "dns"),
    # interfaces y rutas
    ("ver la configuración de la red", "ip addr", "interfaces"),
    ("ver todas las ips", "ip addr", "interfaces"),
    ("interfaces de red", "ip addr", "interfaces"),
    ("ver las tarjetas de red", "ip addr", "interfaces"),
    ("ver la red", "ip addr", "interfaces"),
    ("ver el router", "ip route", "puerta_enlace"),
    ("gateway", "ip route", "puerta_enlace"),
    ("ver las rutas", "ip route", "puerta_enlace"),
    ("dime la dirección del router", "ip route", "puerta_enlace"),
    # puertos y conexiones de este equipo
    ("qué puertos tengo abiertos", "ss -tuln", "puertos"),
    ("puertos abiertos", "ss -tuln", "puertos"),
    ("puertos", "ss -tuln", "puertos"),
    ("ver los puertos en uso", "ss -tuln", "puertos"),
    ("qué puertos están escuchando", "ss -tuln", "puertos"),
    ("quién está usando el puerto 80", "sudo lsof -i :80", "puerto_en_uso"),
    ("comprueba el puerto 5432", "sudo lsof -i :5432", "puerto_en_uso"),
    ("comprobar si el puerto 8000 está ocupado", "sudo lsof -i :8000", "puerto_en_uso"),
    ("ver qué hay en el puerto 22", "sudo lsof -i :22", "puerto_en_uso"),
    ("¿está ocupado el puerto 8080?", "sudo lsof -i :8080", "puerto_en_uso"),
    ("el puerto 8080 está ocupado?", "sudo lsof -i :8080", "puerto_en_uso"),
    ("ver las conexiones de red", "ss -tun", "conexiones"),
    ("qué conexiones tengo", "ss -tun", "conexiones"),
    ("a qué servidores estoy conectado", "ss -tun", "conexiones"),
    ("conexiones activas", "ss -tun", "conexiones"),
    # wifi
    ("buscar redes wifi", "nmcli device wifi list", "wifi"),
    ("ver los wifis cercanos", "nmcli device wifi list", "wifi"),
    ("qué redes hay disponibles", "nmcli device wifi list", "wifi"),
    ("redes wifi", "nmcli device wifi list", "wifi"),
    ("escanear redes wifi", "nmcli device wifi list", "wifi"),
    # descargar
    ("descarga ejemplo.com/manual.pdf", "curl -LO https://ejemplo.com/manual.pdf", "descargar"),
    ("bájate https://ejemplo.com/a.zip", "curl -LO https://ejemplo.com/a.zip", "descargar"),
    ("descargar el archivo https://ejemplo.com/datos.csv", "curl -LO https://ejemplo.com/datos.csv", "descargar"),
    ("descarga la imagen de https://ejemplo.com/gato.png", "curl -LO https://ejemplo.com/gato.png", "descargar"),
    ("descarga de https://ejemplo.com/a.zip", "curl -LO https://ejemplo.com/a.zip", "descargar"),
    ("descargar ftp://ftp.ejemplo.com/a.iso", "curl -LO ftp://ftp.ejemplo.com/a.iso", "descargar"),
    ("descargar http://192.168.1.10:8000/a.txt", "curl -LO http://192.168.1.10:8000/a.txt", "descargar"),
    ("descargar localhost:8000/informe.pdf", "curl -LO http://localhost:8000/informe.pdf", "descargar"),
    ("descargar https://ejemplo.com/", "curl -L -o index.html https://ejemplo.com/", "descargar"),
    ("guardar la página ejemplo.com", "curl -L -o index.html https://ejemplo.com", "descargar"),
    ("descargo https://ejemplo.com/a.zip", "curl -LO https://ejemplo.com/a.zip", "descargar"),
    ("descarga https://ejemplo.com/a.zip y guárdalo como datos.zip", "curl -L -o datos.zip https://ejemplo.com/a.zip",
     "descargar"),
    ("descarga con wget ejemplo.com/b.tar.gz", "wget https://ejemplo.com/b.tar.gz", "descargar_wget"),
    ("descargar https://ejemplo.com/a.zip usando wget", "wget https://ejemplo.com/a.zip", "descargar_wget"),
    # ver páginas
    ("ver la web https://ejemplo.com", "curl -L https://ejemplo.com", "ver_pagina"),
    ("ver el código fuente de la web ejemplo.com", "curl -L https://ejemplo.com", "ver_pagina"),
    ("ver el html de la página ejemplo.com", "curl -L https://ejemplo.com", "ver_pagina"),
    ("leer la web ejemplo.com/noticias", "curl -L https://ejemplo.com/noticias", "ver_pagina"),
    ("¿está caída la página ejemplo.com?", "curl -I https://ejemplo.com", "cabeceras"),
    ("comprobar la web ejemplo.com", "curl -I https://ejemplo.com", "cabeceras"),
    ("código de estado de la web ejemplo.com", "curl -I https://ejemplo.com", "cabeceras"),
    ("comprueba si funciona la web ejemplo.com", "curl -I https://ejemplo.com", "cabeceras"),
    ("está la web ejemplo.com caída", "curl -I https://ejemplo.com", "cabeceras"),
    ("¿está caído google.com?", "curl -I https://google.com", "cabeceras"),
    ("¿funciona google.com?", "curl -I https://google.com", "cabeceras"),
    ("la web ejemplo.com funciona?", "curl -I https://ejemplo.com", "cabeceras"),
    ("comprobar si ejemplo.com está caída", "curl -I https://ejemplo.com", "cabeceras"),
    ("¿funciona localhost:8000?", "curl -I http://localhost:8000", "cabeceras"),
    # ssh
    ("entra por ssh en pi@raspberry.local", "ssh pi@raspberry.local", "ssh"),
    ("conéctate a pi@192.168.1.50 por ssh", "ssh pi@192.168.1.50", "ssh"),
    ("conectar a pi@192.168.1.50 por ssh por el puerto 22", "ssh -p 22 pi@192.168.1.50", "ssh"),
    ("abre una sesión ssh con root@10.0.0.2", "ssh root@10.0.0.2", "ssh"),
    ("ssh a pi@192.168.1.50", "ssh pi@192.168.1.50", "ssh"),
    ("accede por ssh al servidor pi@192.168.1.50", "ssh pi@192.168.1.50", "ssh"),
    ("entrar en el servidor pi@1.2.3.4", "ssh pi@1.2.3.4", "ssh"),
    # scp
    ("envía informe.pdf al servidor pi@192.168.1.50", "scp informe.pdf pi@192.168.1.50:", "scp"),
    ("sube notas.txt a pi@192.168.1.50:/home/pi por scp", "scp notas.txt pi@192.168.1.50:/home/pi", "scp"),
    ("trae pi@192.168.1.50:/var/log/syslog por ssh", "scp pi@192.168.1.50:/var/log/syslog .", "scp"),
    ("copia por ssh notas.txt a pi@servidor:", "scp notas.txt pi@servidor:", "scp"),
    ("pasa la carpeta proyecto al equipo pi@192.168.1.50", "scp -r proyecto pi@192.168.1.50:", "scp"),
    ("descargar del servidor pi@1.2.3.4:/tmp/a.txt", "scp pi@1.2.3.4:/tmp/a.txt .", "scp"),
    # traceroute
    ("traza la ruta a ejemplo.com", "traceroute ejemplo.com", "traceroute"),
    ("traceroute a google.com", "traceroute google.com", "traceroute"),
    ("ruta hasta google.com", "traceroute google.com", "traceroute"),
    ("ver por dónde pasa la conexión hasta google.com", "traceroute google.com", "traceroute"),
    # servidor web
    ("levanta un servidor web", "python3 -m http.server 8000", "servidor_web"),
    ("servidor web", "python3 -m http.server 8000", "servidor_web"),
    ("servidor http en el puerto 8080", "python3 -m http.server 8080", "servidor_web"),
    ("abre un servidor web aquí", "python3 -m http.server 8000", "servidor_web"),
    ("compartir archivos por la red", "python3 -m http.server 8000", "servidor_web"),
]


@pytest.mark.parametrize("frase, esperado, regla", CASOS, ids=[c[0] for c in CASOS])
def test_formas_de_decirlo(frase, esperado, regla):
    assert regla_de(frase) == "red." + regla
    assert comando(frase) == esperado


def test_ip_local_y_publica_no_se_confunden():
    assert regla_de("ver mi ip") == "red.ip_local"
    assert regla_de("ver mi ip pública") == "red.ip_publica"
    assert regla_de("qué ip tiene google.com") == "red.dns"
    assert regla_de("cuál es la ip del router") == "red.puerta_enlace"


# ---------------------------------------------------------------------------
# Direcciones con símbolos y nombres con espacios
# ---------------------------------------------------------------------------


def test_urls_con_simbolos_van_entre_comillas():
    assert comando("descargar https://ejemplo.com/foto.jpg?size=2&x=1") == (
        "curl -L -o foto.jpg 'https://ejemplo.com/foto.jpg?size=2&x=1'"
    )
    assert comando("descargar con wget https://ejemplo.com/x?y=1") == "wget 'https://ejemplo.com/x?y=1'"
    assert comando("ver la página https://ejemplo.com/#arriba") == "curl -L 'https://ejemplo.com/#arriba'"
    assert comando("ver las cabeceras de https://ejemplo.com/?a=1") == "curl -I 'https://ejemplo.com/?a=1'"


def test_nombres_con_espacios():
    assert comando("descarga https://ejemplo.com/a.zip y guárdalo como 'mis datos.zip'") == (
        "curl -L -o 'mis datos.zip' https://ejemplo.com/a.zip"
    )
    assert comando("copiar 'mi archivo.txt' a pi@192.168.1.50:/tmp por ssh") == (
        "scp 'mi archivo.txt' pi@192.168.1.50:/tmp"
    )
    assert comando("compartir la carpeta 'mis fotos' por la web") == (
        "python3 -m http.server 8000 --directory 'mis fotos'"
    )
    # Un nombre que empieza por "-" no se confunde con una opción.
    assert comando("descarga https://ejemplo.com/a.zip como -raro.zip") == (
        "curl -L -o ./-raro.zip https://ejemplo.com/a.zip"
    )


@pytest.mark.parametrize(
    "frase, pista",
    [
        ("descargar foto.jpg", "dirección web"),
        ("descargar vlc", "instalar"),
        ("descargar file:///etc/passwd", "http://"),
        (
            "descargar https://github.com/usuario/proyecto.git",
            "descargar el repositorio https://github.com/usuario/proyecto.git",
        ),
        ("descargar usuario@servidor:/tmp/a.txt", "descargar usuario@servidor:/tmp/a.txt por SSH"),
        ("ver la página notas.txt", "dirección web"),
        ("haz ping al router", "puerta de enlace"),
        ("haz 0 pings a google.com", "al menos"),
        ("haz ping a -c", "google.com"),
        ("qué usa el puerto 99999", "65535"),
        ("monta un servidor http local en el puerto 0", "65535"),
        ("conecta por ssh a 'mal nombre'", "usuario@equipo"),
        ("conectar por ssh a -oProxyCommand=x", "usuario@equipo"),
        ("conectar al servidor ejemplo.com en el puerto 70000", "65535"),
        ("copiar notas.txt a copia.txt por ssh", "usuario@equipo"),
        ("resuelve 'dos palabras'", "dominio"),
        ("conectarme al servidor por ssh", "¿A qué equipo?"),
        ("conectarse por ssh", "usuario@equipo"),
        ("¿funciona python?", "dónde está el programa python"),
    ],
)
def test_errores_explicados(frase, pista):
    with pytest.raises(ErrorTraduccion) as error:
        traducir(frase)
    assert pista in str(error.value)


# ---------------------------------------------------------------------------
# Otros sistemas: macOS, Termux y usuario root
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("cuál es mi IP", "ipconfig getifaddr en0"),
        ("ver las interfaces de red", "ifconfig"),
        ("ver la puerta de enlace", "route -n get default"),
        ("ver los puertos abiertos", "lsof -iTCP -sTCP:LISTEN -n -P"),
        ("ver las conexiones activas", "lsof -i -n -P"),
        ("ver las redes wifi", "system_profiler SPAirPortDataType"),
        ("qué programa usa el puerto 8080", "sudo lsof -i :8080"),
        ("mi ip pública", "curl https://icanhazip.com"),
        ("haz ping a google.com", "ping -c 4 google.com"),
    ],
)
def test_mac(frase, esperado):
    assert comando(frase, MAC) == esperado


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("cuál es mi IP", "ifconfig"),
        ("ver las interfaces de red", "ifconfig"),
        ("ver la puerta de enlace", "ip route"),
        ("mi ip pública", "curl https://icanhazip.com"),
        ("descargar https://ejemplo.com/a.zip", "curl -LO https://ejemplo.com/a.zip"),
        ("conectar por ssh a pi@192.168.1.50", "ssh pi@192.168.1.50"),
    ],
)
def test_termux(frase, esperado):
    assert comando(frase, TERMUX) == esperado


@pytest.mark.parametrize(
    "frase, pista",
    [
        ("ver los puertos abiertos", "Termux"),
        ("qué programa usa el puerto 8080", "Termux"),
        ("ver las conexiones activas", "Termux"),
        ("ver las redes wifi", "Termux:API"),
    ],
)
def test_termux_explica_lo_que_no_se_puede(frase, pista):
    with pytest.raises(ErrorTraduccion) as error:
        traducir(frase, TERMUX)
    assert pista in str(error.value)


def test_root_no_necesita_sudo():
    assert comando("qué programa usa el puerto 8080", ROOT) == "lsof -i :8080"


# ---------------------------------------------------------------------------
# Peligro: compartir tu carpeta personal entera por la red
# ---------------------------------------------------------------------------


def test_compartir_la_carpeta_personal_pide_confirmacion():
    # En las pruebas la carpeta actual es /home/usuario (la carpeta personal).
    assert es_peligrosa("compartir esta carpeta por la web")
    assert es_peligrosa("comparte la carpeta ~ en la red", PROYECTO)
    assert es_peligrosa("comparte la carpeta / por la web", PROYECTO)
    assert es_peligrosa("comparte la carpeta .. en la red", PROYECTO)
    aviso = traducir("compartir esta carpeta por la web").aviso
    assert "Cualquiera en tu red" in aviso


def test_compartir_una_subcarpeta_no_pide_confirmacion():
    assert not es_peligrosa("comparte la carpeta fotos en la red")
    assert not es_peligrosa("compartir esta carpeta por la web", PROYECTO)
    assert not es_peligrosa("crea un servidor web en el puerto 9000", PROYECTO)


@pytest.mark.parametrize(
    "frase",
    [
        "cuál es mi IP",
        "mi ip pública",
        "tengo internet",
        "haz ping a google.com",
        "descargar https://ejemplo.com/foto.jpg",
        "ver la página ejemplo.com",
        "conectarme por ssh a usuario@servidor",
        "copiar notas.txt a usuario@servidor:/tmp por ssh",
        "ver los puertos abiertos",
    ],
)
def test_no_peligrosas(frase):
    assert not es_peligrosa(frase)


# ---------------------------------------------------------------------------
# Lo que NO es de esta categoría
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        # navegacion y archivos
        "ver archivos", "entrar en fotos", "volver atrás", "dónde estoy",
        "copiar a.txt a b.txt", "copiar notas.txt a copia.txt", "copia la carpeta fotos a copias",
        "entrar en servidor", "entrar en la carpeta servidor", "guardar notas.txt", "leer ejemplo.com",
        "mover a.txt a fotos", "borrar notas.txt", "ver notas.txt", "crear carpeta web",
        "buscar el archivo notas.txt", "cuánto ocupa la carpeta fotos", "ver el código de hola.py",
        "ver el código fuente de hola.c", "ver el texto de notas.txt", "ver el html de index.html",
        "ver el contenido de notas.txt",
        # texto, permisos, comprimir
        "buscar hola en notas.txt", "escribir hola en notas.txt", "añadir hola a notas.txt",
        "hacer ejecutable script.sh", "comprimir fotos", "descomprimir fotos.zip",
        # ejecutar
        "ejecutar hola.py", "ejecuta servidor.py", "abrir notas.txt",
        # sistema
        "ver procesos", "qué hora es", "espacio en disco", "nombre del equipo", "apagar el ordenador",
        "estado del servicio ssh", "reiniciar el servicio nginx",
        # paquetes y git
        "instalar vlc", "instalar curl", "actualizar el sistema", "subir los cambios",
        "descargar el repositorio https://github.com/usuario/proyecto", "clonar https://github.com/usuario/proyecto",
        "enviar los cambios al servidor",
        # la consola
        "ayuda", "ver el historial", "explica curl -LO",
    ],
)
def test_no_atrapa_frases_de_otros_temas(frase):
    assert not es_mia(frase), "%r no debería ser de red (es %s)" % (frase, regla_de(frase))


@pytest.mark.parametrize(
    "linea",
    [
        "ping google.com", "ping -c 4 8.8.8.8", "ssh pi@192.168.1.50", "scp a.txt pi@servidor:", "curl -I ejemplo.com",
        "curl https://icanhazip.com", "wget https://ejemplo.com/a.zip", "ip addr", "ip route", "hostname -I",
        "ss -tuln", "lsof -i :8080", "nslookup google.com", "traceroute google.com", "ifconfig",
        "python3 -m http.server 8000", "nmcli device wifi list",
    ],
)
def test_bash_de_verdad_no_se_traduce(linea):
    """Los comandos de bash se ejecutan tal cual: ninguna regla debe reinterpretarlos."""
    assert not es_mia(linea)


# ---------------------------------------------------------------------------
# Calidad de las reglas
# ---------------------------------------------------------------------------


def test_calidad_de_las_reglas():
    reglas = reglas_de("red")
    assert len(reglas) >= 15
    for regla in reglas:
        assert regla.id.startswith("red."), regla.id
        assert len(regla.ejemplos) >= 2, regla.id
        assert len(regla.descripcion) <= 90, regla.id
        assert regla.descripcion[0].isupper(), regla.id
        if regla.peligroso:
            assert regla.aviso, "%s es peligrosa pero no tiene aviso" % regla.id


# ---------------------------------------------------------------------------
# En la consola
# ---------------------------------------------------------------------------


def test_consola_ejecuta_sin_ensenar_el_codigo():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("cuál es mi ip") == 0
    assert ejecutor.comandos == [("hostname -I", True)]
    assert "hostname" not in salida.getvalue()


def test_consola_pregunta_como_no_descarga():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("cómo descargo https://ejemplo.com/a.zip") == 0
    assert ejecutor.comandos == []
    assert "descargar" in salida.getvalue()
    assert "curl" not in salida.getvalue()


def test_consola_compartir_carpeta_personal_se_puede_cancelar():
    consola, ejecutor, salida = consola_de_prueba(["n"])
    assert consola.procesar("compartir esta carpeta por la web") == 1
    assert ejecutor.comandos == []
    assert "Cualquiera en tu red" in salida.getvalue()


def test_consola_explica_que_descargar_no_instala():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("descargar vlc") == 1
    assert ejecutor.comandos == []
    assert "instalar" in salida.getvalue()
