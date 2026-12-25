"""
Configuración específica de producción.
Extiende base.py con ajustes de seguridad para el servidor real.
Todo lo que depende del despliegue se lee del entorno (.env o variables del servicio).
"""

from decouple import Csv, config

from .base import *  # noqa: F401,F403
from .limpieza import limpiar_hosts, limpiar_origenes, limpiar_regex_origenes

DEBUG = False

# Solo los dominios reales del servidor, separados por coma: "api.midominio.com,www.midominio.com"
# Puede quedar vacío en Render (ver RENDER_EXTERNAL_HOSTNAME). Vacío y fuera de Render → todo 400.
# limpiar_hosts tolera "https://dominio/" escrito por error en el panel.
ALLOWED_HOSTS = limpiar_hosts(config('ALLOWED_HOSTS', default='', cast=Csv()))
# Render define RENDER_EXTERNAL_HOSTNAME (p. ej. "nutricion-backend.onrender.com"): se añade solo.
RENDER_EXTERNAL_HOSTNAME = config('RENDER_EXTERNAL_HOSTNAME', default='')
if RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

# Archivos estáticos: WhiteNoise los comprime (gzip/brotli) y les añade un hash al nombre
# (admin.4f3a9c.css), así el navegador puede guardarlos en caché "para siempre".
# Requiere `collectstatic` antes de arrancar (lo hace el build de render.yaml).
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

# Orígenes del frontend que pueden consumir la API: "https://midominio.com"
# limpiar_origenes quita la "/" final, que hace fallar el arranque (corsheaders.E014).
CORS_ALLOWED_ORIGINS = limpiar_origenes(config('CORS_ALLOWED_ORIGINS', cast=Csv()))
# Opcional: orígenes por expresión regular, p. ej. las preview de Vercel, cuya URL
# cambia en cada despliegue: ^https://miapp-[a-z0-9-]+-mi-equipo\.vercel\.app$
# Vacío (por defecto) = solo los orígenes exactos de arriba.
# Se separa por comas a mano: Csv() usa shlex, que se come las barras invertidas
# y convertiría "\.vercel" en ".vercel" (el punto aceptaría cualquier carácter).
CORS_ALLOWED_ORIGIN_REGEXES = limpiar_regex_origenes(config('CORS_ALLOWED_ORIGIN_REGEXES', default='').split(','))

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
