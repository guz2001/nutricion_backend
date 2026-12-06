from django.contrib.auth import get_user_model
from rest_framework import serializers


class UsuarioSerializer(serializers.ModelSerializer):
    """Datos públicos del usuario autenticado. Nunca incluye la contraseña ni permisos."""

    # get_full_name() une first_name y last_name; si ambos están vacíos devuelve ''.
    nombre = serializers.CharField(source='get_full_name', read_only=True)

    class Meta:
        model = get_user_model()
        fields = ['id', 'username', 'nombre', 'email']
        read_only_fields = fields
