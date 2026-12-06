import django_filters
from django.db.models import Q

from apps.pacientes.models import Paciente
from apps.pacientes.serializers import normalizar_documento


class PacienteFilter(django_filters.FilterSet):
    # ?q=ana ruiz → cada palabra debe aparecer en nombres, apellidos o documento.
    # Ignora tildes y mayúsculas: "maria" encuentra "María" y "nunez" encuentra "Núñez".
    q = django_filters.CharFilter(method='buscar')
    # ?activo=true (por defecto) | false | todos. Otro valor → 400.
    activo = django_filters.ChoiceFilter(
        choices=[('true', 'Activos'), ('false', 'Inactivos'), ('todos', 'Todos')],
        method='filtrar_activo',
    )

    class Meta:
        model = Paciente
        fields = ['q', 'activo']

    def buscar(self, queryset, name, value):
        for palabra in value.split():
            # __unaccent (extensión unaccent de PostgreSQL, migración 0002) quita las tildes
            # a los dos lados de la comparación: UPPER(UNACCENT(nombres)) LIKE UPPER(UNACCENT('%maria%')).
            queryset = queryset.filter(
                Q(nombres__unaccent__icontains=palabra)
                | Q(apellidos__unaccent__icontains=palabra)
                | Q(numero_documento__icontains=normalizar_documento(palabra))
            )
        return queryset

    def filtrar_activo(self, queryset, name, value):
        if value == 'todos':
            return queryset
        return queryset.filter(activo=(value == 'true'))

    def filter_queryset(self, queryset):
        queryset = super().filter_queryset(queryset)
        # Sin ?activo= el listado muestra solo los activos (los inactivos son el "archivo").
        if not self.form.cleaned_data.get('activo'):
            queryset = queryset.filter(activo=True)
        return queryset
