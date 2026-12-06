from django.contrib import admin

from apps.pacientes.models import Paciente, Valoracion

# Ojo: el admin ve los pacientes de TODAS las nutricionistas (datos de salud).
# Mantener pocas cuentas con is_staff.


class ValoracionInline(admin.TabularInline):
    model = Valoracion
    extra = 0
    fields = ['fecha', 'peso_kg', 'talla_cm', 'circunferencia_cintura_cm', 'imc', 'notas']
    readonly_fields = ['imc']


@admin.register(Paciente)
class PacienteAdmin(admin.ModelAdmin):
    list_display = ['apellidos', 'nombres', 'tipo_documento', 'numero_documento', 'nutricionista', 'activo']
    list_filter = ['activo', 'sexo', 'nutricionista']
    search_fields = ['nombres', 'apellidos', 'numero_documento']
    list_select_related = ['nutricionista']
    readonly_fields = ['edad', 'fecha_consentimiento', 'creado_en', 'actualizado_en']
    inlines = [ValoracionInline]


@admin.register(Valoracion)
class ValoracionAdmin(admin.ModelAdmin):
    list_display = ['paciente', 'fecha', 'peso_kg', 'talla_cm', 'imc']
    list_select_related = ['paciente']
    search_fields = ['paciente__nombres', 'paciente__apellidos', 'paciente__numero_documento']
    readonly_fields = ['imc', 'creado_en']
    date_hierarchy = 'fecha'
