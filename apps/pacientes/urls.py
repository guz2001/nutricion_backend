from rest_framework.routers import DefaultRouter

from apps.pacientes.views import PacienteViewSet, ValoracionViewSet

router = DefaultRouter()
router.register('pacientes', PacienteViewSet, basename='paciente')
router.register('valoraciones', ValoracionViewSet, basename='valoracion')

urlpatterns = router.urls
