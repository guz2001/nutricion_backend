from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.cuentas.models import Usuario


# UserAdmin ya trae el formulario de contraseña (la guarda con hash), los
# permisos y los filtros. Las cuentas de nutricionistas se crean SOLO aquí:
# la API no tiene registro público.
@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    pass
