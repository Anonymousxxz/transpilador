"""Ejecuta comandos de bash recordando la carpeta actual entre un comando y otro.

Cada comando se lanza con ``bash -c`` en la carpeta actual y con la terminal
conectada, así funcionan programas interactivos como ``nano``, ``top`` o
``python3``. ``cd`` se resuelve aquí mismo (un ``cd`` dentro de un proceso
hijo no cambiaría nada); para comandos compuestos como ``cd x && ls`` se
recoge la carpeta final con una ``trap`` al salir, y lo mismo con las
variables exportadas (``export X=1``, activar un entorno virtual...).
"""

from __future__ import annotations

import difflib
import glob
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from typing import Callable, Dict, List, Optional, Tuple

from .contexto import Contexto
from .normalizar import normalizar

__all__ = ["Ejecutor", "analizar_cd", "riesgo_catastrofico", "resolver_sin_distinguir"]

_OPERADORES = set(";&|<>()`\n")

# Comandos que pueden destrozar el sistema o tus datos de un golpe.
_CATASTROFICOS: List[Tuple["re.Pattern[str]", str]] = [
    (
        re.compile(
            r"\brm\s+(?:-{1,2}[\w-]+\s+)*-\w*[rR]\w*\s+(?:-{1,2}[\w-]+\s+)*"
            r"(?:/|/\*|~|~/|~/\*|\$HOME|\$HOME/|\$HOME/\*|\*|\.|\./|\./\*|\.\.|\.\./)(?:\s|$|;|&|\|)"
        ),
        "borrar de golpe todo el sistema, tu carpeta personal o todo lo de una carpeta",
    ),
    (re.compile(r"(?:^|[\s;&|])mkfs(?:\.\w+)?\s"), "formatear un disco (se pierde todo lo que tiene)"),
    (re.compile(r"\bdd\b[^;&|]*\bof=/dev/(?!null\b)"), "escribir directamente sobre un disco"),
    (re.compile(r":\s*\(\s*\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:"), "una 'bomba fork' que bloquea el ordenador"),
    (re.compile(r">\s*/dev/(?:sd[a-z]|nvme\d|hd[a-z]|vd[a-z]|mmcblk\d)"), "sobrescribir un disco entero"),
    (re.compile(r"\bchmod\s+(?:-\w+\s+)*-\w*R\w*\s+(?:-\w+\s+)*0?777\s+/(?:\s|$)"), "dar todos los permisos a todo el sistema"),
    (re.compile(r"\bchown\s+(?:-\w+\s+)*-\w*R\w*\s+(?:-\w+\s+)*\S+\s+/(?:\s|$)"), "cambiar el dueño de todo el sistema"),
]


def riesgo_catastrofico(comando: str) -> Optional[str]:
    """Si ``comando`` es de los que destrozan cosas, devuelve una explicación."""
    for patron, explicacion in _CATASTROFICOS:
        if patron.search(comando):
            return explicacion
    return None


def _tiene_operadores(comando: str) -> bool:
    """True si hay operadores de bash (; && | > $(...) ...) fuera de comillas."""
    comilla: Optional[str] = None
    escape = False
    for i, c in enumerate(comando):
        if escape:
            escape = False
            continue
        if c == "\\" and comilla != "'":
            escape = True
            continue
        if comilla:
            if c == comilla:
                comilla = None
            elif comilla == '"' and (c == "`" or (c == "$" and comando[i + 1 : i + 2] == "(")):
                return True
            continue
        if c in "'\"":
            comilla = c
            continue
        if c in _OPERADORES:
            return True
        if c == "$" and comando[i + 1 : i + 2] == "(":
            return True
    return comilla is not None


def analizar_cd(comando: str) -> Optional[List[str]]:
    """Si ``comando`` es un ``cd`` sencillo devuelve ``["cd"]`` o ``["cd", destino]``."""
    texto = comando.strip()
    if not (texto == "cd" or texto.startswith(("cd ", "cd\t"))):
        return None
    if _tiene_operadores(texto):
        return None
    try:
        partes = shlex.split(texto)
    except ValueError:
        return None
    if not partes or partes[0] != "cd" or len(partes) > 2:
        return None
    if len(partes) == 2 and partes[1].startswith("-") and partes[1] != "-":
        return None  # opciones como -P: que lo haga bash
    return partes


def resolver_sin_distinguir(ruta: str) -> Optional[str]:
    """Busca ``ruta`` ignorando mayúsculas y tildes ("musica" → "Música").

    Devuelve la ruta real solo si no hay dudas (una única coincidencia).
    """
    absoluta = os.path.isabs(ruta)
    actual = os.sep if absoluta else ""
    for parte in ruta.split(os.sep):
        if not parte:
            continue
        candidato = os.path.join(actual, parte) if actual else parte
        if os.path.exists(candidato):
            actual = candidato
            continue
        try:
            entradas = os.listdir(actual or ".")
        except OSError:
            return None
        objetivo = normalizar(parte)
        iguales = [e for e in entradas if normalizar(e) == objetivo]
        if len(iguales) != 1:
            return None
        actual = os.path.join(actual, iguales[0]) if actual else iguales[0]
    return actual if actual and os.path.exists(actual) else None


