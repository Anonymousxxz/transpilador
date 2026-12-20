#!/usr/bin/env bash
# Instala el transpilador para tu usuario, sin sudo.
# Crea el comando "transpilador" en ~/.local/bin (o en $PREFIX/bin en Termux).
#
#   ./instalar.sh               instala
#   ./instalar.sh --desinstalar quita el comando (no borra esta carpeta)
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -n "${PREFIX:-}" && "$PREFIX" == *com.termux* ]]; then
  BIN="$PREFIX/bin"
else
  BIN="$HOME/.local/bin"
fi

if [[ "${1:-}" == "--desinstalar" ]]; then
  rm -f "$BIN/transpilador"
  echo "✔ Comando 'transpilador' eliminado de $BIN"
  exit 0
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "✗ Necesitas Python 3. Instálalo con:"
  echo "    Ubuntu/Debian:  sudo apt install python3"
  echo "    Fedora:         sudo dnf install python3"
  echo "    Termux:         pkg install python"
  echo "    macOS:          brew install python"
  exit 1
fi

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)'; then
  echo "✗ Necesitas Python 3.8 o más nuevo (tienes $(python3 --version 2>&1))."
  exit 1
fi

if ! command -v bash >/dev/null 2>&1; then
  echo "✗ Necesitas bash instalado."
  exit 1
fi

mkdir -p "$BIN"
chmod +x "$DIR/transpilador"
ln -sf "$DIR/transpilador" "$BIN/transpilador"
echo "✔ Instalado: $BIN/transpilador"

case ":$PATH:" in
  *":$BIN:"*)
    echo "Escribe 'transpilador' para empezar."
    ;;
  *)
    if [[ "${SHELL:-}" == *zsh* ]]; then RC="$HOME/.zshrc"; else RC="$HOME/.bashrc"; fi
    echo "Falta un paso: añadir $BIN a tu PATH. Copia y pega esto:"
    echo "    echo 'export PATH=\"$BIN:\$PATH\"' >> $RC && source $RC"
    echo "Después escribe 'transpilador' para empezar."
    ;;
esac
