from rest_framework import viewsets

from apps.alimentos.filters import AlimentoFilter, GrupoAlimentoFilter
from apps.alimentos.models import Alimento, GrupoAlimento
from apps.alimentos.serializers import (
    AlimentoAllSerializer,
    AlimentoListSerializer,
    GrupoAlimentoSerializer,
)


class FiltrarSoloEnListadoMixin:
    """
    DRF también aplica los filtros en el detalle (get_object usa filter_queryset).
    Así, /api/alimentos/5/?poblacion=niños daría 404 aunque el alimento exista.
    Los filtros son del listado, de modo que en las demás acciones se omiten.
    """

    def filter_queryset(self, queryset):
        if self.action != 'list':
            return queryset
        return super().filter_queryset(queryset)


# ReadOnlyModelViewSet: solo GET (list y retrieve). La base de datos es la fuente
# de verdad (managed=False) y la API es un catálogo de consulta, no de edición.
class GrupoAlimentoViewSet(FiltrarSoloEnListadoMixin, viewsets.ReadOnlyModelViewSet):
    queryset = GrupoAlimento.objects.all()
    serializer_class = GrupoAlimentoSerializer
    filterset_class = GrupoAlimentoFilter


class AlimentoViewSet(FiltrarSoloEnListadoMixin, viewsets.ReadOnlyModelViewSet):
    queryset = Alimento.objects.select_related('grupo')  # evita 1 consulta extra por alimento al serializar el grupo
    filterset_class = AlimentoFilter

    def get_serializer_class(self):
        # Listado → serializer corto; detalle → todos los campos.
        if self.action == 'list':
            return AlimentoListSerializer
        return AlimentoAllSerializer
