"""Información sobre el sistema donde se ejecuta el transpilador.

Las reglas la usan para generar el comando correcto en cada sistema
(por ejemplo ``apt`` en Ubuntu, ``pkg`` en Termux o ``brew`` en macOS).
"""

from __future__ import annotations

import getpass
import os
import shutil
import socket
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

__all__ = ["Contexto", "detectar_sistema", "detectar_gestor"]

# Gestores de paquetes de Linux, en orden de preferencia.
GESTORES_LINUX = ("apt", "dnf", "yum", "pacman", "zypper", "apk", "xbps-install", "emerge")


def detectar_sistema() -> str:
    """Devuelve ``"termux"``, ``"mac"``, ``"linux"`` u ``"otro"``."""
    prefijo = os.environ.get("PREFIX", "")
    if "com.termux" in prefijo or os.path.isdir("/data/data/com.termux/files/usr"):
        return "termux"
    if sys.platform == "darwin":
        return "mac"
    if sys.platform.startswith("linux"):
        return "linux"
    return "otro"


def detectar_gestor(sistema: str) -> Optional[str]:
    """Devuelve el gestor de paquetes disponible (``apt``, ``pkg``, ``brew``...)."""
    if sistema == "termux":
        return "pkg"
    if sistema == "mac":
        return "brew" if shutil.which("brew") else None
    for gestor in GESTORES_LINUX:
        if shutil.which(gestor):
            return gestor
    return None


def _usuario() -> str:
    try:
        return getpass.getuser()
    except Exception:  # pragma: no cover - depende del sistema
        return os.environ.get("USER") or os.environ.get("LOGNAME") or "usuario"


def _equipo() -> str:
    try:
        return socket.gethostname().split(".")[0] or "equipo"
    except Exception:  # pragma: no cover
        return "equipo"


def _es_root() -> bool:
    geteuid = getattr(os, "geteuid", None)
    return bool(geteuid and geteuid() == 0)


@dataclass
class Contexto:
    """Estado compartido: carpeta actual, sistema, gestor de paquetes...

    ``cwd`` cambia cuando el usuario entra en otra carpeta.
    ``extra`` sirve para datos de cada lenguaje (por ejemplo, las variables
    de la sesión de Python en ``extra["ns"]``).
    """

    cwd: str
    home: str
    usuario: str = "usuario"
    equipo: str = "equipo"
    sistema: str = "linux"
    gestor: Optional[str] = "apt"
    es_root: bool = False
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def sudo(self) -> str:
        """``"sudo "`` si las tareas de administrador lo necesitan, si no ``""``."""
        if self.es_root or self.sistema == "termux":
            return ""
        return "sudo "

    @classmethod
    def detectar(cls) -> "Contexto":
        """Crea el contexto a partir del sistema real."""
        sistema = detectar_sistema()
        try:
            cwd = os.getcwd()
        except OSError:  # la carpeta actual se borró
            cwd = os.path.expanduser("~")
        return cls(
            cwd=cwd,
            home=os.path.expanduser("~"),
            usuario=_usuario(),
            equipo=_equipo(),
            sistema=sistema,
            gestor=detectar_gestor(sistema),
            es_root=_es_root(),
        )

    @classmethod
    def para_pruebas(cls, **cambios: Any) -> "Contexto":
        """Contexto fijo y predecible para las pruebas: Linux con ``apt``."""
        datos: Dict[str, Any] = dict(
            cwd="/home/usuario",
            home="/home/usuario",
            usuario="usuario",
            equipo="equipo",
            sistema="linux",
            gestor="apt",
            es_root=False,
        )
        datos.update(cambios)
        return cls(**datos)