def _sugerir_carpetas(ruta: str) -> List[str]:
    padre, nombre = os.path.split(ruta)
    try:
        carpetas = [e for e in os.listdir(padre or ".") if os.path.isdir(os.path.join(padre, e))]
    except OSError:
        return []
    por_clave = {normalizar(c): c for c in carpetas}
    cercanas = difflib.get_close_matches(normalizar(nombre), list(por_clave), n=3, cutoff=0.6)
    return [por_clave[c] for c in cercanas]


# Variables que bash cambia por su cuenta y no hay que copiar de vuelta.
_VARIABLES_IGNORADAS = frozenset({"_", "SHLVL", "PWD", "OLDPWD", "TRANSPILADOR_PWD", "TRANSPILADOR_ENV"})


def _ignorar_variable(clave: str) -> bool:
    return clave in _VARIABLES_IGNORADAS or clave.startswith("BASH_FUNC_")


def _no_hacer_nada(_signum, _frame) -> None:
    """Mientras corre un comando, Ctrl+C lo recibe el comando, no la consola."""


def _funcion_transpilador() -> str:
    """Define ``transpilador`` dentro de bash (para «ejecuta juego.es»), aunque no esté instalado."""
    fuentes = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return 'transpilador() { PYTHONPATH=%s"${PYTHONPATH:+:$PYTHONPATH}" %s -m transpilador "$@"; }\n' % (
        shlex.quote(fuentes),
        shlex.quote(sys.executable),
    )


