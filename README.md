
# NutriConsulta - Backend

## Descripción
Este proyecto es una API de **solo lectura** para conectar al frontend con el fin de consumir una base de datos de intercambios nutricionales. En estos datos se encuentran
macronutrientes, micronutrientes, población y grupos alimenticios.

## Requisitos previos
- **Python 3.12 o superior** (Django 6.0 no funciona con versiones anteriores).
- PostgreSQL con la base de datos `nutricion_db` ya existente (o cualquier otra; el nombre se configura en el `.env`).
- La extensión `pg_trgm` instalada en esa base de datos (la usa la búsqueda `?q=`):
  ```sql
  CREATE EXTENSION IF NOT EXISTS pg_trgm;
  ```

## Instalación
1. Crear entorno virtual: `python3.12 -m venv venv`
2. Activar entorno: `source venv/bin/activate`
3. Instalar dependencias: `pip install -r requirements.txt`

> `requirements.txt` solo debe contener las dependencias del proyecto. Para actualizarlo, usa el
> entorno virtual del proyecto, nunca el Python del sistema operativo.

## Configuración
1. Copiar `.env.example` a `.env`
2. Completar las variables. Cada una está explicada en `.env.example`:

   | Variable | Para qué sirve |
   |---|---|
   | `SECRET_KEY` | Clave secreta de Django |
   | `DB_NAME` | Nombre de la base de datos (p. ej. `nutricion_db`) |
   | `DB_USER` | Usuario de PostgreSQL |
   | `DB_PASSWORD` | Contraseña de ese usuario |
   | `DB_HOST` | Dónde corre PostgreSQL (por defecto `localhost`) |
   | `DB_PORT` | Puerto de PostgreSQL (por defecto `5432`) |
   | `ALLOWED_HOSTS` | *(solo producción)* dominios del servidor, separados por coma |
   | `CORS_ALLOWED_ORIGINS` | *(solo producción)* URLs del frontend, separadas por coma |
   | `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` | *(solo producción)* ajustes de HTTPS |

   `DEBUG` **no** es una variable del `.env`: depende del módulo de settings que se use.
   `config.settings.development` lo pone en `True` y `config.settings.production` en `False`.

3. Ejecutar `python manage.py migrate`. Esto crea **solo** las tablas internas de Django (usuarios, sesiones, admin).
   Las tablas `alimentos` y `grupos_alimentos` ya existen en la base de datos y Django no las toca (`managed=False`).

## Ejecutar el proyecto
- Desarrollo: `python manage.py runserver` (usa `config.settings.development`)
- La API queda disponible en http://127.0.0.1:8000/api/
- Producción: el servidor WSGI/ASGI (gunicorn, uvicorn…) usa `config/wsgi.py` / `config/asgi.py`,
  que cargan `config.settings.production`. Hay que definir `ALLOWED_HOSTS` y `CORS_ALLOWED_ORIGINS`.

## Endpoints disponibles
Todos son `GET`. Cualquier otro método devuelve `403` (anónimo) o `405` (autenticado).

| Endpoint | Filtros |
|---|---|
| `GET /api/alimentos/` | `grupo_id`, `poblacion`, `q`, `page` |
| `GET /api/alimentos/:id/` | — (los filtros no se aplican al detalle) |
| `GET /api/grupos/` | `poblacion`, `page` |
| `GET /api/grupos/:id/` | — |

### Filtro `poblacion`
Un alimento marcado `niños_y_adultos` es apto para niños y para adultos:

| `?poblacion=` | Devuelve alimentos marcados como |
|---|---|
| `niños` | `niños`, `niños_y_adultos` |
| `adultos` | `adultos`, `niños_y_adultos` |
| `niños_y_adultos` | `niños`, `adultos`, `niños_y_adultos` |
| `menores_de_dos_anios` | `menores_de_dos_anios` |

Un valor distinto devuelve `400`. La regla está en `POBLACIONES_EQUIVALENTES`
(`apps/alimentos/filters.py`). En `/api/grupos/` devuelve los grupos que tienen al menos un alimento apto.

### Búsqueda `q`
`?q=platano` busca por similitud de texto (tolera tildes faltantes y errores de escritura) y ordena del más
parecido al menos parecido.

### Formato de respuesta
- Los listados están paginados de 20 en 20 y ordenados por nombre (`count`, `next`, `previous`, `results`).
- Los valores nutricionales llegan como **texto** (`"kcal": "120.000"`) para no perder precisión decimal.
  En el frontend hay que convertirlos con `Number(...)` antes de sumarlos. Si no, `"120.000" + "90.000"` concatena.

## Tests
```bash
python manage.py test apps.alimentos
```
Necesitan PostgreSQL. El usuario de `DB_USER` debe poder crear bases de datos. El runner
`config/test_runner.py` crea en la base de datos de pruebas las tablas no gestionadas y la extensión `pg_trgm`.

## Conexión con el frontend
En desarrollo, el origen del frontend se configura en `config/settings/development.py`:
```python
ALLOWED_HOSTS = ['localhost', '127.0.0.1']

# CORS: permite que el frontend Astro (puerto 4321) consuma la API
CORS_ALLOWED_ORIGINS = [
    'http://localhost:4321',
    'http://127.0.0.1:4321',
]
```
En producción se define con las variables `ALLOWED_HOSTS` y `CORS_ALLOWED_ORIGINS` del `.env`.

## Notas técnicas
- La base de datos es preexistente (`managed=False` en los modelos).
- La restricción única de `alimentos` incluye columnas que admiten `NULL`. En PostgreSQL eso permite
  duplicados cuando alguna es `NULL`. Si es un problema, recrear la restricción con
  `UNIQUE NULLS NOT DISTINCT` (PostgreSQL 15+).
- Análisis de errores lógicos y su estado: [`docs/ANALISIS_ERRORES_LOGICOS.md`](docs/ANALISIS_ERRORES_LOGICOS.md).
- Historial de cambios y guía de actualización: [`CHANGELOG.md`](CHANGELOG.md).
- Si se desea cambiar la zona horaria lo hacemos en `config/settings/base.py`, sección Internacionalización:
  ```python
  LANGUAGE_CODE = 'es-co'
  TIME_ZONE = 'America/Bogota'
  USE_I18N = True
  USE_TZ = True
  ```
