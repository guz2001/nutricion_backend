from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.alimentos.views import FiltrarSoloEnListadoMixin
from apps.pacientes.filters import PacienteFilter
from apps.pacientes.models import Paciente, Valoracion
from apps.pacientes.serializers import PacienteSerializer, ValoracionSerializer

# AISLAMIENTO ENTRE NUTRICIONISTAS
# Todo acceso parte de get_queryset(), que filtra por el usuario autenticado.
# Un paciente ajeno simplemente "no existe" para la consulta → DRF responde 404
# (no 403, que revelaría que el id existe).


class PacienteViewSet(FiltrarSoloEnListadoMixin, viewsets.ModelViewSet):
    """
    /api/pacientes/                     GET (lista), POST (crear)
    /api/pacientes/{id}/                GET, PUT, PATCH, DELETE (borrado lógico)
    /api/pacientes/{id}/valoraciones/   GET (lista), POST (crear)
    """

    permission_classes = [IsAuthenticated]
    filterset_class = PacienteFilter

    def get_queryset(self):
        return Paciente.objects.filter(nutricionista=self.request.user)

    def get_serializer_class(self):
        if self.action == 'valoraciones':
            return ValoracionSerializer
        return PacienteSerializer

    def perform_create(self, serializer):
        serializer.save(nutricionista=self.request.user)

    def perform_destroy(self, instance):
        # Borrado lógico: la historia clínica se conserva y el paciente se puede reactivar.
        instance.activo = False
        instance.save(update_fields=['activo', 'actualizado_en'])

    @action(detail=True, methods=['get', 'post'])
    def valoraciones(self, request, pk=None):
        paciente = self.get_object()  # 404 si el paciente no es de este usuario

        if request.method == 'POST':
            if not paciente.activo:
                raise ValidationError({'paciente': 'El paciente está inactivo. Reactívalo para registrar valoraciones.'})
            serializer = self.get_serializer(data=request.data, context={**self.get_serializer_context(), 'paciente': paciente})
            serializer.is_valid(raise_exception=True)
            serializer.save(paciente=paciente)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        pagina = self.paginate_queryset(paciente.valoraciones.all())
        return self.get_paginated_response(self.get_serializer(pagina, many=True).data)


class ValoracionViewSet(
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """/api/valoraciones/{id}/  GET, PUT, PATCH, DELETE. Se crean desde el paciente."""

    permission_classes = [IsAuthenticated]
    serializer_class = ValoracionSerializer

    def get_queryset(self):
        return Valoracion.objects.filter(
            paciente__nutricionista=self.request.user,
        ).select_related('paciente')
