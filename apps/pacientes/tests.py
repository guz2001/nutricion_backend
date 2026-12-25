"""
Tests de pacientes y valoraciones. Lo más importante: el AISLAMIENTO entre nutricionistas.
Ejecutar con:  python manage.py test apps.pacientes
"""

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.pacientes.models import Paciente, Valoracion

Usuario = get_user_model()

PACIENTES = '/api/pacientes/'


def url_paciente(pk):
    return f'{PACIENTES}{pk}/'


def url_valoraciones(pk):
    return f'{PACIENTES}{pk}/valoraciones/'


def url_valoracion(pk):
    return f'/api/valoraciones/{pk}/'


def datos_paciente(**cambios):
    datos = {
        'nombres': 'Laura', 'apellidos': 'Gómez', 'tipo_documento': 'CC',
        'numero_documento': '1020304050', 'fecha_nacimiento': '1990-05-17',
        'sexo': 'F', 'consentimiento_datos': True,
    }
    datos.update(cambios)
    return datos


def crear_paciente(nutricionista, **cambios):
    datos = {
        'nombres': 'Pedro', 'apellidos': 'Pérez', 'tipo_documento': 'CC',
        'numero_documento': '111222333', 'fecha_nacimiento': date(1985, 1, 10),
        'sexo': 'M', 'consentimiento_datos': True,
    }
    datos.update(cambios)
    return Paciente.objects.create(nutricionista=nutricionista, **datos)


class BasePacientesTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = Usuario.objects.create_user('ana', password='x')      # nutricionista A
        cls.bea = Usuario.objects.create_user('bea', password='x')      # nutricionista B
        cls.paciente_ana = crear_paciente(cls.ana, nombres='Carlos', apellidos='Ruiz', numero_documento='900')
        cls.valoracion_ana = Valoracion.objects.create(
            paciente=cls.paciente_ana, fecha=date(2026, 1, 15), peso_kg=Decimal('80'), talla_cm=Decimal('175'),
        )
        cls.paciente_bea = crear_paciente(cls.bea, nombres='Diana', apellidos='Mora', numero_documento='901')

    def setUp(self):
        cache.clear()  # contadores del límite de login (un test de aislamiento hace login real)
        self.client = APIClient()

    def como(self, usuario):
        self.client.force_authenticate(usuario)


