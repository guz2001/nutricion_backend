from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Collate
from django.utils import timezone


class Paciente(models.Model):
    """
    Datos que cambian poco. Cada paciente pertenece a UNA nutricionista; las
    vistas filtran siempre por `nutricionista=request.user` (aislamiento).
    """

    class TipoDocumento(models.TextChoices):
        CC = 'CC', 'Cédula de ciudadanía'
        TI = 'TI', 'Tarjeta de identidad'
        CE = 'CE', 'Cédula de extranjería'
        PA = 'PA', 'Pasaporte'
        RC = 'RC', 'Registro civil'

    class Sexo(models.TextChoices):
        FEMENINO = 'F', 'Femenino'
        MASCULINO = 'M', 'Masculino'

    # PROTECT: no se puede borrar una nutricionista con pacientes; se desactiva su cuenta.
    nutricionista = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='pacientes',
    )
    nombres = models.CharField(max_length=100)
    apellidos = models.CharField(max_length=100)
    tipo_documento = models.CharField(max_length=2, choices=TipoDocumento.choices)
    # Se guarda normalizado (sin espacios, puntos ni guiones): ver PacienteSerializer.
    numero_documento = models.CharField(max_length=20)
    fecha_nacimiento = models.DateField()
    # Sexo biológico: es el que usan las ecuaciones y tablas de referencia nutricionales.
    sexo = models.CharField('sexo biológico', max_length=1, choices=Sexo.choices)
    telefono = models.CharField(
        max_length=20, blank=True,
        validators=[RegexValidator(r'^\+?[\d\s\-()]{7,20}$', 'Teléfono inválido.')],
    )
    email = models.EmailField(blank=True)
    notas = models.TextField(blank=True)

    # Ley 1581 de 2012: los datos de salud son sensibles y requieren autorización expresa.
    consentimiento_datos = models.BooleanField(default=False)
    # La pone el servidor (save()), nunca el cliente: es la evidencia de cuándo se autorizó.
    fecha_consentimiento = models.DateTimeField(null=True, blank=True, editable=False)

    activo = models.BooleanField(default=True)  # borrado lógico
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        # La BD de Neon usa la collation C (orden por bytes): "Álvarez" y "Ñuñez" quedarían
        # después de "Zapata". es-x-icu ordena como un diccionario en español.
        ordering = [
            Collate('apellidos', 'es-x-icu').asc(),
            Collate('nombres', 'es-x-icu').asc(),
            'id',
        ]
        constraints = [
            # Incluye a los inactivos: así no se duplica la historia de un paciente archivado.
            models.UniqueConstraint(
                fields=['nutricionista', 'tipo_documento', 'numero_documento'],
                name='paciente_documento_unico_por_nutricionista',
                violation_error_message='Ya tienes un paciente con ese documento.',
            ),
            # Defensa en la propia BD: ninguna vía (API, admin, shell) crea pacientes sin consentimiento.
            models.CheckConstraint(
                condition=Q(consentimiento_datos=True),
                name='paciente_con_consentimiento',
                violation_error_message='El paciente debe autorizar el tratamiento de sus datos.',
            ),
        ]

    def __str__(self):
        return f'{self.apellidos}, {self.nombres} ({self.tipo_documento} {self.numero_documento})'

    def save(self, *args, **kwargs):
        if self.consentimiento_datos and self.fecha_consentimiento is None:
            self.fecha_consentimiento = timezone.now()
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = {*kwargs['update_fields'], 'fecha_consentimiento'}
        super().save(*args, **kwargs)

    @property
    def edad(self):
        """Años cumplidos hoy (zona horaria del proyecto). No se guarda: cambia cada día."""
        nacimiento = self.fecha_nacimiento
        if nacimiento is None:  # p. ej. formulario de alta del admin, aún vacío
            return None
        hoy = timezone.localdate()
        no_ha_cumplido = (hoy.month, hoy.day) < (nacimiento.month, nacimiento.day)
        return hoy.year - nacimiento.year - no_ha_cumplido


class Valoracion(models.Model):
    """Datos de cada consulta. Pertenece a la nutricionista a través de su paciente."""

    paciente = models.ForeignKey(Paciente, on_delete=models.CASCADE, related_name='valoraciones')
    fecha = models.DateField()
    peso_kg = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('0.5')), MaxValueValidator(Decimal('400'))],
    )
    talla_cm = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('30')), MaxValueValidator(Decimal('250'))],
    )
    circunferencia_cintura_cm = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True,
        validators=[MinValueValidator(Decimal('20')), MaxValueValidator(Decimal('250'))],
    )
    notas = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'valoración'
        verbose_name_plural = 'valoraciones'
        ordering = ['-fecha', '-id']  # la más reciente primero

    def __str__(self):
        return f'{self.paciente} — {self.fecha}'

    @property
    def imc(self):
        """
        Índice de masa corporal = peso (kg) / talla (m)². None si falta peso o talla.
        En menores de 18 años NO es diagnóstico por sí solo (requiere percentiles/puntaje Z OMS).
        """
        if self.peso_kg is None or self.talla_cm is None:
            return None
        talla_m = Decimal(self.talla_cm) / 100
        return (Decimal(self.peso_kg) / (talla_m * talla_m)).quantize(Decimal('0.01'), ROUND_HALF_UP)
