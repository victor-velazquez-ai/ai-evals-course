"""Un módulo ejecutable por lección."""

import os
import sys

# Windows sin modo UTF-8: la salida redirigida usa cp1252 y no puede escribir todos
# los caracteres; el pytest hijo de ev-7-2 hereda el modo UTF-8 desde el entorno.
os.environ.setdefault("PYTHONUTF8", "1")
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
