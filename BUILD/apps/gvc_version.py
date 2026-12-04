#!/usr/bin/env python3
"""Leitor único da versão do GVC OS.

REGRA DE MANUTENÇÃO: nunca escreva a versão manualmente em telas, apps,
User-Agents, pacotes ou scripts. Leia sempre apps/version.json por este módulo.
"""
import json
from pathlib import Path

VERSION_FILES = (
    Path("/opt/gvc/apps/version.json"),
    Path("/usr/share/gvc-work/payload/apps/version.json"),
    Path(__file__).resolve().with_name("version.json"),
    Path("/opt/gvc/version.json"),  # compatibilidade com instalações anteriores
)


def get_version():
    """Retorna a versão oficial; não mantém fallback numérico independente."""
    for source in VERSION_FILES:
        try:
            value = json.loads(source.read_text(encoding="utf-8")).get("version")
            if isinstance(value, (str, int, float)) and str(value).strip():
                return str(value).strip()
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    return "desconhecida"


def user_agent(product, suffix=""):
    """Monta User-Agent com a versão oficial do sistema."""
    tail = f" {suffix}" if suffix else ""
    return f"{product}/{get_version()}{tail}"
