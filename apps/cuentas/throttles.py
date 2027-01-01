"""
Límite de intentos de login (contra quien prueba contraseñas una tras otra).

Dos contadores independientes; basta con que uno se llene para responder 429:
- Por IP: frena a quien prueba muchos usuarios distintos desde el mismo equipo.
- Por nombre de usuario: protege una cuenta aunque el atacante cambie de IP.

Los límites se configuran en REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'] (scopes
'login_ip' y 'login_usuario'). Cuentan todos los intentos, correctos o no.

Los contadores viven en la caché de Django, que está en la base de datos (CACHES en
config/settings/base.py): todos los procesos de gunicorn comparten la misma cuenta.
Dos peticiones exactamente simultáneas pueden contarse como una (leer y escribir no es
atómico); es un margen de uno o dos intentos, no el doble.
"""

import hashlib

from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle


class _LoginThrottle(SimpleRateThrottle):
    def get_rate(self):
        # Se lee en cada petición (no al importar), así override_settings funciona en los tests.
        return api_settings.DEFAULT_THROTTLE_RATES[self.scope]


class LoginPorIPThrottle(_LoginThrottle):
    scope = 'login_ip'

    def get_cache_key(self, request, view):
        # get_ident usa X-Forwarded-For según REST_FRAMEWORK['NUM_PROXIES'].
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


class LoginPorUsuarioThrottle(_LoginThrottle):
    scope = 'login_usuario'

    def get_cache_key(self, request, view):
        username = request.data.get('username') if hasattr(request.data, 'get') else None
        if not isinstance(username, str) or not username.strip():
            return None  # Sin usuario no hay cuenta que proteger: el serializer responderá 400.
        # Hash: el nombre no queda en claro en la caché y no importan mayúsculas ni espacios.
        ident = hashlib.sha256(username.strip().lower().encode()).hexdigest()
        return self.cache_format % {'scope': self.scope, 'ident': ident}