# ---------------------------------------------------------------------------
# AISLAMIENTO (obligatorio)
# ---------------------------------------------------------------------------
class AislamientoTest(BasePacientesTest):

    def test_b_no_ve_paciente_de_a(self):
        self.como(self.bea)
        self.assertEqual(self.client.get(url_paciente(self.paciente_ana.id)).status_code, 404)

    def test_b_no_edita_paciente_de_a(self):
        self.como(self.bea)
        url = url_paciente(self.paciente_ana.id)
        self.assertEqual(self.client.patch(url, {'nombres': 'Hackeado'}, format='json').status_code, 404)
        self.assertEqual(self.client.put(url, datos_paciente(), format='json').status_code, 404)
        self.paciente_ana.refresh_from_db()
        self.assertEqual(self.paciente_ana.nombres, 'Carlos')

    def test_b_no_borra_paciente_de_a(self):
        self.como(self.bea)
        self.assertEqual(self.client.delete(url_paciente(self.paciente_ana.id)).status_code, 404)
        self.paciente_ana.refresh_from_db()
        self.assertTrue(self.paciente_ana.activo)

    def test_b_no_crea_valoraciones_para_paciente_de_a(self):
        self.como(self.bea)
        r = self.client.post(url_valoraciones(self.paciente_ana.id), {'fecha': '2026-02-01'}, format='json')
        self.assertEqual(r.status_code, 404)
        self.assertEqual(self.paciente_ana.valoraciones.count(), 1)

    def test_b_no_lista_valoraciones_de_paciente_de_a(self):
        self.como(self.bea)
        self.assertEqual(self.client.get(url_valoraciones(self.paciente_ana.id)).status_code, 404)

    def test_b_no_ve_edita_ni_borra_valoracion_de_a(self):
        self.como(self.bea)
        url = url_valoracion(self.valoracion_ana.id)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {'peso_kg': '1'}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertTrue(Valoracion.objects.filter(pk=self.valoracion_ana.pk, peso_kg=80).exists())

    def test_listado_de_b_no_incluye_pacientes_de_a(self):
        self.como(self.bea)
        r = self.client.get(PACIENTES, {'activo': 'todos'})
        ids = [p['id'] for p in r.json()['results']]
        self.assertEqual(ids, [self.paciente_bea.id])

    def test_busqueda_no_filtra_pacientes_de_otra(self):
        self.como(self.bea)
        r = self.client.get(PACIENTES, {'q': 'Carlos'})
        self.assertEqual(r.json()['count'], 0)

    def test_nutricionista_del_body_se_ignora(self):
        self.como(self.bea)
        r = self.client.post(PACIENTES, datos_paciente(nutricionista=self.ana.id), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Paciente.objects.get(pk=r.json()['id']).nutricionista, self.bea)
        self.assertNotIn('nutricionista', r.json())

    def test_no_se_puede_reasignar_paciente_a_otra_nutricionista(self):
        self.como(self.bea)
        self.client.patch(url_paciente(self.paciente_bea.id), {'nutricionista': self.ana.id}, format='json')
        self.paciente_bea.refresh_from_db()
        self.assertEqual(self.paciente_bea.nutricionista, self.bea)

    def test_no_se_puede_mover_valoracion_a_paciente_ajeno(self):
        self.como(self.ana)
        url = url_valoracion(self.valoracion_ana.id)
        r = self.client.patch(url, {'paciente': self.paciente_bea.id}, format='json')
        self.assertEqual(r.status_code, 200)
        self.valoracion_ana.refresh_from_db()
        self.assertEqual(self.valoracion_ana.paciente, self.paciente_ana)

    def test_anonimo_recibe_401(self):
        self.assertEqual(self.client.get(PACIENTES).status_code, 401)
        self.assertEqual(self.client.post(PACIENTES, datos_paciente(), format='json').status_code, 401)
        self.assertEqual(self.client.get(url_paciente(self.paciente_ana.id)).status_code, 401)
        self.assertEqual(self.client.get(url_valoraciones(self.paciente_ana.id)).status_code, 401)
        self.assertEqual(self.client.get(url_valoracion(self.valoracion_ana.id)).status_code, 401)

    def test_aislamiento_tambien_con_jwt_real(self):
        token = self.client.post(
            '/api/auth/token/', {'username': 'bea', 'password': 'x'}, format='json',
        ).json()['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(self.client.get(url_paciente(self.paciente_ana.id)).status_code, 404)
        self.assertEqual(self.client.get(url_paciente(self.paciente_bea.id)).status_code, 200)


# ---------------------------------------------------------------------------
# Pacientes: creación, consentimiento y documento
# ---------------------------------------------------------------------------
class CrearPacienteTest(BasePacientesTest):

    def setUp(self):
        super().setUp()
        self.como(self.ana)

    def test_crear_paciente(self):
        r = self.client.post(PACIENTES, datos_paciente(), format='json')
        self.assertEqual(r.status_code, 201, r.json())
        cuerpo = r.json()
        self.assertTrue(cuerpo['activo'])
        self.assertIsNotNone(cuerpo['fecha_consentimiento'])
        self.assertIsInstance(cuerpo['edad'], int)

    def test_sin_consentimiento_da_400(self):
        datos = datos_paciente()
        del datos['consentimiento_datos']
        r = self.client.post(PACIENTES, datos, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('consentimiento_datos', r.json())

    def test_consentimiento_false_da_400(self):
        r = self.client.post(PACIENTES, datos_paciente(consentimiento_datos=False), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('consentimiento_datos', r.json())

    def test_fecha_consentimiento_la_pone_el_servidor(self):
        inventada = '2000-01-01T00:00:00Z'
        antes = timezone.now()
        r = self.client.post(PACIENTES, datos_paciente(fecha_consentimiento=inventada), format='json')
        paciente = Paciente.objects.get(pk=r.json()['id'])
        self.assertGreaterEqual(paciente.fecha_consentimiento, antes)

    def test_no_se_puede_retirar_consentimiento_por_api(self):
        r = self.client.patch(url_paciente(self.paciente_ana.id), {'consentimiento_datos': False}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_la_bd_rechaza_paciente_sin_consentimiento(self):
        # Defensa en profundidad: ni siquiera por fuera de la API.
        with self.assertRaises(IntegrityError), transaction.atomic():
            crear_paciente(self.ana, numero_documento='777', consentimiento_datos=False)

    def test_documento_duplicado_misma_nutricionista_da_400(self):
        self.client.post(PACIENTES, datos_paciente(), format='json')
        r = self.client.post(PACIENTES, datos_paciente(nombres='Otra'), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('numero_documento', r.json())

    def test_documento_duplicado_con_otro_formato_da_400(self):
        self.client.post(PACIENTES, datos_paciente(numero_documento='1020304050'), format='json')
        r = self.client.post(PACIENTES, datos_paciente(numero_documento='1.020.304.050'), format='json')
        self.assertEqual(r.status_code, 400)

    def test_dos_nutricionistas_pueden_tener_el_mismo_paciente(self):
        self.assertEqual(self.client.post(PACIENTES, datos_paciente(), format='json').status_code, 201)
        self.como(self.bea)
        self.assertEqual(self.client.post(PACIENTES, datos_paciente(), format='json').status_code, 201)
        self.assertEqual(Paciente.objects.filter(numero_documento='1020304050').count(), 2)

    def test_mismo_numero_con_otro_tipo_de_documento_si_se_permite(self):
        self.client.post(PACIENTES, datos_paciente(), format='json')
        r = self.client.post(PACIENTES, datos_paciente(tipo_documento='CE'), format='json')
        self.assertEqual(r.status_code, 201)

    def test_duplicado_de_paciente_inactivo_sugiere_reactivar(self):
        self.paciente_ana.activo = False
        self.paciente_ana.save()
        r = self.client.post(PACIENTES, datos_paciente(numero_documento='900'), format='json')
        self.assertEqual(r.status_code, 400)
        cuerpo = r.json()
        self.assertIn('inactivo', str(cuerpo['numero_documento']))
        self.assertNotIn('PATCH', str(cuerpo['numero_documento']))  # texto para la nutricionista, no técnico
        # El id va aparte (DRF lo devuelve como lista de textos) para ofrecer "Reactivar"
        self.assertEqual(cuerpo['paciente_inactivo'], [str(self.paciente_ana.id)])

    def test_duplicado_de_paciente_activo_no_incluye_paciente_inactivo(self):
        r = self.client.post(PACIENTES, datos_paciente(numero_documento='900'), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertNotIn('paciente_inactivo', r.json())

    def test_editar_sin_cambiar_documento_no_choca_consigo_mismo(self):
        r = self.client.patch(url_paciente(self.paciente_ana.id), {'numero_documento': '900'}, format='json')
        self.assertEqual(r.status_code, 200)

    def test_documento_se_normaliza(self):
        r = self.client.post(PACIENTES, datos_paciente(numero_documento=' 1.020-304 050 '), format='json')
        self.assertEqual(r.json()['numero_documento'], '1020304050')

    def test_cc_con_letras_da_400(self):
        r = self.client.post(PACIENTES, datos_paciente(numero_documento='AB123'), format='json')
        self.assertEqual(r.status_code, 400)

    def test_pasaporte_admite_letras(self):
        r = self.client.post(PACIENTES, datos_paciente(tipo_documento='PA', numero_documento='ab12345'), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['numero_documento'], 'AB12345')

    def test_fecha_nacimiento_futura_da_400(self):
        manana = (timezone.localdate() + timedelta(days=1)).isoformat()
        r = self.client.post(PACIENTES, datos_paciente(fecha_nacimiento=manana), format='json')
        self.assertEqual(r.status_code, 400)

    def test_tipo_documento_invalido_da_400(self):
        r = self.client.post(PACIENTES, datos_paciente(tipo_documento='XX'), format='json')
        self.assertEqual(r.status_code, 400)


# ---------------------------------------------------------------------------
# Pacientes: borrado lógico, listado y búsqueda
# ---------------------------------------------------------------------------
class ListadoYBorradoTest(BasePacientesTest):

    def setUp(self):
        super().setUp()
        self.como(self.ana)
        self.inactivo = crear_paciente(self.ana, nombres='Elena', apellidos='Arias', numero_documento='902', activo=False)

    def ids(self, **params):
        return [p['id'] for p in self.client.get(PACIENTES, params).json()['results']]

    def test_delete_es_borrado_logico(self):
        r = self.client.delete(url_paciente(self.paciente_ana.id))
        self.assertEqual(r.status_code, 204)
        self.paciente_ana.refresh_from_db()
        self.assertFalse(self.paciente_ana.activo)
        self.assertEqual(self.paciente_ana.valoraciones.count(), 1)  # la historia se conserva

    def test_listado_por_defecto_solo_activos(self):
        self.assertEqual(self.ids(), [self.paciente_ana.id])

    def test_filtro_activo(self):
        self.assertEqual(self.ids(activo='false'), [self.inactivo.id])
        self.assertCountEqual(self.ids(activo='todos'), [self.paciente_ana.id, self.inactivo.id])
        self.assertEqual(self.client.get(PACIENTES, {'activo': 'quizas'}).status_code, 400)

    def test_detalle_de_inactivo_y_reactivacion(self):
        url = url_paciente(self.inactivo.id)
        self.assertEqual(self.client.get(url).status_code, 200)
        r = self.client.patch(url, {'activo': True}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn(self.inactivo.id, self.ids())

    def test_busqueda_por_nombre_apellido_y_documento(self):
        self.assertEqual(self.ids(q='carlos'), [self.paciente_ana.id])
        self.assertEqual(self.ids(q='carlos ruiz'), [self.paciente_ana.id])
        self.assertEqual(self.ids(q='900'), [self.paciente_ana.id])
        self.assertEqual(self.ids(q='arias', activo='todos'), [self.inactivo.id])
        self.assertEqual(self.ids(q='nadie'), [])

    def test_busqueda_ignora_tildes_y_mayusculas(self):
        maria = crear_paciente(self.ana, nombres='María José', apellidos='Núñez', numero_documento='910')
        sin_tilde = crear_paciente(self.ana, nombres='Maria', apellidos='Lopez', numero_documento='911')
        self.assertCountEqual(self.ids(q='maria'), [maria.id, sin_tilde.id])   # sin tilde → ambas
        self.assertCountEqual(self.ids(q='MARÍA'), [maria.id, sin_tilde.id])   # con tilde → ambas
        self.assertEqual(self.ids(q='nunez'), [maria.id])                       # ñ y ú
        self.assertEqual(self.ids(q='jose nunez'), [maria.id])                  # varias palabras
        self.assertEqual(self.ids(q='lópez'), [sin_tilde.id])                   # tilde en la búsqueda, no en el dato

    def test_listado_paginado(self):
        cuerpo = self.client.get(PACIENTES).json()
        self.assertEqual(set(cuerpo), {'count', 'next', 'previous', 'results'})

    def test_orden_por_apellidos_y_nombres(self):
        crear_paciente(self.ana, nombres='Zoe', apellidos='Torres', numero_documento='903')
        crear_paciente(self.ana, nombres='Ana', apellidos='Torres', numero_documento='904')
        crear_paciente(self.ana, nombres='Luis', apellidos='Álvarez', numero_documento='905')
        crear_paciente(self.ana, nombres='Inés', apellidos='Ñañez', numero_documento='906')
        crear_paciente(self.ana, nombres='Raúl', apellidos='Nieto', numero_documento='907')
        crear_paciente(self.ana, nombres='Paz', apellidos='Ospina', numero_documento='908')
        orden = [(p['apellidos'], p['nombres']) for p in self.client.get(PACIENTES).json()['results']]
        # Orden de diccionario español: tildes no cuentan, Ñ va entre N y O.
        self.assertEqual(orden, [
            ('Álvarez', 'Luis'), ('Nieto', 'Raúl'), ('Ñañez', 'Inés'), ('Ospina', 'Paz'),
            ('Ruiz', 'Carlos'), ('Torres', 'Ana'), ('Torres', 'Zoe'),
        ])


# ---------------------------------------------------------------------------
# Valoraciones
# ---------------------------------------------------------------------------
class ValoracionTest(BasePacientesTest):

    def setUp(self):
        super().setUp()
        self.como(self.ana)
        self.url = url_valoraciones(self.paciente_ana.id)

    def test_crear_valoracion_calcula_imc(self):
        r = self.client.post(self.url, {'fecha': '2026-03-01', 'peso_kg': '70', 'talla_cm': '170'}, format='json')
        self.assertEqual(r.status_code, 201, r.json())
        self.assertEqual(r.json()['imc'], '24.22')
        self.assertEqual(r.json()['paciente'], self.paciente_ana.id)

    def test_imc_null_si_falta_talla(self):
        r = self.client.post(self.url, {'fecha': '2026-03-01', 'peso_kg': '70'}, format='json')
        self.assertIsNone(r.json()['imc'])

    def test_listar_valoraciones_recientes_primero(self):
        Valoracion.objects.create(paciente=self.paciente_ana, fecha=date(2026, 4, 1))
        fechas = [v['fecha'] for v in self.client.get(self.url).json()['results']]
        self.assertEqual(fechas, ['2026-04-01', '2026-01-15'])

    def test_paciente_del_body_se_ignora_al_crear(self):
        r = self.client.post(self.url, {'fecha': '2026-03-01', 'paciente': self.paciente_bea.id}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Valoracion.objects.get(pk=r.json()['id']).paciente, self.paciente_ana)

    def test_no_se_crean_valoraciones_para_paciente_inactivo(self):
        self.paciente_ana.activo = False
        self.paciente_ana.save()
        self.assertEqual(self.client.post(self.url, {'fecha': '2026-03-01'}, format='json').status_code, 400)
        self.assertEqual(self.client.get(self.url).status_code, 200)  # pero sí se pueden ver

    def test_fecha_futura_da_400(self):
        manana = (timezone.localdate() + timedelta(days=1)).isoformat()
        self.assertEqual(self.client.post(self.url, {'fecha': manana}, format='json').status_code, 400)

    def test_fecha_anterior_al_nacimiento_da_400(self):
        self.assertEqual(self.client.post(self.url, {'fecha': '1980-01-01'}, format='json').status_code, 400)

    def test_rangos_de_medidas(self):
        for campo, valor in [('peso_kg', '0.1'), ('peso_kg', '401'), ('talla_cm', '1.70'),
                             ('talla_cm', '251'), ('circunferencia_cintura_cm', '5')]:
            with self.subTest(campo=campo, valor=valor):
                r = self.client.post(self.url, {'fecha': '2026-03-01', campo: valor}, format='json')
                self.assertEqual(r.status_code, 400)
                self.assertIn(campo, r.json())

    def test_editar_y_borrar_valoracion_propia(self):
        url = url_valoracion(self.valoracion_ana.id)
        r = self.client.patch(url, {'peso_kg': '78.5'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['peso_kg'], '78.50')
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(Valoracion.objects.filter(pk=self.valoracion_ana.pk).exists())

    def test_editar_fecha_antes_del_nacimiento_da_400(self):
        r = self.client.patch(url_valoracion(self.valoracion_ana.id), {'fecha': '1970-01-01'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_valoraciones_no_tiene_listado_global(self):
        self.assertEqual(self.client.get('/api/valoraciones/').status_code, 404)


# ---------------------------------------------------------------------------
# Propiedades calculadas
# ---------------------------------------------------------------------------
class CalculosTest(TestCase):

    def test_edad_antes_y_despues_del_cumpleanos(self):
        hoy = date(2026, 6, 15)
        with mock.patch('apps.pacientes.models.timezone.localdate', return_value=hoy):
            self.assertEqual(Paciente(fecha_nacimiento=date(2000, 6, 15)).edad, 26)  # cumple hoy
            self.assertEqual(Paciente(fecha_nacimiento=date(2000, 6, 16)).edad, 25)  # cumple mañana
            self.assertEqual(Paciente(fecha_nacimiento=date(2000, 2, 29)).edad, 26)

    def test_edad_sin_fecha(self):
        self.assertIsNone(Paciente().edad)

    def test_imc(self):
        self.assertEqual(Valoracion(peso_kg=Decimal('70'), talla_cm=Decimal('170')).imc, Decimal('24.22'))
        self.assertIsNone(Valoracion(peso_kg=Decimal('70')).imc)
        self.assertIsNone(Valoracion(talla_cm=Decimal('170')).imc)


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------
class AdminPacientesTest(BasePacientesTest):

    def test_admin_de_pacientes_y_valoraciones_carga(self):
        admin = Usuario.objects.create_superuser('root', 'root@example.com', 'x')
        self.client.force_login(admin)
        for url in ['/admin/pacientes/paciente/', '/admin/pacientes/paciente/add/',
                    f'/admin/pacientes/paciente/{self.paciente_ana.id}/change/',
                    '/admin/pacientes/valoracion/', f'/admin/pacientes/valoracion/{self.valoracion_ana.id}/change/']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
