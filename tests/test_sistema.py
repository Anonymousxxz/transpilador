"""Pruebas de las reglas de «Sistema y procesos» (reglas/sistema.py)."""

import pytest

from transpilador.motor import ErrorTraduccion
from transpilador.reglas import reglas_de

from util import comando, consola_de_prueba, ctx, es_peligrosa, regla_de, traducir

MAC = ctx(sistema="mac")
TERMUX = ctx(sistema="termux", gestor="pkg")
ROOT = ctx(es_root=True)


def es_mia(frase):
    return (regla_de(frase) or "").startswith("sistema.")


# ---------------------------------------------------------------------------
# Muchas formas de decir lo mismo: (frase, comando, regla)
# ---------------------------------------------------------------------------

CASOS = [
    # procesos
    ("ver procesos", "ps aux", "procesos"),
    ("lista los procesos", "ps aux", "procesos"),
    ("muéstrame todos los procesos del sistema", "ps aux", "procesos"),
    ("qué procesos hay en marcha", "ps aux", "procesos"),
    ("qué se está ejecutando", "ps aux", "procesos"),
    ("Ver los programas abiertos", "ps aux", "procesos"),
    ("procesos", "ps aux", "procesos"),
    ("ver lo que se está ejecutando", "ps aux", "procesos"),
    ("ver mis procesos", "ps ux", "mis_procesos"),
    ("mis procesos", "ps ux", "mis_procesos"),
    ("buscar el proceso firefox", "pgrep -a firefox", "buscar_proceso"),
    ("busca el proceso llamado nginx", "pgrep -a nginx", "buscar_proceso"),
    ("buscar python3 en los procesos", "pgrep -a python3", "buscar_proceso"),
    ("¿sigue abierto chrome?", "pgrep -a chrome", "buscar_proceso"),
    ("¿está firefox en marcha?", "pgrep -a firefox", "buscar_proceso"),
    ("qué pid tiene firefox", "pgrep -a firefox", "buscar_proceso"),
    ("pid de sshd", "pgrep -a sshd", "buscar_proceso"),
    ("ver los procesos en tiempo real", "top", "monitor"),
    ("abre el monitor del sistema", "top", "monitor"),
    ("abrir el gestor de tareas", "top", "monitor"),
    ("ver el uso de la CPU", "top", "monitor"),
    ("qué consume más cpu", "top", "monitor"),
    ("¿por qué va lento el ordenador?", "top", "monitor"),
    ("qué se come la ram", "top -o %MEM", "consumo_memoria"),
    ("qué programas consumen más memoria", "top -o %MEM", "consumo_memoria"),
    ("ver los procesos que más memoria usan", "top -o %MEM", "consumo_memoria"),
    # cerrar procesos
    ("mata el proceso 1234", "kill 1234", "cerrar_proceso"),
    ("matar 1234", "kill 1234", "cerrar_proceso"),
    ("para el proceso 1234", "kill 1234", "cerrar_proceso"),
    ("cierra el proceso número 77", "kill 77", "cerrar_proceso"),
    ("elimina el proceso 555", "kill 555", "cerrar_proceso"),
    ("finaliza el proceso con pid 31", "kill 31", "cerrar_proceso"),
    ("cierra firefox", "pkill firefox", "cerrar_programa"),
    ("cerrar el programa firefox", "pkill firefox", "cerrar_programa"),
    ("mata a firefox", "pkill firefox", "cerrar_programa"),
    ("acaba con chrome", "pkill chrome", "cerrar_programa"),
    ("detén la aplicación gedit", "pkill gedit", "cerrar_programa"),
    ("cierra todos los procesos de chrome", "pkill chrome", "cerrar_programa"),
    ("borra el proceso firefox", "pkill firefox", "cerrar_programa"),
    ("mata firefox a la fuerza", "pkill -9 firefox", "forzar_cierre"),
    ("mata a la fuerza el proceso 999", "kill -9 999", "forzar_cierre"),
    ("forzar el cierre del proceso 123", "kill -9 123", "forzar_cierre"),
    ("forzar cierre de firefox", "pkill -9 firefox", "forzar_cierre"),
    ("cierra firefox por la fuerza", "pkill -9 firefox", "forzar_cierre"),
    # disco y memoria
    ("espacio en disco", "df -h", "disco"),
    ("cuánto espacio me queda", "df -h", "disco"),
    ("cuanto espacio libre hay en el disco", "df -h", "disco"),
    ("ver el espacio libre", "df -h", "disco"),
    ("cuánto disco me queda", "df -h", "disco"),
    ("cuánto ocupa el disco duro", "df -h", "disco"),
    ("ver los discos", "df -h", "disco"),
    ("ver el disco duro", "df -h", "disco"),
    ("memoria", "free -h", "memoria"),
    ("ver la ram", "free -h", "memoria"),
    ("cuánta memoria tengo", "free -h", "memoria"),
    ("cuanta ram me queda", "free -h", "memoria"),
    ("dime la memoria libre", "free -h", "memoria"),
    ("consumo de memoria", "free -h", "memoria"),
    # el equipo
    ("cuanto tiempo lleva el equipo encendido", "uptime", "tiempo_encendido"),
    ("desde cuándo está encendido el servidor", "uptime", "tiempo_encendido"),
    ("tiempo encendido", "uptime", "tiempo_encendido"),
    ("cuánto lleva encendido", "uptime", "tiempo_encendido"),
    ("hace cuánto que se encendió el ordenador", "uptime", "tiempo_encendido"),
    ("cuándo se reinició el equipo", "uptime", "tiempo_encendido"),
    ("uptime del servidor", "uptime", "tiempo_encendido"),
    ("quien soy yo", "whoami", "quien_soy"),
    ("dime quién soy", "whoami", "quien_soy"),
    ("qué usuario soy", "whoami", "quien_soy"),
    ("con qué usuario he entrado", "whoami", "quien_soy"),
    ("cuál es mi usuario", "whoami", "quien_soy"),
    ("ver mi id", "id", "id_usuario"),
    ("dime mi uid", "id", "id_usuario"),
    ("mi id de usuario", "id", "id_usuario"),
    ("en qué grupos estoy", "groups", "grupos"),
    ("mis grupos", "groups", "grupos"),
    ("quién más está conectado", "who", "conectados"),
    ("qué usuarios están conectados", "who", "conectados"),
    ("qué hora tienes", "date", "fecha"),
    ("dime qué hora es", "date", "fecha"),
    ("a qué día estamos", "date", "fecha"),
    ("a cuántos estamos", "date", "fecha"),
    ("en qué año estamos", "date", "fecha"),
    ("hora", "date", "fecha"),
    ("fecha", "date", "fecha"),
    ("dime la fecha y la hora", "date", "fecha"),
    ("calendario", "cal", "calendario"),
    ("ver el calendario del año 2027", "cal 2027", "calendario"),
    ("calendario 2031", "cal 2031", "calendario"),
    ("calendario de este año", "cal -y", "calendario_anio"),
    ("ver el calendario del año completo", "cal -y", "calendario_anio"),
    ("info del sistema", "uname -a", "info"),
    ("versión del núcleo", "uname -a", "info"),
    ("qué versión de Ubuntu tengo", "cat /etc/os-release", "version_so"),
    ("que distro uso", "cat /etc/os-release", "version_so"),
    ("qué ubuntu tengo", "cat /etc/os-release", "version_so"),
    ("qué sistema operativo tiene el ordenador", "cat /etc/os-release", "version_so"),
    ("dime el nombre del sistema operativo", "cat /etc/os-release", "version_so"),
    ("nombre del equipo", "hostname", "nombre_equipo"),
    ("dime el hostname", "hostname", "nombre_equipo"),
    ("procesador", "lscpu", "cpu"),
    ("qué cpu tiene el portátil", "lscpu", "cpu"),
    ("cuántos núcleos tiene el ordenador", "nproc", "nucleos"),
    ("cuantos cores hay", "nproc", "nucleos"),
    ("arquitectura", "uname -m", "arquitectura"),
    # variables de entorno
    ("variables de entorno", "env", "variables"),
    ("ver el entorno", "env", "variables"),
    ("qué variables hay", "env", "variables"),
    ("ver la variable PATH", 'echo "$PATH"', "ver_variable"),
    ("valor de HOME", 'echo "$HOME"', "ver_variable"),
    ("cuánto vale HOME", 'echo "$HOME"', "ver_variable"),
    ("cuánto vale $EDITOR", 'echo "$EDITOR"', "ver_variable"),
    ("qué contiene la variable SHELL", 'echo "$SHELL"', "ver_variable"),
    ("ver la variable de entorno LANG", 'echo "$LANG"', "ver_variable"),
    ("ver el path", 'echo "$PATH"', "path"),
    ("path", 'echo "$PATH"', "path"),
    ("en qué carpetas busca los programas", 'echo "$PATH"', "path"),
    ("crear la variable X con el valor 5", "export X=5", "crear_variable"),
    ("crea una variable API_URL con valor https://ejemplo.com/api", "export API_URL=https://ejemplo.com/api",
     "crear_variable"),
    ("pon la variable EDITOR a vim", "export EDITOR=vim", "crear_variable"),
    ("cambia la variable LANG a es_ES.UTF-8", "export LANG=es_ES.UTF-8", "crear_variable"),
    ("la variable MODO vale pruebas", "export MODO=pruebas", "crear_variable"),
    ("define la variable RUTA = $HOME/proyectos", 'export RUTA="$HOME/proyectos"', "crear_variable"),
    ("crea la variable SALUDO con valor hola mundo", "export SALUDO='hola mundo'", "crear_variable"),
    ("exporta la variable PATH igual a ~/bin:$PATH", "export PATH=~/bin:$PATH", "crear_variable"),
    ("crear la variable VACIA=", "export VACIA=", "crear_variable"),
    ("borrar la variable X", "unset X", "borrar_variable"),
    ("borra la variable $PROXY", "unset PROXY", "borrar_variable"),
    ("añade la carpeta . al path", 'export PATH="$PATH:$HOME"', "anadir_path"),
    ("añadir al path la carpeta /usr/local/go/bin", 'export PATH="$PATH:/usr/local/go/bin"', "anadir_path"),
    ("mete ~/.local/bin en el path", 'export PATH="$PATH:$HOME/.local/bin"', "anadir_path"),
    ("añadir $HOME/bin al PATH", 'export PATH="$PATH:$HOME/bin"', "anadir_path"),
    ('añadir "mis programas" al path', 'export PATH="$PATH:$HOME/mis programas"', "anadir_path"),
    # pantalla, apagar, esperar
    ("limpia", "clear", "limpiar"),
    ("borra todo lo de la pantalla", "clear", "limpiar"),
    ("despeja la consola", "clear", "limpiar"),
    ("apagar", "sudo shutdown -h now", "apagar"),
    ("apaga el móvil", "sudo shutdown -h now", "apagar"),
    ("apaga el ordenador ya", "sudo shutdown -h now", "apagar"),
    ("apágalo", "sudo shutdown -h now", "apagar"),
    ("apagar el pc dentro de 30 minutos", "sudo shutdown -h +30", "apagar"),
    ("apaga el equipo en dos horas", "sudo shutdown -h +120", "apagar"),
    ("programa el apagado dentro de 15 minutos", "sudo shutdown -h +15", "apagar"),
    ("cancela el apagado", "sudo shutdown -c", "cancelar_apagado"),
    ("cancelar el reinicio programado", "sudo shutdown -c", "cancelar_apagado"),
    ("reiniciar", "sudo reboot", "reiniciar"),
    ("reinicia el ordenador ahora", "sudo reboot", "reiniciar"),
    ("reinícialo", "sudo reboot", "reiniciar"),
    ("espera 3 segundos", "sleep 3", "esperar"),
    ("espera un segundo", "sleep 1", "esperar"),
    ("espera un minuto", "sleep 60", "esperar"),
    ("espera 5", "sleep 5", "esperar"),
    ("haz una pausa de 2 segundos", "sleep 2", "esperar"),
    ("esperar 1 hora", "sleep 3600", "esperar"),
    ("pausa de 3 segundos", "sleep 3", "esperar"),
    ("espera durante 2 minutos", "sleep 120", "esperar"),
    # programas y ayuda
    ("dónde está el programa python3", "which python3", "donde_esta"),
    ("donde está instalado git", "which git", "donde_esta"),
    ("ruta del comando ls", "which ls", "donde_esta"),
    ("manual de ls", "man ls", "manual"),
    ("leer el manual de git", "man git", "manual"),
    ("opciones de ls", "ls --help", "ayuda_rapida"),
    ("dime las opciones de git", "git --help", "ayuda_rapida"),
    ("ver la ayuda de git push", "git push --help", "ayuda_rapida"),
    # servicios
    ("qué servicios hay", "systemctl list-units --type=service", "servicios"),
    ("lista de servicios", "systemctl list-units --type=service", "servicios"),
    ("servicios activos", "systemctl list-units --type=service", "servicios"),
    ("estado del servicio ssh", "systemctl status ssh", "servicio_estado"),
    ("comprueba el servicio cron", "systemctl status cron", "servicio_estado"),
    ("está funcionando el servicio apache2", "systemctl status apache2", "servicio_estado"),
    ("pon en marcha el servicio cups", "sudo systemctl start cups", "servicio_iniciar"),
    ("levanta el servicio postgresql", "sudo systemctl start postgresql", "servicio_iniciar"),
    ("detener el servicio docker", "sudo systemctl stop docker", "servicio_parar"),
    ("apaga el servicio bluetooth", "sudo systemctl stop bluetooth", "servicio_parar"),
    ("desactiva el servicio bluetooth", "sudo systemctl stop bluetooth", "servicio_parar"),
    ("reinicia el servicio docker", "sudo systemctl restart docker", "servicio_reiniciar"),
    ("habilita el servicio docker para siempre", "sudo systemctl enable docker", "servicio_habilitar"),
    ("activa el servicio ssh cada vez que arranque el ordenador", "sudo systemctl enable ssh", "servicio_habilitar"),
    ("desactiva el servicio cups al inicio", "sudo systemctl disable cups", "servicio_deshabilitar"),
    # contraseña
    ("pon una contraseña nueva", "passwd", "contrasena"),
    ("nueva contraseña", "passwd", "contrasena"),
]