class Ejecutor:
    """Lanza comandos y mantiene la carpeta actual en ``ctx.cwd``."""

    def __init__(self, ctx: Contexto, escribir: Callable[[str], None] = print) -> None:
        self.ctx = ctx
        self.escribir = escribir
        self.anterior: Optional[str] = None
        self.bash = shutil.which("bash") or shutil.which("sh") or "/bin/sh"
        self._temporales: Optional[Tuple[str, str]] = None

    # -- carpeta actual -------------------------------------------------
    def _actualizar_cwd(self, nueva: str) -> None:
        if nueva == self.ctx.cwd:
            return
        self.anterior = self.ctx.cwd
        self.ctx.cwd = nueva
        os.environ["OLDPWD"] = self.anterior
        os.environ["PWD"] = nueva

    def _asegurar_cwd(self) -> None:
        """Si la carpeta actual ya no existe (se borró), sube hasta una que exista."""
        if os.path.isdir(self.ctx.cwd):
            return
        ruta = self.ctx.cwd
        while ruta and not os.path.isdir(ruta):
            nueva = os.path.dirname(ruta)
            if nueva == ruta:
                break
            ruta = nueva
        ruta = ruta if os.path.isdir(ruta) else self.ctx.home
        self.escribir("(La carpeta actual ya no existe; te llevo a %s)" % ruta)
        try:
            os.chdir(ruta)
        except OSError:
            pass
        self._actualizar_cwd(ruta)

    def cambiar_carpeta(self, destino: Optional[str], desde_espanol: bool = False, crudo: Optional[str] = None) -> int:
        """Hace el trabajo de ``cd`` dentro del propio transpilador."""
        if destino is None or destino == "":
            objetivo = self.ctx.home
            mostrado = "~"
        elif destino == "-":
            if not self.anterior:
                self.escribir("cd: no hay ninguna carpeta anterior todavía")
                return 1
            objetivo = self.anterior
            mostrado = objetivo
            self.escribir(objetivo)
        else:
            mostrado = destino
            objetivo = destino
            if crudo is None or crudo.lstrip().startswith("~"):
                objetivo = os.path.expanduser(objetivo)
            if "$" in objetivo and not (crudo or "").lstrip().startswith("'"):
                objetivo = os.path.expandvars(objetivo)
        if not os.path.isabs(objetivo):
            objetivo = os.path.join(self.ctx.cwd, objetivo)
        objetivo = os.path.normpath(objetivo)

        if not os.path.exists(objetivo) and any(c in objetivo for c in "*?["):
            coincidencias = [p for p in sorted(glob.glob(objetivo)) if os.path.isdir(p)]
            if len(coincidencias) == 1:
                objetivo = coincidencias[0]
            elif len(coincidencias) > 1:
                nombres = ", ".join(os.path.basename(p) for p in coincidencias[:5])
                self.escribir("Hay varias carpetas que coinciden: %s. Dime cuál." % nombres)
                return 1

        if not os.path.exists(objetivo) and desde_espanol:
            corregido = resolver_sin_distinguir(objetivo)
            if corregido and os.path.isdir(corregido):
                self.escribir(
                    "(He entrado en '%s'. Ojo: en la terminal las mayúsculas y las tildes cuentan.)"
                    % os.path.basename(corregido)
                )
                objetivo = corregido

        if not os.path.exists(objetivo):
            self.escribir("No existe la carpeta «%s»." % mostrado)
            sugerencias = _sugerir_carpetas(objetivo)
            if sugerencias:
                self.escribir("¿Quisiste decir: %s?" % ", ".join(sugerencias))
            return 1
        if not os.path.isdir(objetivo):
            self.escribir("«%s» es un archivo, no una carpeta." % mostrado)
            return 1
        try:
            os.chdir(objetivo)
        except PermissionError:
            self.escribir("No tienes permiso para entrar en «%s»." % mostrado)
            return 1
        except OSError as error:
            self.escribir("No puedo entrar en «%s» (%s)." % (mostrado, error.strerror or error))
            return 1
        self._actualizar_cwd(objetivo)
        return 0

    # -- ejecución ---------------------------------------------------------
    def ejecutar(self, comando: str, desde_espanol: bool = False) -> int:
        """Ejecuta ``comando`` y devuelve su código de salida (0 = todo bien)."""
        self._asegurar_cwd()
        partes = analizar_cd(comando)
        if partes is not None:
            destino = partes[1] if len(partes) > 1 else None
            crudo = comando.strip()[2:].strip() or None
            return self.cambiar_carpeta(destino, desde_espanol=desde_espanol, crudo=crudo)
        return self._bash(comando)

    def _archivos_temporales(self) -> Optional[Tuple[str, str]]:
        """Dos archivos temporales: carpeta final y variables de entorno finales."""
        if self._temporales is None:
            try:
                fd1, ruta_pwd = tempfile.mkstemp(prefix="transpilador-", suffix=".pwd")
                os.close(fd1)
                fd2, ruta_env = tempfile.mkstemp(prefix="transpilador-", suffix=".env")
                os.close(fd2)
            except OSError:
                return None
            self._temporales = (ruta_pwd, ruta_env)
        return self._temporales

    def _bash(self, comando: str) -> int:
        temporales = self._archivos_temporales()
        entorno = dict(os.environ)
        antes = dict(entorno)
        if re.search(r"\btranspilador\b", comando):
            comando = _funcion_transpilador() + comando
        guion = comando
        if temporales:
            try:
                for ruta in temporales:
                    with open(ruta, "w"):
                        pass
                # Al terminar, bash apunta dónde se ha quedado y sus variables
                # exportadas: así "cd x && ls", "export X=1" o activar un
                # entorno virtual se mantienen para el siguiente comando.
                guion = (
                    "trap 'command pwd > \"$TRANSPILADOR_PWD\" 2>/dev/null; "
                    "command env -0 > \"$TRANSPILADOR_ENV\" 2>/dev/null' EXIT\n" + comando
                )
                entorno["TRANSPILADOR_PWD"], entorno["TRANSPILADOR_ENV"] = temporales
            except OSError:
                temporales = None

        previo = None
        en_hilo_principal = threading.current_thread() is threading.main_thread()
        if en_hilo_principal:
            previo = signal.signal(signal.SIGINT, _no_hacer_nada)
        try:
            proceso = subprocess.run([self.bash, "-c", guion], cwd=self.ctx.cwd, env=entorno)
            codigo = proceso.returncode
        except FileNotFoundError:
            self.escribir("No encuentro bash en este sistema.")
            return 127
        except OSError as error:
            self.escribir("No he podido ejecutar el comando: %s" % (error.strerror or error))
            return 126
        finally:
            if en_hilo_principal and previo is not None:
                signal.signal(signal.SIGINT, previo)
        if codigo < 0:
            codigo = 128 - codigo
        if codigo == 130:  # interrumpido con Ctrl+C: como bash, salto de línea
            self.escribir("")
        if temporales:
            self._leer_entorno(temporales[1], antes)
            self._leer_pwd(temporales[0])
        return codigo

    def _leer_pwd(self, ruta_pwd: str) -> None:
        try:
            with open(ruta_pwd, encoding="utf-8", errors="replace") as archivo:
                nueva = archivo.read().strip()
        except OSError:
            return
        if nueva and nueva != self.ctx.cwd and os.path.isdir(nueva):
            try:
                os.chdir(nueva)
            except OSError:
                return
            self._actualizar_cwd(nueva)

    def _leer_entorno(self, ruta_env: str, antes: Dict[str, str]) -> None:
        """Aplica a este proceso los cambios de variables que hizo el comando."""
        try:
            with open(ruta_env, "rb") as archivo:
                datos = archivo.read()
        except OSError:
            return
        nuevo: Dict[str, str] = {}
        for trozo in datos.split(b"\0"):
            if b"=" not in trozo:
                continue
            clave, valor = trozo.split(b"=", 1)
            nuevo[os.fsdecode(clave)] = os.fsdecode(valor)
        if not nuevo:  # "env -0" no está disponible o el comando hizo exec
            return
        for clave, valor in nuevo.items():
            if not _ignorar_variable(clave) and antes.get(clave) != valor:
                os.environ[clave] = valor
        for clave in antes:
            if clave not in nuevo and not _ignorar_variable(clave):
                os.environ.pop(clave, None)

    def cerrar(self) -> None:
        """Borra los archivos temporales."""
        if self._temporales:
            for ruta in self._temporales:
                try:
                    os.unlink(ruta)
                except OSError:
                    pass
            self._temporales = None
