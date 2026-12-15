"""Pacote principal do back-end CBIR."""

from __future__ import annotations

import os
import sys

# Evita conflito de múltiplos runtimes OpenMP (torch + faiss-cpu) no macOS arm64.
if sys.platform == "darwin":
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