@pytest.mark.parametrize("frase, esperado, regla", CASOS, ids=[c[0] for c in CASOS])
def test_formas_de_decirlo(frase, esperado, regla):
    assert regla_de(frase) == "sistema." + regla
    assert comando(frase) == esperado


def test_cortesia_y_signos():
    assert comando("¿Me puedes decir qué hora es, por favor?") == "date"
    assert comando("oye, cuánta memoria me queda?") == "free -h"
    assert comando("quiero saber la hora") == "date"
    assert comando("MATA EL PROCESO 1234") == "kill 1234"


# ---------------------------------------------------------------------------
# Nombres con espacios, comillas y símbolos
# ---------------------------------------------------------------------------


def test_nombres_raros_se_citan():
    assert comando("matar 'mi programa'") == "pkill 'mi programa'"
    assert comando('busca el proceso "mi programa"') == "pgrep -a 'mi programa'"
    # Los comodines no se dejan sueltos: bash los cambiaría por archivos.
    assert comando("cerrar fire*") == "pkill 'fire*'"
    assert comando("busca el proceso fire*") == "pgrep -a 'fire*'"


def test_scripts_y_documentos():
    # Un script corre como "python3 servidor.py": se busca en la orden completa (-f).
    assert comando("cerrar servidor.py") == "pkill -f servidor.py"
    assert comando("mata el programa bot.js") == "pkill -f bot.js"
    assert comando("forzar el cierre de bot.py") == "pkill -9 -f bot.py"
    assert comando("busca el proceso servidor.py") == "pgrep -af servidor.py"
    assert comando("¿está abierto notas.txt?") == "pgrep -af notas.txt"
    assert comando("busca el proceso servidor.py", MAC) == "pgrep -lf servidor.py"
    # Un nombre con punto que no es un archivo conocido se busca tal cual.
    assert comando("cerrar python3.11") == "pkill python3.11"
    # Los documentos no son programas.
    with pytest.raises(ErrorTraduccion) as error:
        traducir("cerrar notas.txt")
    assert "no un programa" in str(error.value)
    with pytest.raises(ErrorTraduccion):
        traducir("mata foto.jpg a la fuerza")


