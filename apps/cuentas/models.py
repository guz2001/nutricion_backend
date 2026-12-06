from django.contrib.auth.models import AbstractUser


class Usuario(AbstractUser):
    """
    Usuario propio del proyecto (la nutricionista).

    Hereda todo de AbstractUser (username, password, first_name, last_name,
    email, is_staff, is_active...). Aunque hoy no agrega campos, tenerlo desde
    ya permite añadirlos después con una migración normal; cambiar
    AUTH_USER_MODEL cuando ya hay datos es muy costoso.

    Se referencia SIEMPRE como settings.AUTH_USER_MODEL (en FKs) o
    get_user_model() (en código), nunca importando esta clase directamente.
    """

    class Meta:
        verbose_name = 'usuario'
        verbose_name_plural = 'usuarios'

    def __str__(self):
        nombre = self.get_full_name()
        return f'{nombre} ({self.username})' if nombre else self.username
