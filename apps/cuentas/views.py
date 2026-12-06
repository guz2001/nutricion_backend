from math import ceil

from rest_framework.exceptions import ErrorDetail, Throttled
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.cuentas.serializers import UsuarioSerializer
from apps.cuentas.throttles import LoginPorIPThrottle, LoginPorUsuarioThrottle


class LoginView(TokenObtainPairView):
    """
    POST /api/auth/token/ → {"access", "refresh"}.
    Igual que el de SimpleJWT, pero con límite de intentos: al superarlo responde
    429 {"detail": "..."} y la cabecera Retry-After (segundos que hay que esperar).
    """

    throttle_classes = [LoginPorIPThrottle, LoginPorUsuarioThrottle]

    def throttled(self, request, wait):
        exc = Throttled(wait)  # conserva exc.wait → cabecera Retry-After
        texto = 'Demasiados intentos de inicio de sesión.'
        if wait:
            texto += f' Inténtalo de nuevo en {ceil(wait)} segundos.'
        exc.detail = ErrorDetail(texto, code='throttled')
        raise exc


class MeView(APIView):
    """GET /api/auth/me/ → datos del usuario dueño del token."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UsuarioSerializer(request.user).data)