def test_valores_de_variables_se_citan():
    assert comando('define la variable SALUDO como "hola mundo"') == "export SALUDO='hola mundo'"
    assert comando("crea la variable FRASE con valor it's") == "export FRASE='it'\"'\"'s'"
    assert comando("crea la variable X con valor $(rm -rf ~)") == "export X='$(rm -rf ~)'"


def test_variables_conocidas_en_minusculas():
    assert comando("ver la variable path") == 'echo "$PATH"'
    assert comando("ver la variable home") == 'echo "$HOME"'
    # Las demás se respetan tal cual (bash distingue mayúsculas).
    assert comando("ver la variable mivar") == 'echo "$mivar"'
    assert comando("ver la variable ${EDITOR}") == 'echo "$EDITOR"'


@pytest.mark.parametrize(
    "frase",
    [
        "ver la variable 1abc",
        "cuánto vale la variable mi-variable",
        "crear la variable 2X con valor 3",
        "borrar la variable a.b",
        "crea la variable SOLO",
        "cuánto vale el dólar",
    ],
)
def test_nombres_de_variable_invalidos(frase):
    with pytest.raises(ErrorTraduccion):
        traducir(frase)


def test_anadir_path_rechaza_rutas_raras():
    with pytest.raises(ErrorTraduccion):
        traducir("añadir a:b al path")
    with pytest.raises(ErrorTraduccion):
        traducir('añadir "a$b" al path')


