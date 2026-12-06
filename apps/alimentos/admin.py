from django.contrib import admin

from apps.alimentos.models import Alimento, GrupoAlimento


class SoloLecturaAdmin(admin.ModelAdmin):
    """
    El catálogo vive en PostgreSQL (managed=False) y es la fuente de verdad:
    en el admin se puede consultar, pero no añadir, cambiar ni borrar.
    Con has_change_permission=False Django muestra el detalle en modo lectura.
    """

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(GrupoAlimento)
class GrupoAlimentoAdmin(SoloLecturaAdmin):
    list_display = ['id', 'nombre']
    search_fields = ['nombre']


@admin.register(Alimento)
class AlimentoAdmin(SoloLecturaAdmin):
    list_display = ['id', 'nombre', 'grupo', 'poblacion', 'porcion_g', 'unidad_medida', 'kcal']
    list_filter = ['grupo', 'poblacion']
    search_fields = ['nombre']
    list_select_related = ['grupo']  # evita 1 consulta por fila al mostrar el grupo
