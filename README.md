
# NutriConsulta - Backend

## Descripción
API REST (Django 6 + Django REST Framework) para nutricionistas. Tiene dos partes:

- **Catálogo de alimentos** (solo lectura, público por ahora): intercambios nutricionales con
  macronutrientes, micronutrientes, población y grupos alimenticios.
- **Pacientes y valoraciones** (requiere login): cada nutricionista gestiona sus propios pacientes,
  **aislados** de los de las demás.

> ¿No programas? Lee [`docs/EXPLICACION_PROYECTO.md`](docs/EXPLICACION_PROYECTO.md): el proyecto explicado con analogías.

## Requisitos previos
- **Python 3.12 o superior** (Django 6.0 no funciona con versiones anteriores). Se prueba con 3.13.
- PostgreSQL (local o [Neon](https://neon.tech)) con las tablas `alimentos` y `grupos_alimentos` ya existentes.
- La extensión `pg_trgm` instalada en esa base de datos (la usa la búsqueda `?q=` del catálogo):
  ```sql
  CREATE EXTENSION IF NOT EXISTS pg_trgm;
  ```
  La extensión `unaccent` (búsqueda de pacientes sin tildes) la crea `migrate`; el usuario de la base
  debe tener permiso para crear extensiones.

## Instalación

### Linux / WSL / macOS
```bash
python3 -m venv venv              # o: uv venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # y completarlo (ver Configuración)
```

### Windows (PowerShell)
```powershell
py -3.13 -m venv venv
.\venv\Scripts\Activate.ps1
# Si PowerShell bloquea el script:  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
Copy-Item .env.example .env       # y completarlo (ver Configuración)
```
Los comandos `python manage.py ...` de este README son iguales en ambos sistemas.

> `requirements.txt` solo contiene las dependencias del proyecto, con la versión exacta.
> Para actualizarlo usa el entorno virtual del proyecto, nunca el Python del sistema operativo.

## Configuración
Copia `.env.example` a `.env` y complétalo. Cada variable está explicada ahí.

| Variable | Para qué sirve |
|---|---|
| `SECRET_KEY` | Clave secreta de Django. También firma los JWT: si cambia, se cierran todas las sesiones |
| `DATABASE_URL` | Cadena completa de conexión (p. ej. la de Neon). **Si existe, tiene prioridad** sobre las `DB_*`. Siempre exige SSL |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Conexión por partes (alternativa a `DATABASE_URL`) |
| `DB_SSLMODE` | `require` para Neon, `prefer` para PostgreSQL local |
| `CONN_MAX_AGE` | Segundos que se reutiliza una conexión (`0` en local, `60` en producción) |
| `ALLOWED_HOSTS` | *(producción)* dominios propios, separados por coma. En Render el `*.onrender.com` se añade solo |
| `CORS_ALLOWED_ORIGINS` | *(producción)* URLs del frontend, separadas por coma |
| `CORS_ALLOWED_ORIGIN_REGEXES` | *(producción, opcional)* orígenes por expresión regular, p. ej. las preview de Vercel: `^https://nutriconsulta-[a-z0-9-]+-guz2001s-projects\.vercel\.app$`. Se anclan con `^…$` solos |
| `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` | *(producción)* ajustes de HTTPS |

- `DEBUG` **no** es una variable del `.env`: depende del módulo de settings.
  `config.settings.development` lo pone en `True` y `config.settings.production` en `False`.
- **Neon en local:** usa el host **directo** (sin `-pooler`). Los tests crean y borran una base temporal,
  y el pooler deja sesiones abiertas que lo impiden. Con un host `-pooler`, Django desactiva solo
  los cursores del lado del servidor (`DISABLE_SERVER_SIDE_CURSORS`), que PgBouncer no soporta.

Después ejecuta `python manage.py migrate` y `python manage.py createcachetable`. Crean las tablas de
Django, de usuarios (`cuentas_usuario`), de tokens (`token_blacklist_*`), de pacientes (`pacientes_*`) y
la caché del límite de login (`django_cache`). Las tablas `alimentos` y
`grupos_alimentos` ya existen y Django no las toca (`managed=False`).

> ⚠️ **Base de datos que ya tenía `auth_user`** (anterior al usuario propio): antes de `migrate`
> hay que aplicar la "Estrategia A" descrita en [`CHANGELOG.md`](CHANGELOG.md).

## Ejecutar el proyecto
- Desarrollo: `python manage.py runserver` (usa `config.settings.development`).
- La API queda en http://127.0.0.1:8000/api/ y el admin en http://127.0.0.1:8000/admin/.

## Crear nutricionistas
No hay registro público: las cuentas las crea el administrador.

1. Crear el administrador (una sola vez): `python manage.py createsuperuser`.
2. Entrar a `/admin/` → **Cuentas → Usuarios → Añadir usuario**.
3. Poner usuario y contraseña. Después, en la ficha, completar nombre y email.
   **No** marcar "Es staff" para una nutricionista: el admin es solo para administradores
   (allí se ven los pacientes de todas).
4. Para dar de baja una cuenta, desmarcar **Activo** (no se puede borrar si tiene pacientes).

## Endpoints

### Autenticación (JWT)
| Endpoint | Body | Respuesta |
|---|---|---|
| `POST /api/auth/token/` | `{"username", "password"}` | `200 {"access", "refresh"}` · `401` credenciales inválidas · `429` demasiados intentos (cabecera `Retry-After`) |
| `POST /api/auth/token/refresh/` | `{"refresh"}` | `200 {"access", "refresh"}`. El refresh anterior queda invalidado |
| `POST /api/auth/logout/` | `{"refresh"}` | `200`. El refresh queda en la blacklist |
| `GET /api/auth/me/` | — | `200 {"id", "username", "nombre", "email"}` · `401` sin token |

- Header en las peticiones autenticadas: `Authorization: Bearer <access>`.
- El `access` dura **15 minutos** y el `refresh` **7 días**. Cada refresh se usa **una sola vez**.
- Un token caducado o inválido da `401` en **cualquier** endpoint, incluido el catálogo público.

### Catálogo (público, solo `GET`)
| Endpoint | Filtros |
|---|---|
| `GET /api/alimentos/` | `grupo_id`, `poblacion`, `q`, `page` |
| `GET /api/alimentos/:id/` | — (los filtros no se aplican al detalle) |
| `GET /api/grupos/` | `poblacion`, `page` |
| `GET /api/grupos/:id/` | — |

Otros métodos responden `401` (anónimo) o `405` (autenticado).

#### Filtro `poblacion`
Un alimento marcado `niños_y_adultos` es apto para niños y para adultos:

| `?poblacion=` | Devuelve alimentos marcados como |
|---|---|
| `niños` | `niños`, `niños_y_adultos` |
| `adultos` | `adultos`, `niños_y_adultos` |
| `niños_y_adultos` | `niños`, `adultos`, `niños_y_adultos` |
| `menores_de_dos_anios` | `menores_de_dos_anios` |

Un valor distinto devuelve `400`. La regla está en `POBLACIONES_EQUIVALENTES`
(`apps/alimentos/filters.py`). En `/api/grupos/` devuelve los grupos que tienen al menos un alimento apto.

#### Búsqueda `q`
`?q=platano` busca por similitud de texto (tolera tildes faltantes y errores de escritura) y ordena del más
parecido al menos parecido.

### Pacientes y valoraciones (requieren login)
| Endpoint | Métodos | Notas |
|---|---|---|
| `/api/pacientes/` | `GET`, `POST` | `?q=` (nombres, apellidos o documento; ignora tildes y mayúsculas) · `?activo=true` (por defecto), `false` o `todos` |
| `/api/pacientes/:id/` | `GET`, `PUT`, `PATCH`, `DELETE` | `DELETE` archiva (`activo=false`). Se reactiva con `PATCH {"activo": true}` |
| `/api/pacientes/:id/valoraciones/` | `GET`, `POST` | Más recientes primero. No se crean para pacientes inactivos |
| `/api/valoraciones/:id/` | `GET`, `PUT`, `PATCH`, `DELETE` | El paciente de una valoración no se puede cambiar |

- **Aislamiento:** cada nutricionista solo ve lo suyo. Un id ajeno responde `404`.
- **Consentimiento obligatorio** (Ley 1581 de 2012): `"consentimiento_datos": true` al crear.
  La `fecha_consentimiento` la pone el servidor.
- Documento único por nutricionista (`CC`, `TI`, `CE`, `PA`, `RC`). Se normaliza: `1.020.304` → `1020304`.
- `edad` e `imc` se calculan; no se envían.

Ejemplo de alta de paciente:
```json
{
  "nombres": "Laura", "apellidos": "Gómez",
  "tipo_documento": "CC", "numero_documento": "1020304050",
  "fecha_nacimiento": "1990-05-17", "sexo": "F",
  "consentimiento_datos": true
}
```

### Formato de respuesta
- Los listados están paginados de 20 en 20 (`count`, `next`, `previous`, `results`).
- Los decimales llegan como **texto** (`"kcal": "120.000"`, `"imc": "24.22"`) para no perder precisión.
  En el frontend hay que convertirlos con `Number(...)` antes de sumarlos. Si no, `"120.000" + "90.000"` concatena.

## Tests
```bash
python manage.py test
```
Necesitan PostgreSQL. El usuario de la base debe poder crear bases de datos (`neondb_owner` puede).
El runner `config/test_runner.py` crea en la base de pruebas las tablas no gestionadas y la extensión `pg_trgm`.
Con Neon, usar el host **directo** (ver Configuración).

## Despliegue en Render + Neon
El archivo [`render.yaml`](render.yaml) describe el servicio (plan free, región Virginia, cerca de Neon `us-east-1`).

1. **En Neon, rama `production`:** si la base tiene `auth_user` (proyecto anterior al usuario propio), aplicar
   la "Estrategia A" de `CHANGELOG.md`. Si no, el `migrate` del build falla con `InconsistentMigrationHistory`.
2. En Render: **New → Blueprint** → elegir este repositorio. Render lee `render.yaml`.
3. Completar las variables que pide el dashboard:
   - `DATABASE_URL`: Neon → **Connect** → rama `production` → **Pooled connection** (host con `-pooler`).
   - `CORS_ALLOWED_ORIGINS`: la URL del frontend en Vercel, sin barra final.
4. El build ejecuta `pip install`, `collectstatic`, `migrate` y `createcachetable`. El arranque es `gunicorn config.wsgi:application`.
5. Crear el administrador desde la **Shell** del servicio en Render: `python manage.py createsuperuser`
   (en el plan free no hay Shell: crearlo en local apuntando `DATABASE_URL` a la rama `production`).

Notas:
- La versión de Python la fija `.python-version` (`3.13`).
- `SECRET_KEY` la genera Render. Si se regenera, todos los JWT dejan de valer.
- En el plan free el servicio "duerme" tras 15 min sin tráfico: la primera petición tarda ~1 min.
- Verificación local de la configuración de producción:
  ```bash
  DJANGO_SETTINGS_MODULE=config.settings.production python manage.py check --deploy
  # Solo debe avisar security.W004 (HSTS en 0, intencional)
  ```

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
En producción se define con `CORS_ALLOWED_ORIGINS` (y `ALLOWED_HOSTS` si hay dominio propio).

## Notas técnicas
- Las tablas del catálogo son preexistentes (`managed=False` en los modelos).
- La restricción única de `alimentos` incluye columnas que admiten `NULL`. En PostgreSQL eso permite
  duplicados cuando alguna es `NULL`. Si es un problema, recrear la restricción con
  `UNIQUE NULLS NOT DISTINCT` (PostgreSQL 15+).
- Análisis de errores lógicos y su estado: [`docs/ANALISIS_ERRORES_LOGICOS.md`](docs/ANALISIS_ERRORES_LOGICOS.md).
- Historial de cambios y guía de actualización: [`CHANGELOG.md`](CHANGELOG.md).
- Zona horaria e idioma: `config/settings/base.py`, sección Internacionalización
  (`LANGUAGE_CODE = 'es-co'`, `TIME_ZONE = 'America/Bogota'`).