def test_anadir_path_usa_rutas_completas():
    proyecto = ctx(cwd="/home/usuario/proyecto")
    assert comando("añadir bin al path", proyecto) == 'export PATH="$PATH:$HOME/proyecto/bin"'
    assert comando("añadir .. al path", proyecto) == 'export PATH="$PATH:$HOME"'
    fuera = ctx(cwd="/opt/app")
    assert comando("añadir bin al path", fuera) == 'export PATH="$PATH:/opt/app/bin"'


@pytest.mark.parametrize(
    "frase, pista",
    [
        ("cerrar la terminal", "salir"),
        ("cerrar sesión", "salir"),
        ("cerrar el transpilador", "salir"),
        ("cerrar el programa", "cerrar firefox"),
        ("matar el proceso", "PID"),
        ("cierra todo", "cerrar firefox"),
        ("cierra la ventana", "programas enteros"),
        ("forzar el cierre del programa", "cerrar firefox"),
        ("detener el servidor", "Ctrl+C"),
    ],
)
def test_cerrar_cosas_que_no_son_programas(frase, pista):
    with pytest.raises(ErrorTraduccion) as error:
        traducir(frase)
    assert pista in str(error.value)


def test_nombres_que_parecen_opciones():
    with pytest.raises(ErrorTraduccion):
        traducir("cerrar -9")
    with pytest.raises(ErrorTraduccion):
        traducir("manual de -k")
    with pytest.raises(ErrorTraduccion):
        traducir("estado del servicio -a")


