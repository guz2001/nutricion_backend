import re

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from apps.pacientes.models import Paciente, Valoracion

# Documentos que solo admiten dígitos. CE y PA admiten letras y números.
DOCUMENTOS_NUMERICOS = {'CC', 'TI', 'RC'}


def normalizar_documento(valor):
    """'1.234.567-8 ' → '12345678'. Evita saltarse la restricción única cambiando el formato."""
    return re.sub(r'[\s.\-]', '', valor or '').upper()


class PacienteSerializer(serializers.ModelSerializer):
    edad = serializers.IntegerField(read_only=True)

    class Meta:
        model = Paciente
        # `nutricionista` NO está en fields: nunca se lee del body. La asigna la vista
        # (perform_create) con request.user.
        fields = [
            'id', 'nombres', 'apellidos', 'tipo_documento', 'numero_documento',
            'fecha_nacimiento', 'edad', 'sexo', 'telefono', 'email', 'notas',
            'consentimiento_datos', 'fecha_consentimiento', 'activo',
            'creado_en', 'actualizado_en',
        ]
        read_only_fields = ['fecha_consentimiento', 'creado_en', 'actualizado_en']

    def validate_numero_documento(self, valor):
        valor = normalizar_documento(valor)
        if not 3 <= len(valor) <= 20:
            raise serializers.ValidationError('Debe tener entre 3 y 20 caracteres.')
        return valor

    def validate_fecha_nacimiento(self, valor):
        if valor > timezone.localdate():
            raise serializers.ValidationError('No puede ser una fecha futura.')
        if valor.year < 1900:
            raise serializers.ValidationError('Fecha de nacimiento no válida.')
        return valor

    def validate(self, attrs):
        instancia = self.instance
        actual = lambda campo: attrs.get(campo, getattr(instancia, campo, None))  # noqa: E731

        # --- Consentimiento (Ley 1581) ---
        if instancia is None and not attrs.get('consentimiento_datos'):
            raise serializers.ValidationError({
                'consentimiento_datos': 'Es obligatorio: el paciente debe autorizar el tratamiento '
                                        'de sus datos de salud (Ley 1581 de 2012).',
            })
        if instancia is not None and attrs.get('consentimiento_datos') is False:
            raise serializers.ValidationError({
                'consentimiento_datos': 'No se puede retirar por la API. Para dejar de tratar los '
                                        'datos, desactiva al paciente.',
            })

        # --- Formato del documento según su tipo ---
        tipo, numero = actual('tipo_documento'), actual('numero_documento')
        if tipo in DOCUMENTOS_NUMERICOS and not numero.isdigit():
            raise serializers.ValidationError({'numero_documento': f'Para {tipo} solo se permiten dígitos.'})
        if not numero.isalnum():
            raise serializers.ValidationError({'numero_documento': 'Solo letras y números.'})

        # --- Documento único por nutricionista (incluye inactivos) ---
        # DRF no lo valida solo porque `nutricionista` no es un campo del serializer.
        duplicado = Paciente.objects.filter(
            nutricionista=self.context['request'].user, tipo_documento=tipo, numero_documento=numero,
        )
        if instancia is not None:
            duplicado = duplicado.exclude(pk=instancia.pk)
        existente = duplicado.first()
        if existente:
            if existente.activo:
                raise serializers.ValidationError({'numero_documento': 'Ya tienes un paciente con ese documento.'})
            # Inactivo (archivado): el id va en un campo aparte para que el frontend
            # ofrezca "Reactivar" (PATCH {"activo": true}) sin interpretar el texto.
            raise serializers.ValidationError({
                'numero_documento': 'Ya tienes un paciente archivado (inactivo) con ese documento. Puedes reactivarlo.',
                'paciente_inactivo': existente.id,
            })
        return attrs

    # Si dos peticiones simultáneas pasan la validación, la restricción de la BD
    # decide; se traduce a 400 en vez de 500. atomic() crea un savepoint para que el
    # error no deje la transacción rota.
    def create(self, validated_data):
        return self._guardar(super().create, validated_data)

    def update(self, instance, validated_data):
        return self._guardar(lambda data: super(PacienteSerializer, self).update(instance, data), validated_data)

    def _guardar(self, operacion, validated_data):
        try:
            with transaction.atomic():
                return operacion(validated_data)
        except IntegrityError:
            raise serializers.ValidationError({'numero_documento': 'Ya tienes un paciente con ese documento.'})


class ValoracionSerializer(serializers.ModelSerializer):
    # De solo lectura: el paciente se fija por la URL al crear y nunca cambia
    # (si se pudiera editar, se podría "mover" una valoración a un paciente ajeno).
    paciente = serializers.PrimaryKeyRelatedField(read_only=True)
    # max_digits=None: el IMC es calculado y no debe fallar al serializar valores extremos.
    imc = serializers.DecimalField(max_digits=None, decimal_places=2, read_only=True)

    class Meta:
        model = Valoracion
        fields = [
            'id', 'paciente', 'fecha', 'peso_kg', 'talla_cm', 'circunferencia_cintura_cm',
            'imc', 'notas', 'creado_en',
        ]
        read_only_fields = ['creado_en']

    def validate_fecha(self, valor):
        if valor > timezone.localdate():
            raise serializers.ValidationError('No puede ser una fecha futura.')
        return valor

    def validate(self, attrs):
        # Al crear, la vista pasa el paciente en el contexto; al editar, es el de la instancia.
        paciente = self.context.get('paciente') or self.instance.paciente
        fecha = attrs.get('fecha', getattr(self.instance, 'fecha', None))
        if fecha and fecha < paciente.fecha_nacimiento:
            raise serializers.ValidationError({'fecha': 'No puede ser anterior al nacimiento del paciente.'})
        return attrs
