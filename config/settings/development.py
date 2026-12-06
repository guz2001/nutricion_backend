"""
Configuración específica de desarrollo.
Extiende base.py con ajustes para desarrollo local.
"""

from .base import *

# En desarrollo: DEBUG True muestra errores detallados en el navegador
# NUNCA debe ser True en producción
DEBUG = True

# WhiteNoise en modo desarrollo: busca los estáticos en cada app (no hace falta collectstatic)
# y no avisa "No directory at: staticfiles/" en runserver ni en los tests (que corren con DEBUG=False).
WHITENOISE_AUTOREFRESH = True
WHITENOISE_USE_FINDERS = True

# En desarrollo permitimos cualquier host local
ALLOWED_HOSTS = ['localhost', '127.0.0.1']

# CORS: permite que el frontend Astro (puerto 4321) consuma la API
CORS_ALLOWED_ORIGINS = [
    'http://localhost:4321',
    'http://127.0.0.1:4321',

]
