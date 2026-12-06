"""
Tests del usuario propio y del admin.
Ejecutar con:  python manage.py test apps.cuentas
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.alimentos.models import Alimento, GrupoAlimento
from apps.cuentas.models import Usuario


class UsuarioTest(TestCase):
    def test_auth_user_model_es_el_propio(self):
        self.assertEqual(settings.AUTH_USER_MODEL, 'cuentas.Usuario')
        self.assertIs(get_user_model(), Usuario)

    def test_crear_usuario_guarda_la_contrasena_con_hash(self):
        u = Usuario.objects.create_user('ana', password='clave-segura-123', first_name='Ana', last_name='Ruiz')
        self.assertNotEqual(u.password, 'clave-segura-123')
        self.assertTrue(u.check_password('clave-segura-123'))
        self.assertEqual(str(u), 'Ana Ruiz (ana)')

    def test_str_sin_nombre_usa_username(self):
        self.assertEqual(str(Usuario(username='sin_nombre')), 'sin_nombre')


class AdminTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_superuser('admin', 'admin@example.com', 'clave-admin-123')
        grupo = GrupoAlimento.objects.create(nombre='Frutas')
        cls.alimento = Alimento.objects.create(
            grupo=grupo, nombre='Manzana', poblacion='niños_y_adultos', creado_en=timezone.now(),
        )

    def setUp(self):
        self.client.force_login(self.admin)

    def test_admin_carga(self):
        self.assertEqual(self.client.get('/admin/').status_code, 200)

    def test_admin_de_usuarios_carga(self):
        self.assertEqual(self.client.get('/admin/cuentas/usuario/').status_code, 200)
        self.assertEqual(self.client.get('/admin/cuentas/usuario/add/').status_code, 200)

    def test_anonimo_es_redirigido_al_login(self):
        self.client.logout()
        respuesta = self.client.get('/admin/')
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn('/admin/login/', respuesta['Location'])

    def test_catalogo_en_admin_es_solo_lectura(self):
        # Se puede listar y ver el detalle…
        self.assertEqual(self.client.get('/admin/alimentos/alimento/').status_code, 200)
        self.assertEqual(self.client.get('/admin/alimentos/grupoalimento/').status_code, 200)
        detalle = self.client.get(f'/admin/alimentos/alimento/{self.alimento.id}/change/')
        self.assertEqual(detalle.status_code, 200)
        self.assertNotContains(detalle, 'name="_save"')  # sin botón Guardar
        # …pero no añadir ni borrar (ni siquiera siendo superusuario).
        self.assertEqual(self.client.get('/admin/alimentos/alimento/add/').status_code, 403)
        self.assertEqual(
            self.client.get(f'/admin/alimentos/alimento/{self.alimento.id}/delete/').status_code, 403,
        )
        self.assertEqual(self.client.get('/admin/alimentos/grupoalimento/add/').status_code, 403)