# ---------------------------------------------------------------------------
# Otros sistemas: macOS, Termux y usuario root
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("buscar el proceso firefox", "pgrep -l firefox"),
        ("ver los procesos en tiempo real", "top -o cpu"),
        ("qué está consumiendo tanta memoria", "top -o mem"),
        ("ver la memoria", "top -l 1 | grep PhysMem"),
        ("qué versión de macOS tengo", "sw_vers"),
        ("qué procesador tengo", "sysctl -n machdep.cpu.brand_string"),
        ("cuántos núcleos tengo", "sysctl -n hw.ncpu"),
        ("apagar el mac", "sudo shutdown -h now"),
        ("reiniciar el mac", "sudo reboot"),
        ("cancelar el apagado", "sudo killall shutdown"),
        ("ver procesos", "ps aux"),
        ("espacio en disco", "df -h"),
    ],
)
def test_mac(frase, esperado):
    assert comando(frase, MAC) == esperado


@pytest.mark.parametrize(
    "frase, esperado",
    [
        ("qué sistema operativo tengo", "termux-info"),
        ("ver la memoria", "free -h"),
        ("buscar el proceso python", "pgrep -a python"),
        ("ver los procesos en tiempo real", "top"),
        ("qué procesador tengo", "lscpu"),
        ("cuántos núcleos tengo", "nproc"),
    ],
)
def test_termux(frase, esperado):
    assert comando(frase, TERMUX) == esperado


