"""
Normaliza valores de variables de entorno que se escriben a mano en un panel (Render, .env).

Errores reales que corrigen (despliegue del 2026-12-06):
- CORS_ALLOWED_ORIGINS con barra final: 'https://app.vercel.app/' → django-cors-headers
  aborta con corsheaders.E014 y el build falla.
- ALLOWED_HOSTS con la URL completa: 'https://app.onrender.com/' → Django compara solo
  el nombre del dominio, así que esa entrada nunca coincide.
"""

from urllib.parse import urlsplit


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
