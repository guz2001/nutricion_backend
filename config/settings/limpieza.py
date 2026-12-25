"""
Normaliza valores de variables de entorno que se escriben a mano en un panel (Render, .env).

Errores reales que corrigen (despliegue del 2026-12-06):
- CORS_ALLOWED_ORIGINS con barra final: 'https://app.vercel.app/' → django-cors-headers
  aborta con corsheaders.E014 y el build falla.
- ALLOWED_HOSTS con la URL completa: 'https://app.onrender.com/' → Django compara solo
  el nombre del dominio, así que esa entrada nunca coincide.
"""

import re
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


def limpiar_origenes(valores):
    """['https://a.app/', ' https://b.app '] → ['https://a.app', 'https://b.app']"""
    limpios = []
    for valor in valores:
        valor = valor.strip().rstrip('/')
        if valor and valor not in limpios:
            limpios.append(valor)
    return limpios


def limpiar_hosts(valores):
    """['https://api.app/', 'api2.app'] → ['api.app', 'api2.app']. Conserva '.dominio' y '*'."""
    limpios = []
    for valor in valores:
        valor = valor.strip()
        if '://' in valor:
            valor = urlsplit(valor).hostname or ''
        valor = valor.rstrip('/')
        if valor and valor not in limpios:
            limpios.append(valor)
    return limpios


def limpiar_regex_origenes(valores):
    """
    Expresiones regulares de orígenes CORS (CORS_ALLOWED_ORIGIN_REGEXES).
    Las ancla con ^...$ si faltan: sin anclas, 'vercel\\.app' también aceptaría
    'https://vercel.app.sitio-malicioso.com'. Una expresión inválida aborta el
    arranque con un mensaje claro en vez de fallar en cada petición.
    """
    limpias = []
    for valor in valores:
        valor = valor.strip()
        if not valor:
            continue
        if not valor.startswith('^'):
            valor = '^' + valor
        if not valor.endswith('$'):
            valor = valor + '$'
        try:
            re.compile(valor)
        except re.error as error:
            raise ImproperlyConfigured(f'CORS_ALLOWED_ORIGIN_REGEXES: expresión inválida {valor!r}: {error}') from error
        if valor not in limpias:
            limpias.append(valor)
    return limpias
