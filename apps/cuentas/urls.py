from django.urls import path
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from apps.cuentas.views import MeView

# Se montan bajo /api/ en config/urls.py.
urlpatterns = [
    # Login: {"username", "password"} → {"access", "refresh"}. Credenciales malas → 401.
    path('auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    # {"refresh"} → {"access", "refresh"}. Rota el refresh: el anterior queda invalidado.
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    # Logout: {"refresh"} → 200. Pone el refresh en la blacklist.
    # No exige access: así se puede cerrar sesión aunque el access ya haya caducado.
    # El access sigue valiendo hasta que expira (máx. 15 min): el frontend debe borrarlo.
    path('auth/logout/', TokenBlacklistView.as_view(), name='logout'),
    path('auth/me/', MeView.as_view(), name='me'),
]
