"""
Tests del usuario propio y del admin.
Ejecutar con:  python manage.py test apps.cuentas
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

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


class JWTTest(TestCase):
    """Fase 2: login, /me/, refresh con rotación y logout."""

    TOKEN = '/api/auth/token/'
    REFRESH = '/api/auth/token/refresh/'
    LOGOUT = '/api/auth/logout/'
    ME = '/api/auth/me/'

    @classmethod
    def setUpTestData(cls):
        cls.ana = Usuario.objects.create_user(
            'ana', email='ana@example.com', password='clave-segura-123',
            first_name='Ana', last_name='Ruiz',
        )

    def setUp(self):
        self.client = APIClient()

    def login(self, username='ana', password='clave-segura-123'):
        return self.client.post(self.TOKEN, {'username': username, 'password': password}, format='json')

    def con_token(self, access):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

    # --- login ---
    def test_login_correcto_devuelve_access_y_refresh(self):
        r = self.login()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(set(r.json()), {'access', 'refresh'})
        self.ana.refresh_from_db()
        self.assertIsNotNone(self.ana.last_login)  # UPDATE_LAST_LOGIN

    def test_login_con_contrasena_incorrecta_da_401(self):
        self.assertEqual(self.login(password='otra').status_code, 401)

    def test_login_con_usuario_inexistente_da_401(self):
        self.assertEqual(self.login(username='nadie').status_code, 401)

    def test_login_de_usuario_inactivo_da_401(self):
        Usuario.objects.create_user('inactiva', password='clave-segura-123', is_active=False)
        self.assertEqual(self.login(username='inactiva').status_code, 401)

    # --- /me/ ---
    def test_me_sin_token_da_401(self):
        self.assertEqual(self.client.get(self.ME).status_code, 401)

    def test_me_con_token_invalido_da_401(self):
        self.con_token('no-es-un-jwt')
        self.assertEqual(self.client.get(self.ME).status_code, 401)

    def test_me_con_token_devuelve_datos_basicos(self):
        self.con_token(self.login().json()['access'])
        r = self.client.get(self.ME)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            r.json(),
            {'id': self.ana.id, 'username': 'ana', 'nombre': 'Ana Ruiz', 'email': 'ana@example.com'},
        )

    def test_me_no_acepta_el_refresh_como_access(self):
        self.con_token(self.login().json()['refresh'])
        self.assertEqual(self.client.get(self.ME).status_code, 401)

    def test_me_con_sesion_del_admin(self):
        # SessionAuthentication: tras entrar en /admin/ la API navegable reconoce al usuario.
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(self.ME).json()['username'], 'ana')

    # --- refresh ---
    def test_refresh_rota_el_token_y_el_anterior_queda_invalidado(self):
        refresh = self.login().json()['refresh']
        r = self.client.post(self.REFRESH, {'refresh': refresh}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(set(r.json()), {'access', 'refresh'})
        self.assertNotEqual(r.json()['refresh'], refresh)
        # El access nuevo sirve…
        self.con_token(r.json()['access'])
        self.assertEqual(self.client.get(self.ME).status_code, 200)
        # …y el refresh viejo ya no (BLACKLIST_AFTER_ROTATION).
        self.client.credentials()
        self.assertEqual(self.client.post(self.REFRESH, {'refresh': refresh}, format='json').status_code, 401)

    def test_refresh_invalido_da_401(self):
        self.assertEqual(self.client.post(self.REFRESH, {'refresh': 'basura'}, format='json').status_code, 401)

    # --- logout ---
    def test_logout_invalida_el_refresh(self):
        refresh = self.login().json()['refresh']
        self.assertEqual(self.client.post(self.LOGOUT, {'refresh': refresh}, format='json').status_code, 200)
        self.assertEqual(self.client.post(self.REFRESH, {'refresh': refresh}, format='json').status_code, 401)

    def test_logout_dos_veces_da_401(self):
        refresh = self.login().json()['refresh']
        self.client.post(self.LOGOUT, {'refresh': refresh}, format='json')
        self.assertEqual(self.client.post(self.LOGOUT, {'refresh': refresh}, format='json').status_code, 401)

    def test_logout_sin_refresh_da_400(self):
        self.assertEqual(self.client.post(self.LOGOUT, {}, format='json').status_code, 400)

    # --- el catálogo sigue público ---
    def test_catalogo_sigue_siendo_publico(self):
        self.assertEqual(self.client.get('/api/alimentos/').status_code, 200)
        self.assertEqual(self.client.get('/api/grupos/').status_code, 200)

    def test_catalogo_con_token_valido_tambien_responde(self):
        self.con_token(self.login().json()['access'])
        self.assertEqual(self.client.get('/api/alimentos/').status_code, 200)
