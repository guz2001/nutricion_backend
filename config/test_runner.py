"""
Runner de pruebas para modelos con managed=False.

Django no crea tablas de modelos no gestionados en la base de datos de pruebas,
así que cualquier test fallaría con 'relation "alimentos" does not exist'.
Este runner crea esas tablas (y la extensión pg_trgm que usa la búsqueda ?q=)
justo después de crear la base de datos de pruebas.
"""

from django.apps import apps
from django.db import connection
from django.test.runner import DiscoverRunner


class UnmanagedModelsTestRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        config = super().setup_databases(**kwargs)
        existentes = set(connection.introspection.table_names())
        no_gestionados = [
            m for m in apps.get_models()
            if not m._meta.managed and m._meta.db_table not in existentes
        ]
        with connection.cursor() as cursor:
            cursor.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')
        with connection.schema_editor() as editor:
            for modelo in no_gestionados:  # get_models() respeta el orden de las FK
                editor.create_model(modelo)
        return config
