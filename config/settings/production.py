"""
Configuración específica de producción.
Extiende base.py con ajustes de seguridad para el servidor real.
Todo lo que depende del despliegue se lee del entorno (.env o variables del servicio).
"""

from decouple import Csv, config

from .base import *  # noqa: F401,F403

DEBUG = False

# Solo los dominios reales del servidor, separados por coma: "api.midominio.com,www.midominio.com"
ALLOWED_HOSTS = config('ALLOWED_HOSTS', cast=Csv())

# Orígenes del frontend que pueden consumir la API: "https://midominio.com"
CORS_ALLOWED_ORIGINS = config('CORS_ALLOWED_ORIGINS', cast=Csv())

# --- HTTPS ---
# Si hay un proxy inverso (nginx, ngrok, balanceador) que termina TLS, debe enviar
# X-Forwarded-Proto; sin esto, SECURE_SSL_REDIRECT produce un bucle de redirecciones.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = config('SECURE_SSL_REDIRECT', default=True, cast=bool)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# HSTS obliga al navegador a usar HTTPS durante N segundos y no se puede deshacer
# desde el servidor. Empezar con un valor bajo (p. ej. 3600) y subirlo cuando HTTPS sea estable.
SECURE_HSTS_SECONDS = config('SECURE_HSTS_SECONDS', default=0, cast=int)