@pytest.mark.parametrize(
    "frase",
    ["apagar el móvil", "reiniciar", "cancelar el apagado", "apaga en 5 minutos"],
)
def test_termux_no_puede_apagar(frase):
    with pytest.raises(ErrorTraduccion) as error:
        traducir(frase, TERMUX)
    assert "Termux" in str(error.value)


@pytest.mark.parametrize(
    "frase",
    [
        "ver los servicios",
        "estado del servicio ssh",
        "iniciar el servicio ssh",
        "parar el servicio ssh",
        "reiniciar el servicio ssh",
        "habilitar el servicio ssh",
        "deshabilitar el servicio ssh",
    ],
)
def test_servicios_solo_en_linux(frase):
    with pytest.raises(ErrorTraduccion) as error_mac:
        traducir(frase, MAC)
    assert "En macOS" in str(error_mac.value)
    with pytest.raises(ErrorTraduccion) as error_termux:
        traducir(frase, TERMUX)
    assert "En Termux" in str(error_termux.value)


def test_root_no_necesita_sudo():
    assert comando("apagar el ordenador", ROOT) == "shutdown -h now"
    assert comando("reiniciar", ROOT) == "reboot"
    assert comando("reinicia en 2 minutos", ROOT) == "shutdown -r +2"
    assert comando("cancelar el apagado", ROOT) == "shutdown -c"
    assert comando("iniciar el servicio ssh", ROOT) == "systemctl start ssh"
    assert comando("parar el servicio nginx", ROOT) == "systemctl stop nginx"
    # Ver el estado nunca necesita sudo.
    assert comando("estado del servicio ssh") == "systemctl status ssh"


# ---------------------------------------------------------------------------
# Peligro: lo que mata, apaga o detiene pide confirmación
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        "matar el proceso 1234",
        "cerrar firefox",
        "forzar el cierre de firefox",
        "matar el proceso 99 a la fuerza",
        "apagar el ordenador",
        "apaga en 10 minutos",
        "reiniciar el ordenador",
        "parar el servicio nginx",
        "reiniciar el servicio nginx",
        "deshabilitar el servicio ssh",
        "borrar la variable PATH",
        "borra la variable home",
    ],
)
def test_peligrosas(frase):
    assert es_peligrosa(frase)


@pytest.mark.parametrize(
    "frase",
    [
        "ver procesos",
        "buscar el proceso firefox",
        "ver los procesos en tiempo real",
        "ver la memoria",
        "qué hora es",
        "crear la variable X con valor 1",
        "borrar la variable SALUDO",
        "limpiar pantalla",
        "cancelar el apagado",
        "esperar 5 segundos",
        "estado del servicio ssh",
        "iniciar el servicio ssh",
        "habilitar el servicio ssh",
        "cambiar mi contraseña",
    ],
)
def test_no_peligrosas(frase):
    assert not es_peligrosa(frase)


def test_avisos_nombran_lo_que_se_va_a_cerrar():
    assert "1234" in traducir("matar el proceso 1234").aviso
    assert "firefox" in traducir("cerrar firefox").aviso
    assert "gedit" in traducir("forzar el cierre de gedit").aviso
    assert "nginx" in traducir("parar el servicio nginx").aviso
    assert "cups" in traducir("deshabilitar el servicio cups").aviso
    assert "PATH" in traducir("borrar la variable PATH").aviso
    assert "apagar" in traducir("apagar el ordenador").aviso


