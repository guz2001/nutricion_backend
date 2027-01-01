"""
Configuración base de Django — compartida por todos los entornos.
Importada por development.py y production.py.
"""

from datetime import timedelta
from pathlib import Path

import dj_database_url
from decouple import config

# Raíz del proyecto (la carpeta nutricion_backend/)
# __file__ es este archivo: config/settings/base.py
# .parent sube un nivel: config/settings/ → config/
# .parent otra vez: config/ → nutricion_backend/ (la raíz)
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Clave secreta — viene del .env, nunca hardcodeada
SECRET_KEY = config('SECRET_KEY')

# Apps instaladas — Django nativo + las que agregamos
INSTALLED_APPS = [
    # Apps de Django
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.postgres',  # habilita el lookup __unaccent (búsqueda de pacientes sin tildes)
    # Apps de terceros
    'rest_framework',
    'corsheaders',
    'django_filters',
    'rest_framework_simplejwt.token_blacklist',  # tablas para invalidar refresh tokens (logout/rotación)
    'apps.alimentos',
    'apps.cuentas',
    'apps.pacientes',
]

# Modelo de usuario propio (la nutricionista). Debe existir antes de la primera
# migración de admin/auth; ver la Fase 1 en CHANGELOG.md.
AUTH_USER_MODEL = 'cuentas.Usuario'

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # WhiteNoise sirve /static/ (CSS/JS del admin y de la API navegable) desde el propio
    # proceso de Django: en Render no hay nginx delante. Va justo después de SecurityMiddleware.
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',  # CORS — debe ir alto en la lista
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# Módulo de URLs principal
ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Base de datos PostgreSQL. Dos formas de configurarla (gana la primera que exista):
#   1. DATABASE_URL: una sola cadena, como la que da Neon en "Connect". Es la que se usa en Render.
#      Se exige SSL siempre (ssl_require=True): está pensada para bases en la nube.
#   2. Variables DB_* sueltas: cómodo en local (PostgreSQL propio o Neon).
# CONN_MAX_AGE: segundos que Django reutiliza una conexión (0 = abrir y cerrar en cada petición).
# Abrir una conexión TLS a Neon cuesta ~decenas de ms, así que en producción conviene 60 o más.
CONN_MAX_AGE = config('CONN_MAX_AGE', default=0, cast=int)
DATABASE_URL = config('DATABASE_URL', default='')

if DATABASE_URL:
    DATABASES = {
        'default': dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=CONN_MAX_AGE,
            conn_health_checks=CONN_MAX_AGE > 0,  # descarta conexiones reutilizadas que ya murieron
            ssl_require=True,
        ),
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': config('DB_NAME'),
            'USER': config('DB_USER'),
            'PASSWORD': config('DB_PASSWORD'),
            'HOST': config('DB_HOST', default='localhost'),
            'PORT': config('DB_PORT', default='5432'),
            'CONN_MAX_AGE': CONN_MAX_AGE,
            'CONN_HEALTH_CHECKS': CONN_MAX_AGE > 0,
            'OPTIONS': {
                # Bases en la nube (Neon, Supabase…) exigen SSL: usar DB_SSLMODE=require.
                # 'prefer' intenta SSL y, si el servidor no lo ofrece, conecta sin cifrar (PostgreSQL local).
                'sslmode': config('DB_SSLMODE', default='prefer'),
            },
        }
    }

# El pooler de Neon (host con "-pooler") es PgBouncer en modo transaction: cada consulta puede ir
# por una conexión distinta, y los cursores del lado del servidor (los usa .iterator()) se rompen.
if '-pooler' in (DATABASES['default'].get('HOST') or ''):
    DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True

# Internacionalización
LANGUAGE_CODE = 'es-co'
TIME_ZONE = 'America/Bogota'
USE_I18N = True
USE_TZ = True

# Archivos estáticos
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'  # destino de `collectstatic` (admin y Browsable API)
# Almacenamiento por defecto (desarrollo y tests). Producción lo cambia por el de WhiteNoise
# con manifest; aquí no, porque el manifest exige correr collectstatic antes de cada test.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}

# Caché en la base de datos (tabla django_cache, se crea con `python manage.py createcachetable`).
# La usa el límite de intentos de login: así los procesos de gunicorn comparten los contadores
# y no se pierden cuando Render duerme el servicio. Con la caché en memoria, cada proceso
# llevaba su propia cuenta y el límite real era el doble e irregular.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'django_cache',
    },
}

# Campo PK por defecto
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Configuración de Django REST Framework
# El navegador solo deja leer al JS del frontend las cabeceras listadas aquí.
# Retry-After: segundos de espera tras un 429 del login.
CORS_EXPOSE_HEADERS = ['Retry-After']

REST_FRAMEWORK = {
    # Quién es el usuario de cada petición:
    # - JWT: el frontend envía "Authorization: Bearer <access>".
    # - Sesión: la cookie del admin; permite usar la API navegable tras entrar en /admin/.
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    # Los filtros (grupo_id, poblacion, q) viven en apps/alimentos/filters.py
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
    ],
    # Defensa en profundidad: aunque los ViewSets son de solo lectura, cualquier
    # endpoint nuevo exige autenticación para escribir.
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    # Los Decimal se envían como texto ("120.000") para no perder precisión.
    # El frontend debe convertirlos (Number/parseFloat) antes de sumar.
    'COERCE_DECIMAL_TO_STRING': True,
    # Límite de intentos de login (apps/cuentas/throttles.py). Formato "N/periodo":
    # periodo = s, min, h o d. Superarlo → 429 con la cabecera Retry-After.
    'DEFAULT_THROTTLE_RATES': {
        'login_ip': config('LOGIN_RATE_IP', default='20/min'),
        'login_usuario': config('LOGIN_RATE_USUARIO', default='10/h'),
    },
    # Cuántos proxies hay delante de Django y añaden su IP a X-Forwarded-For.
    # Vacío: se usa la cabecera completa como identificador (seguro, pero un atacante puede
    # variarla para esquivar el límite por IP; el límite por usuario no se ve afectado).
    'NUM_PROXIES': config('NUM_PROXIES', default='', cast=lambda v: int(v) if v else None),
}

# Tokens JWT (djangorestframework-simplejwt). Se firman con SECRET_KEY:
# si cambia SECRET_KEY, todos los tokens emitidos dejan de valer.
SIMPLE_JWT = {
    # access: corto, viaja en cada petición. Si se filtra, caduca pronto.
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    # refresh: solo sirve para pedir un access nuevo; la sesión dura como máximo 7 días sin actividad.
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    # Cada refresh devuelve un refresh NUEVO y el anterior queda en la blacklist:
    # un refresh robado solo sirve una vez.
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,  # rellena last_login al iniciar sesión (visible en el admin)
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# Los modelos son managed=False: este runner crea sus tablas en la BD de pruebas.
TEST_RUNNER = 'config.test_runner.UnmanagedModelsTestRunner'
