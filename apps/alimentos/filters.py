import django_filters
from django.contrib.postgres.search import TrigramSimilarity

from apps.alimentos.models import Alimento, GrupoAlimento

# Regla de negocio: qué valores de la columna `poblacion` son aptos para cada
# población consultada. Un alimento marcado 'niños_y_adultos' sirve tanto para
# niños como para adultos, por eso aparece al filtrar por cualquiera de los dos.
# Si la regla cambia, se modifica SOLO aquí (la usan alimentos y grupos).
POBLACIONES_EQUIVALENTES = {
    'niños': ['niños', 'niños_y_adultos'],
    'adultos': ['adultos', 'niños_y_adultos'],
    'niños_y_adultos': ['niños', 'adultos', 'niños_y_adultos'],
    'menores_de_dos_anios': ['menores_de_dos_anios'],
}

# Similitud mínima (0 a 1) para que un alimento cuente como resultado de `q`.
# pg_trgm usa 0.3 por defecto; aquí se deja más permisivo para tolerar errores
# de escritura en nombres cortos.
UMBRAL_SIMILITUD = 0.1


class AlimentoFilter(django_filters.FilterSet):
    # ?grupo_id=1 → filtra por la columna real `grupo` (FK).
    grupo_id = django_filters.NumberFilter(field_name='grupo')

    # ChoiceFilter valida el valor: algo fuera de POBLACION_CHOICES devuelve 400
    # en vez de llegar a PostgreSQL y romper con un 500 contra el ENUM.
    poblacion = django_filters.ChoiceFilter(
        choices=Alimento.POBLACION_CHOICES,
        method='filtrar_poblacion',
    )

    # ?q=arroz → búsqueda por similitud de trigramas (requiere la extensión pg_trgm).
    q = django_filters.CharFilter(method='buscar_por_similitud')

    class Meta:
        model = Alimento
        fields = ['grupo_id', 'poblacion', 'q']

    def filtrar_poblacion(self, queryset, name, value):
        return queryset.filter(poblacion__in=POBLACIONES_EQUIVALENTES[value])

    def buscar_por_similitud(self, queryset, name, value):
        value = value.strip()
        if not value:  # ?q=   (solo espacios) se trata como "sin búsqueda"
            return queryset
        return (
            queryset
            .annotate(parecido=TrigramSimilarity('nombre', value))
            .filter(parecido__gt=UMBRAL_SIMILITUD)
            # 'nombre' e 'id' desempatan: orden estable entre páginas.
            .order_by('-parecido', 'nombre', 'id')
        )


class GrupoAlimentoFilter(django_filters.FilterSet):
    # ?poblacion=adultos → grupos que tienen al menos un alimento apto para esa población.
    poblacion = django_filters.ChoiceFilter(
        choices=Alimento.POBLACION_CHOICES,
        method='filtrar_poblacion',
    )

    class Meta:
        model = GrupoAlimento
        fields = ['poblacion']

    def filtrar_poblacion(self, queryset, name, value):
        # distinct(): el JOIN con alimentos repetiría el grupo una vez por alimento.
        return queryset.filter(
            alimento__poblacion__in=POBLACIONES_EQUIVALENTES[value]
        ).distinct()