# ---------------------------------------------------------------------------
# Lo que NO es de esta categoría
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "frase",
    [
        # navegacion
        "ver archivos", "entrar en fotos", "volver atrás", "dónde estoy", "ir a casa",
        "ver los archivos ordenados por fecha",
        # archivos
        "crear carpeta fotos", "borrar notas.txt", "borra la carpeta fotos", "copiar a.txt a b.txt",
        "mover a.txt a fotos", "ver notas.txt", "editar notas.txt", "cuánto ocupa la carpeta fotos",
        "buscar archivos .txt", "buscar el archivo notas.txt", "información de notas.txt",
        "ver la fecha de notas.txt", "vaciar notas.txt", "dónde está notas.txt",
        # texto
        "buscar hola en notas.txt", "escribir hola en notas.txt", "añadir hola a notas.txt",
        "contar las líneas de notas.txt",
        # permisos
        "ver los permisos de notas.txt", "hacer ejecutable script.sh", "cambiar el dueño de notas.txt a pepe",
        # comprimir y ejecutar
        "comprimir fotos", "descomprimir fotos.zip", "ejecutar hola.py", "ejecuta .py", "abrir notas.txt",
        "iniciar python3", "arrancar servidor.py",
        # paquetes y git
        "instalar vlc", "desinstalar vlc", "actualizar el sistema", "buscar el paquete vlc",
        "crear un entorno virtual", "activar el entorno virtual", "desactivar el entorno virtual",
        "ver el estado del repositorio", "subir los cambios",
        # la consola
        "ayuda", "ver el historial", "explica ls -la",
    ],
)
def test_no_atrapa_frases_de_otros_temas(frase):
    assert not es_mia(frase), "%r no debería ser de sistema (es %s)" % (frase, regla_de(frase))


@pytest.mark.parametrize(
    "linea",
    [
        "ps aux", "kill 1234", "kill -9 1234", "pkill firefox", "top", "df -h", "free -h", "uptime",
        "whoami", "id", "groups", "who", "date", "cal", "cal 2030", "uname -a", "hostname", "env",
        "echo $HOME", "export X=1", "unset X", "clear", "sudo shutdown now", "sudo reboot", "sleep 5",
        "which python3", "man ls", "ls --help", "systemctl status ssh", "passwd", "lscpu", "nproc",
    ],
)
def test_bash_de_verdad_no_se_traduce(linea):
    """Los comandos de bash se ejecutan tal cual: ninguna regla debe reinterpretarlos."""
    assert not es_mia(linea)


# ---------------------------------------------------------------------------
# Calidad de las reglas
# ---------------------------------------------------------------------------


def test_calidad_de_las_reglas():
    reglas = reglas_de("sistema")
    assert len(reglas) >= 30
    for regla in reglas:
        assert regla.id.startswith("sistema."), regla.id
        assert len(regla.ejemplos) >= 2, regla.id
        assert len(regla.descripcion) <= 90, regla.id
        assert regla.descripcion[0].isupper(), regla.id
        if regla.peligroso:
            assert regla.aviso, "%s es peligrosa pero no tiene aviso" % regla.id


# ---------------------------------------------------------------------------
# En la consola
# ---------------------------------------------------------------------------


def test_consola_pide_confirmacion_para_apagar():
    consola, ejecutor, salida = consola_de_prueba([""])
    assert consola.procesar("apagar el ordenador") == 1
    assert ejecutor.comandos == []
    assert "Vas a apagar el equipo" in salida.getvalue()


def test_consola_cierra_un_programa_si_confirmas():
    consola, ejecutor, salida = consola_de_prueba(["s"])
    consola.procesar("cierra firefox")
    assert ejecutor.comandos == [("pkill firefox", True)]
    assert "cierra firefox" in salida.getvalue()  # se repite lo que pediste...
    assert "pkill" not in salida.getvalue()  # ...no el comando


def test_consola_pregunta_como_no_ejecuta():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("cómo apago el ordenador") == 0
    assert ejecutor.comandos == []
    assert "apagar el ordenador" in salida.getvalue()
    assert "shutdown" not in salida.getvalue()


def test_consola_ejecuta_sin_ensenar_el_codigo():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("qué hora es") == 0
    assert ejecutor.comandos == [("date", True)]
    assert salida.getvalue() == ""


def test_consola_explica_el_error():
    consola, ejecutor, salida = consola_de_prueba()
    assert consola.procesar("cerrar la terminal") == 1
    assert ejecutor.comandos == []
    assert "salir" in salida.getvalue()
