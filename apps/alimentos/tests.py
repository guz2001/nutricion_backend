"""
Tests de regresión de los errores documentados en docs/ANALISIS_ERRORES_LOGICOS.md.
Ejecutar con:  python manage.py test apps.alimentos
(necesita PostgreSQL: el runner crea las tablas no gestionadas y la extensión pg_trgm).
"""

import warnings

from django.core.paginator import UnorderedObjectListWarning
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.alimentos.models import Alimento, GrupoAlimento


def nombres(respuesta):
    return [a['nombre'] for a in respuesta.json()['results']]


class BaseAPITest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.lacteos = GrupoAlimento.objects.create(nombre='Lácteos')
        cls.frutas = GrupoAlimento.objects.create(nombre='Frutas')
        cls.cereales = GrupoAlimento.objects.create(nombre='Cereales')
        datos = [
            (cls.lacteos, 'Leche entera', 'niños_y_adultos'),
            (cls.lacteos, 'Leche de fórmula', 'menores_de_dos_anios'),
            (cls.frutas, 'Plátano', 'niños'),
            (cls.frutas, 'Manzana', 'niños_y_adultos'),
            (cls.cereales, 'Arroz', 'adultos'),
        ]
        for grupo, nombre, poblacion in datos:
            Alimento.objects.create(
                grupo=grupo, nombre=nombre, poblacion=poblacion,
                kcal=100, creado_en=timezone.now(),
            )
        cls.arroz = Alimento.objects.get(nombre='Arroz')

    def setUp(self):
        self.client = APIClient()


class SoloLecturaTest(BaseAPITest):
    """#1, #10, #11: la API es un catálogo de consulta."""

    def intentar_escrituras(self):
        url = f'/api/alimentos/{self.arroz.id}/'
        return [
            self.client.patch(url, {'kcal': '9999'}, format='json').status_code,
            self.client.delete(url).status_code,
            self.client.post('/api/alimentos/', {}, format='json').status_code,
            self.client.delete(f'/api/grupos/{self.lacteos.id}/').status_code,
        ]

    def test_anonimo_no_puede_escribir(self):
        # El permiso global IsAuthenticatedOrReadOnly lo rechaza primero. Es 401 (no 403)
        # porque la primera autenticación es JWT, que responde con "WWW-Authenticate: Bearer".
        self.assertEqual(self.intentar_escrituras(), [401] * 4)
        self.arroz.refresh_from_db()
        self.assertEqual(self.arroz.kcal, 100)

    def test_ni_un_usuario_autenticado_puede_escribir(self):
        # 405: los ViewSets solo exponen GET, aunque el usuario tenga sesión.
        from django.contrib.auth import get_user_model
        usuario = get_user_model().objects.create_user('editor', password='x')
        self.client.force_authenticate(usuario)
        self.assertEqual(self.intentar_escrituras(), [405] * 4)
        self.arroz.refresh_from_db()
        self.assertEqual(self.arroz.kcal, 100)


class FiltroPoblacionAlimentosTest(BaseAPITest):
    """#2 y #5."""

    def test_ninos_incluye_ninos_y_adultos(self):
        r = self.client.get('/api/alimentos/', {'poblacion': 'niños'})
        self.assertEqual(nombres(r), ['Leche entera', 'Manzana', 'Plátano'])

    def test_adultos_incluye_ninos_y_adultos(self):
        r = self.client.get('/api/alimentos/', {'poblacion': 'adultos'})
        self.assertEqual(nombres(r), ['Arroz', 'Leche entera', 'Manzana'])

    def test_ninos_y_adultos_excluye_menores_de_dos(self):
        r = self.client.get('/api/alimentos/', {'poblacion': 'niños_y_adultos'})
        self.assertEqual(nombres(r), ['Arroz', 'Leche entera', 'Manzana', 'Plátano'])

    def test_menores_de_dos_es_exacto(self):
        r = self.client.get('/api/alimentos/', {'poblacion': 'menores_de_dos_anios'})
        self.assertEqual(nombres(r), ['Leche de fórmula'])

    def test_poblacion_invalida_devuelve_400(self):
        r = self.client.get('/api/alimentos/', {'poblacion': 'xyz'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('poblacion', r.json())


class FiltroPoblacionGruposTest(BaseAPITest):
    """#6."""

    def test_grupos_de_adultos_incluye_grupos_con_ninos_y_adultos(self):
        r = self.client.get('/api/grupos/', {'poblacion': 'adultos'})
        self.assertEqual(nombres(r), ['Cereales', 'Frutas', 'Lácteos'])

    def test_grupos_menores_de_dos(self):
        r = self.client.get('/api/grupos/', {'poblacion': 'menores_de_dos_anios'})
        self.assertEqual(nombres(r), ['Lácteos'])

    def test_grupos_poblacion_invalida_devuelve_400(self):
        self.assertEqual(self.client.get('/api/grupos/', {'poblacion': 'xyz'}).status_code, 400)


class OrdenYPaginacionTest(BaseAPITest):
    """#7."""

    def test_listados_sin_advertencia_de_orden(self):
        with warnings.catch_warnings():
            warnings.simplefilter('error', UnorderedObjectListWarning)
            self.assertEqual(self.client.get('/api/alimentos/').status_code, 200)
            self.assertEqual(self.client.get('/api/grupos/').status_code, 200)

    def test_listado_ordenado_por_nombre(self):
        r = self.client.get('/api/alimentos/')
        self.assertEqual(nombres(r), sorted(nombres(r)))


class DetalleTest(BaseAPITest):
    """#12: los filtros del listado no afectan al detalle."""

    def test_detalle_ignora_filtros(self):
        r = self.client.get(f'/api/alimentos/{self.arroz.id}/', {'poblacion': 'niños'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['nombre'], 'Arroz')


class BusquedaTest(BaseAPITest):
    """#16 y #17."""

    def test_busqueda_por_similitud(self):
        r = self.client.get('/api/alimentos/', {'q': 'leche'})
        self.assertEqual(set(nombres(r)[:2]), {'Leche entera', 'Leche de fórmula'})

    def test_busqueda_tolera_tilde_faltante(self):
        r = self.client.get('/api/alimentos/', {'q': 'platano'})
        self.assertEqual(nombres(r)[0], 'Plátano')

    def test_q_con_solo_espacios_no_filtra(self):
        r = self.client.get('/api/alimentos/', {'q': '   '})
        self.assertEqual(r.json()['count'], 5)

    def test_busqueda_combinada_con_poblacion(self):
        r = self.client.get('/api/alimentos/', {'q': 'leche', 'poblacion': 'adultos'})
        self.assertEqual(nombres(r), ['Leche entera'])
