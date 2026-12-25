"""
Tests de configuración. No usan la base de datos (SimpleTestCase).
Ejecutar con:  python manage.py test config
"""

import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase

from django.core.exceptions import ImproperlyConfigured

from config.settings.limpieza import limpiar_hosts, limpiar_origenes, limpiar_regex_origenes


class LimpiezaTest(SimpleTestCase):

    def test_origenes_sin_barra_final_ni_espacios(self):
        self.assertEqual(
            limpiar_origenes([' https://a.vercel.app/ ', 'https://b.app', '', 'https://a.vercel.app']),
            ['https://a.vercel.app', 'https://b.app'],
        )

    def test_regex_de_origenes_se_anclan_y_validan(self):
        regex = limpiar_regex_origenes([r' https://app-[a-z0-9-]+-equipo\.vercel\.app ', '', r'^https://x\.app$'])
        self.assertEqual(regex, [r'^https://app-[a-z0-9-]+-equipo\.vercel\.app$', r'^https://x\.app$'])
        import re
        self.assertTrue(re.match(regex[0], 'https://app-git-rama-equipo.vercel.app'))
        self.assertFalse(re.match(regex[0], 'https://app-x-equipo.vercel.app.malicioso.com'))  # gracias al $
        with self.assertRaises(ImproperlyConfigured):
            limpiar_regex_origenes(['https://(sin-cerrar'])

    def test_hosts_aceptan_url_completa_por_error(self):
        self.assertEqual(
            limpiar_hosts(['https://api.onrender.com/', ' api2.app ', '.midominio.com', '', 'api.onrender.com']),
            ['api.onrender.com', 'api2.app', '.midominio.com'],
        )


class SettingsProduccionTest(SimpleTestCase):
    """Carga config.settings.production en un proceso aparte con los valores mal escritos del despliegue."""

    def test_valores_con_errores_tipicos_arrancan_y_se_corrigen(self):
        entorno = {
            **os.environ,
            'DJANGO_SETTINGS_MODULE': 'config.settings.production',
            'SECRET_KEY': 'x' * 60,
            'DATABASE_URL': 'postgresql://u:p@ep-x-pooler.example.com/db',
            'CORS_ALLOWED_ORIGINS': 'https://nutriconsulta-zeta.vercel.app/',
            'ALLOWED_HOSTS': 'https://nutriconsulta-zeta.vercel.app',
            'RENDER_EXTERNAL_HOSTNAME': 'nutricion-backend-xq3n.onrender.com',
        }
        codigo = (
            'import django; django.setup()\n'
            'from django.conf import settings\n'
            'from django.core.management import call_command\n'
            'call_command("check")\n'  # falla con corsheaders.E014 si la "/" no se quitó
            'print(settings.CORS_ALLOWED_ORIGINS, settings.ALLOWED_HOSTS)\n'
        )
        r = subprocess.run(
            [sys.executable, '-c', codigo], env=entorno, cwd=settings.BASE_DIR,
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("['https://nutriconsulta-zeta.vercel.app']", r.stdout)
        self.assertIn("['nutriconsulta-zeta.vercel.app', 'nutricion-backend-xq3n.onrender.com']", r.stdout)
