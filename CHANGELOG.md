# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).
Las referencias `#N` apuntan a los hallazgos de [`docs/ANALISIS_ERRORES_LOGICOS.md`](docs/ANALISIS_ERRORES_LOGICOS.md).

---

## Estado del proyecto — 2027-01-01

**En producción** (backend en Render, frontend en Vercel, base Neon `production`): usuarios propios, login JWT,
pacientes aislados por nutricionista, valoraciones con IMC, búsqueda sin tildes, límite de intentos de login con
cuenta compartida, y `paciente_inactivo` para documentos de pacientes archivados (PR #9, que además añade la
variable opcional `CORS_ALLOWED_ORIGIN_REGEXES`). Backend fusionado hasta el PR #10.

Las entradas de abajo que decían "Sin publicar" ya están desplegadas, salvo la del 2026-12-03, que no se revisó.

**Pendiente**
- Límite de intentos en `/admin/login/`.
- Cerrar el catálogo con login.
- Fila en `alimentos_guardados` y borrado definitivo del backend antiguo (hoy suspendido).
- Avisos de `npm audit` en el frontend (rama `chore/avisos-seguridad-npm` sin fusionar).

**Herramientas:** agentes arquitecto, desarrollador y tester en
[`Claude-AGENTES`](https://github.com/guz2001/Claude-AGENTES).

---

## [Publicado] — Límite de login con cuenta compartida

Rama: `feature/limite-login-compartido`.

### Corregido
- En producción el límite de login llegaba al doble y era irregular: tras un `429` el intento siguiente
  podía dar `401`. Causa: la caché estaba en la memoria de cada proceso de gunicorn (hay 2) y cada uno
  contaba por su lado. Medido el 2026-12-06: el `429` llegó en el intento 20 en vez del 11.
- Ahora la caché está en la base de datos (`DatabaseCache`, tabla `django_cache`): una sola cuenta para
  todos los procesos, que además sobrevive cuando Render duerme el servicio.

### Qué hacer al actualizar
| Quién | Qué hacer |
|---|---|
| **Despliegue** | Nada: el build de `render.yaml` ejecuta `createcachetable`. Crea la tabla **nueva** `django_cache`; no toca ni borra nada |
| **Local** | `python manage.py createcachetable` una vez por base de datos (sin la tabla, el login da error 500) |
| **Frontend** | Nada |

---

## [Publicado] — Límite de intentos de login

Rama: `feature/limitar-login`.

### Añadido
- `POST /api/auth/token/` limita los intentos (correctos o no) con dos contadores:
  | Contador | Límite por defecto | Variable | Frena a… |
  |---|---|---|---|
  | Por **nombre de usuario** (sin distinguir mayúsculas ni espacios) | 10 por hora | `LOGIN_RATE_USUARIO` | quien prueba contraseñas contra una cuenta, aunque cambie de IP |
  | Por **IP** | 20 por minuto | `LOGIN_RATE_IP` | quien prueba muchos usuarios desde el mismo equipo |
- Al superarlo: `429 {"detail": "Demasiados intentos de inicio de sesión. Inténtalo de nuevo en N segundos."}`
  y la cabecera `Retry-After`. Mientras dura el bloqueo, ni la contraseña correcta entra.
- `apps/cuentas/throttles.py`, `LoginView` en `apps/cuentas/views.py`, 8 tests en `LimiteLoginTest`.
- `CORS_EXPOSE_HEADERS = ['Retry-After']`: sin esto el JS del frontend no puede leer esa cabecera.
- Variable `NUM_PROXIES` (vacía por defecto): cómo leer la IP real detrás de proxies.

### Limitaciones conocidas
- ~~Los contadores vivían en la memoria de cada proceso de gunicorn~~: corregido con la caché en base de datos
  (ver "Límite de login con cuenta compartida").
- Un atacante puede bloquear temporalmente la cuenta de otra persona fallando a propósito (máx. 1 hora).
- Con `NUM_PROXIES` vacío, el límite por IP se puede esquivar variando `X-Forwarded-For`; el límite por
  usuario no. Configurarlo solo tras comprobar cómo envía Render la IP.
- `/admin/login/` no tiene este límite (es el login de Django, no el de la API).

### Qué hacer al actualizar
| Quién | Qué hacer |
|---|---|
| **Despliegue** | Nada: sin migraciones ni variables obligatorias |
| **Frontend** | Manejar `429` en el login: mostrar `detail` (ya viene en español) y no reintentar solo |

---

## Despliegue en producción — 2026-12-06

- **API:** https://nutricion-backend-xq3n.onrender.com (Render, plan free, Blueprint `nutriconsulta`, rama `main`).
- **Base de datos:** Neon, rama `production`, por el pooler.
- **Frontend:** https://nutriconsulta-zeta.vercel.app, con `PUBLIC_API_URL` apuntando a la API nueva.

### Pasos ejecutados
1. Diagnóstico de solo lectura en `production`: `auth_user`, `django_admin_log` y `django_session` vacías.
2. **Estrategia A** aplicada (ver más abajo) y `migrate`: 18 migraciones (usuarios, admin, pacientes con
   `unaccent`, token_blacklist). Catálogo intacto: 553 alimentos y 14 grupos.
3. Blueprint de Render. El primer build falló por `corsheaders.E014`: `CORS_ALLOWED_ORIGINS` tenía una `/` final.
   Se corrigió la variable y el segundo build terminó bien (`No migrations to apply`).
4. Comprobado en la URL pública: catálogo `200`, pacientes sin token `401`, `http` → `https`, admin con
   estilos, CORS para el dominio de Vercel.

### Corregido después (rama `chore/post-despliegue`)
- `config/settings/limpieza.py`: producción quita la `/` final de `CORS_ALLOWED_ORIGINS` y acepta una URL
  completa por error en `ALLOWED_HOSTS` (`https://dominio/` → `dominio`). Así, un error de escritura en el
  panel ya no hace fallar el build.
- `config/tests.py`: 3 tests, uno de ellos carga la configuración de producción con los valores mal escritos de este despliegue.

### Pendiente tras el despliegue
- **Backend antiguo `nutricion-backend-6lyz.onrender.com`** (rama `pruebas-backend`, del 20 de septiembre): el
  frontend lo usaba hasta hoy y escribió 1 fila en `alimentos_guardados`. Suspenderlo en Render. Su login ya
  no funciona, porque `auth_user` se eliminó.
- **`alimentos_guardados`** tiene 1 fila en `production`. El backend nuevo no usa esa tabla. Decidir si se conserva.
- **Crear el superusuario de producción** desde local (`DB_HOST` = host directo de `production` + `createsuperuser`).
- **Dominios de preview de Vercel** (`nutriconsulta-<hash>-…vercel.app`) no están en CORS: las miniaturas y
  previews muestran "No pudimos conectar". Si se necesitan, usar `CORS_ALLOWED_ORIGIN_REGEXES`.
- Plan free: el servicio duerme tras 15 min sin tráfico (la primera petición tarda unos 50 s).

---

## [Publicado] — Búsqueda de pacientes sin tildes

Rama: `feature/busqueda-sin-tildes` (sale de `feature/usuarios-pacientes`).

### Cambiado
- `?q=` en `/api/pacientes/` ignora tildes y mayúsculas: `maria` encuentra "María" y `nunez` encuentra "Núñez".
  Usa el lookup `__unaccent` de Django sobre `nombres` y `apellidos` (el documento no lo necesita).

### Añadido
- Migración `pacientes.0002_extension_unaccent`: `CREATE EXTENSION IF NOT EXISTS unaccent`. No toca tablas.
- `django.contrib.postgres` en `INSTALLED_APPS` (necesario para `__unaccent`).
- Test `test_busqueda_ignora_tildes_y_mayusculas`.

### Qué hacer al actualizar
| Quién | Qué hacer |
|---|---|
| **Despliegue** | `python manage.py migrate` (el build de Render ya lo hace). El usuario de la BD debe poder crear extensiones; `neondb_owner` puede |
| **Frontend** | Nada. El parámetro `?q=` es el mismo |

Estado: ✅ migración aplicada en las ramas Neon `dev` y `production`.

Nota: la búsqueda no usa índice (`UNACCENT` sobre cada fila). Es suficiente para los pacientes de una
nutricionista. Si algún día hay decenas de miles, crear un índice de expresión con una función `IMMUTABLE`.

---

## [Publicado] — Usuarios y pacientes

Rama: `feature/usuarios-pacientes`.

### ⚠️ Cambios incompatibles: qué hacer al actualizar

| Quién | Qué cambia | Qué hacer |
|---|---|---|
| **Base de datos** | `AUTH_USER_MODEL = 'cuentas.Usuario'`. La tabla de usuarios pasa de `auth_user` a `cuentas_usuario` | En **cada** base (rama Neon) donde se despliegue, aplicar la "Estrategia A" de abajo **antes** de `migrate`. Solo es válido si `auth_user` está vacía |
| **Desarrolladores** | Para correr los tests contra Neon, `DB_HOST` debe ser la conexión **directa** (sin `-pooler`) | Quitar `-pooler` del host en el `.env` local |
| **Frontend / clientes** | Una escritura anónima (`POST`/`PUT`/`PATCH`/`DELETE`) responde **`401`** en vez de `403` | Nada, salvo que se compruebe el código `403`. Sigue bloqueada igual |
| **Frontend / clientes** | Si se envía `Authorization: Bearer <token>` con un token caducado o inválido, **cualquier** endpoint responde `401`, incluido el catálogo público | No enviar el header en el catálogo, o renovar el token antes (ver `/api/auth/token/refresh/`) |
| **Despliegue** | Nueva dependencia `djangorestframework-simplejwt` y app `token_blacklist` | `pip install -r requirements.txt` y `python manage.py migrate` |
| **Despliegue** | Nuevas dependencias `gunicorn`, `whitenoise` y `dj-database-url` | `pip install -r requirements.txt` |
| **Despliegue** | Si existe `DATABASE_URL`, **tiene prioridad** sobre las `DB_*` y exige SSL | No definirla en local si se usa PostgreSQL sin SSL |
| **Despliegue** | Producción guarda los estáticos con manifest (WhiteNoise) | Ejecutar `collectstatic` antes de arrancar. Sin él, el admin da error 500 |
| **Despliegue** | `ALLOWED_HOSTS` ya no es obligatoria en producción. En Render se añade `RENDER_EXTERNAL_HOSTNAME` | Fuera de Render, definirla igualmente: vacía significa que todas las peticiones dan `400` |
| **Despliegue** | Primer despliegue sobre una base con `auth_user` | Aplicar la "Estrategia A" en esa base **antes** del build de Render, que ejecuta `migrate` |
| **Frontend** | Nuevos endpoints `/api/auth/*`, `/api/pacientes/*` y `/api/valoraciones/*` | Nada para lo existente. Ver README → "Endpoints" para usarlos |

#### Estrategia A: reinicio limpio de las tablas de usuario

Se usó porque `auth_user`, `django_admin_log` y `django_session` estaban vacías
(diagnóstico del 2026-12-05). `alimentos`, `grupos_alimentos` y `alimentos_guardados` no se tocan.

```sql
BEGIN;
DROP TABLE django_admin_log;
DROP TABLE auth_user_groups;
DROP TABLE auth_user_user_permissions;
DROP TABLE auth_user;
DELETE FROM django_migrations WHERE app = 'admin';
COMMIT;
-- después: python manage.py migrate
```

Sin el `DELETE` de `django_migrations`, `migrate` falla con `InconsistentMigrationHistory`:
`admin.0001` figuraría aplicada antes que su nueva dependencia `cuentas.0001`.

Estado: ✅ aplicada en la rama Neon `dev` (2026-12-05) y en `production` (2026-12-06, antes del primer
despliegue en Render).

### Añadido
- **Fase 1:** app `apps/cuentas` con `Usuario(AbstractUser)`, registrado en el admin con `UserAdmin`.
  Las cuentas de nutricionistas se crean solo desde `/admin/` (no hay registro público).
- `Alimento` y `GrupoAlimento` en el admin, **solo lectura** (sin añadir, cambiar ni borrar).
- `apps/cuentas/tests.py`: usuario propio, hash de contraseña, admin y catálogo de solo lectura.
- **Fase 2:** login con JWT (`djangorestframework-simplejwt==5.5.1`).

  | Endpoint | Body | Respuesta |
  |---|---|---|
  | `POST /api/auth/token/` | `{"username", "password"}` | `200 {"access", "refresh"}` · `401` si las credenciales fallan |
  | `POST /api/auth/token/refresh/` | `{"refresh"}` | `200 {"access", "refresh"}`. El refresh anterior queda invalidado |
  | `POST /api/auth/logout/` | `{"refresh"}` | `200`. El refresh pasa a la blacklist |
  | `GET /api/auth/me/` | — (header `Authorization: Bearer <access>`) | `200 {"id", "username", "nombre", "email"}` · `401` sin token |

  - `access` dura 15 minutos y `refresh` 7 días. `ROTATE_REFRESH_TOKENS` y `BLACKLIST_AFTER_ROTATION` activos.
  - Autenticación por JWT y también por sesión (admin y API navegable).
  - `UPDATE_LAST_LOGIN`: el login rellena `last_login`.
  - 17 tests nuevos en `JWTTest`.
- **Fase 3:** app `apps/pacientes` con `Paciente` y `Valoracion`. Todos los endpoints exigen login.

  | Endpoint | Métodos | Notas |
  |---|---|---|
  | `/api/pacientes/` | `GET`, `POST` | Filtros: `?q=` (nombres, apellidos o documento) y `?activo=true` (por defecto), `false` o `todos` |
  | `/api/pacientes/{id}/` | `GET`, `PUT`, `PATCH`, `DELETE` | `DELETE` = borrado lógico (`activo=false`). Se reactiva con `PATCH {"activo": true}` |
  | `/api/pacientes/{id}/valoraciones/` | `GET`, `POST` | Más recientes primero. No se crean si el paciente está inactivo (`400`) |
  | `/api/valoraciones/{id}/` | `GET`, `PUT`, `PATCH`, `DELETE` | `paciente` es de solo lectura: una valoración no se puede mover a otro paciente |

  **Aislamiento entre nutricionistas:** `get_queryset()` filtra por `nutricionista=request.user`
  (valoraciones: `paciente__nutricionista=request.user`). Un id ajeno responde `404`, no `403`.
  `nutricionista` no forma parte del serializer: lo asigna `perform_create`.

  **Reglas de datos:**
  - `consentimiento_datos=true` es obligatorio al crear (Ley 1581 de 2012). Además hay un `CheckConstraint`
    en la BD. `fecha_consentimiento` la pone el servidor y no se puede retirar el consentimiento por la API.
  - Documento único por (`nutricionista`, `tipo_documento`, `numero_documento`), incluidos los inactivos.
    Se normaliza (`1.020.304-050` → `1020304050`). CC, TI y RC: solo dígitos. CE y PA: letras y números.
  - Fechas: ni nacimiento ni valoración en el futuro. Una valoración no puede ser anterior al nacimiento.
  - Rangos: peso 0,5–400 kg · talla 30–250 cm · cintura 20–250 cm.
  - `edad` (años cumplidos) e `imc` (2 decimales, `null` si falta peso o talla) se calculan, no se guardan.
  - Orden de pacientes con la collation `es-x-icu` (tildes y Ñ como en un diccionario español).
  - 52 tests nuevos en `apps/pacientes/tests.py` (13 de aislamiento).
- **Fase 4:** preparación del despliegue en Render + Neon.
  - `gunicorn==27.0.1`, `whitenoise==6.12.0` y `dj-database-url==3.1.2` (los dos últimos declaran soporte para Django 6).
  - `DATABASE_URL` (con `ssl_require=True`) y, si no existe, las `DB_*`. `CONN_MAX_AGE` configurable,
    con `CONN_HEALTH_CHECKS` cuando es mayor que 0.
  - Con un host `-pooler` (PgBouncer en modo transaction) se activa `DISABLE_SERVER_SIDE_CURSORS=True`.
  - `WhiteNoiseMiddleware`. `STORAGES` con manifest comprimido solo en producción; en desarrollo y
    tests se usa el almacenamiento normal, porque el manifest exige `collectstatic`.
  - `render.yaml` (plan free, región Virginia): build `pip install` + `collectstatic` + `migrate`,
    arranque `gunicorn config.wsgi:application`. `DJANGO_SETTINGS_MODULE` apunta a producción en el
    build, porque `manage.py` usa desarrollo por defecto.
  - `.python-version` = `3.13`. No se usa `PYTHON_VERSION`, porque Render la exige con el parche completo.
  - `.env.example` y `README.md` actualizados: endpoints, alta de nutricionistas, Windows y Render.
  - El host de ngrok ya se había quitado de `development.py` en `7ac65e7`.

### Pendiente
- **Migraciones en el build:** `preDeployCommand` (lo recomendado por Render) solo existe en planes de pago.
  Al cambiar de plan, mover `migrate` allí.
- **Crear el superusuario en producción:** el plan free de Render no tiene Shell. Hacerlo en local con
  `DATABASE_URL` apuntando a la rama `production`.
- **HSTS:** `SECURE_HSTS_SECONDS=0` (`security.W004`). Subirlo cuando HTTPS sea estable.
- **Catálogo público:** `/api/alimentos/` y `/api/grupos/` siguen accesibles sin login para no romper
  el frontend en producción. Cuando el frontend envíe el token, cambiar sus permisos a `IsAuthenticated`.
- ~~**Límite de intentos de login**~~: hecho en la rama `feature/limitar-login` (ver arriba).
  Añadir `ScopedRateThrottle` o similar antes de abrirlo en producción.
- El mensaje de login fallido de simplejwt llega en inglés (`No active account found…`).
- `apps/alimentos` no tiene migraciones en el código y `makemigrations --check` propone crear una
  `0001`. **No** se debe generar sin revisar: `django_migrations` ya tiene un `alimentos.0001` antiguo.
- **Orden del catálogo:** la BD usa la collation `C`, así que `/api/alimentos/` ordena "Ñame" o
  "Ácido…" después de la "Z". Se puede aplicar `Collate('nombre', 'es-x-icu')` como en pacientes,
  pero cambia el orden que ve el frontend: decidir antes.
- ~~**Búsqueda sin tildes en pacientes**~~ → resuelto en `feature/busqueda-sin-tildes`.
- **IMC en menores de 18 años:** se devuelve el valor, pero su interpretación requiere percentiles o
  puntaje Z de la OMS según edad y sexo.
- **Consentimiento de menores (TI, RC):** lo otorga el representante legal. Falta un campo
  "otorgado por" si se requiere como evidencia.
- **Revocación formal del consentimiento:** hoy se desactiva al paciente. Si hace falta un proceso
  formal (fecha de revocación, supresión de datos), diseñarlo aparte.
- `alimentos_guardados` (0 filas) y su registro `alimentos.0001` en `django_migrations` son restos de
  un modelo `AlimentoGuardado` que ya no existe en el código. Decidir si se eliminan.
- `django_content_type` conserva la fila `auth.user` y sus permisos, que ya no se usan. Son inofensivos.
  Se pueden limpiar con `python manage.py remove_stale_contenttypes` (borra filas: requiere confirmación).

---

## [Sin publicar] — 2026-12-03

Corrección de los errores lógicos detectados en el análisis del backend.
Rama: `claude/funny-keller-amvr3e` · PR: [#2](https://github.com/guz2001/nutricion_backend/pull/2)

### ⚠️ Cambios incompatibles: qué hacer al actualizar

| Quién | Qué cambia | Qué hacer |
|---|---|---|
| **Frontend** | `?poblacion=niños` y `?poblacion=adultos` ahora incluyen los alimentos `niños_y_adultos` | Nada, salvo que el frontend ya los estuviera sumando aparte: en ese caso saldrían duplicados |
| **Frontend** | `?poblacion=niños_y_adultos` devuelve niños + adultos + niños_y_adultos | Revisar que sea lo esperado. Se ajusta en `POBLACIONES_EQUIVALENTES` |
| **Frontend** | Un valor de `poblacion` inválido devuelve `400` con `{"poblacion": [...]}` | Manejar el `400` en vez de esperar un `500` |
| **Frontend** | `?search=` ya no existe (antes se ignoraba en silencio) | Usar `?q=` |
| **Frontend** | Los listados vienen ordenados por `nombre` | Quitar ordenamientos manuales si los había |
| **Frontend / clientes** | `POST`, `PUT`, `PATCH` y `DELETE` responden `403` (anónimo) o `405` (autenticado) | La API es de solo lectura. Los datos se editan en la BD |
| **Despliegue** | `config.settings.production` exige las variables `ALLOWED_HOSTS` y `CORS_ALLOWED_ORIGINS` | Definirlas en el `.env` o en el servicio. Si faltan, Django no arranca |
| **Despliegue** | Producción redirige HTTP → HTTPS y marca las cookies como `Secure` | El proxy debe enviar `X-Forwarded-Proto`. Sin HTTPS, poner `SECURE_SSL_REDIRECT=False` |
| **Despliegue** | `wsgi.py` / `asgi.py` cargan `config.settings.production` por defecto | Nada. Para otro entorno, definir `DJANGO_SETTINGS_MODULE` |
| **Desarrolladores** | Se requiere **Python ≥ 3.12** | Recrear el venv: `python3.12 -m venv venv && pip install -r requirements.txt` |

---

### Corregido

#### Seguridad e integridad de datos
- **API de catálogo abierta a escritura anónima** (#1, #10, #11).
  `apps/alimentos/views.py`: `ModelViewSet` → `ReadOnlyModelViewSet`.
  `config/settings/base.py`: `DEFAULT_PERMISSION_CLASSES = IsAuthenticatedOrReadOnly`
  como defensa en profundidad para endpoints futuros.
  *Antes:* un `PATCH` anónimo cambiaba las kcal y un `DELETE` borraba alimentos.
  *Ahora:* `403` / `405`.

#### Lógica de negocio
- **Filtro de población por igualdad exacta** (#2, #6).
  `apps/alimentos/filters.py`: nueva tabla `POBLACIONES_EQUIVALENTES`, compartida por
  `AlimentoFilter` y `GrupoAlimentoFilter`.

  | `?poblacion=` | Antes | Ahora |
  |---|---|---|
  | `niños` | solo `niños` | `niños`, `niños_y_adultos` |
  | `adultos` | solo `adultos` | `adultos`, `niños_y_adultos` |
  | `niños_y_adultos` | solo `niños_y_adultos` | `niños`, `adultos`, `niños_y_adultos` |
  | `menores_de_dos_anios` | exacto | exacto (sin cambio) |

- **Valor de población inválido → 500** (#5). `poblacion` pasó de `get_queryset()` a un
  `ChoiceFilter` validado contra `Alimento.POBLACION_CHOICES`. Ahora responde `400`.
- **Filtros aplicados al detalle** (#12). Nuevo `FiltrarSoloEnListadoMixin` en `views.py`.
  `/api/alimentos/5/?poblacion=niños` ya no da `404`.
- **`?q=` con solo espacios devolvía lista vacía** (#16). Se aplica `strip()` y una cadena
  vacía equivale a "sin búsqueda".

#### Paginación y orden
- **Paginación sobre consultas sin `ORDER BY`** (#7). `Meta.ordering = ['nombre', 'id']`
  en `GrupoAlimento` y `Alimento` (`models.py`). Desaparece `UnorderedObjectListWarning`.
- **Empates en la búsqueda** (#17). `order_by('-parecido', 'nombre', 'id')`.

#### Configuración y despliegue
- **`wsgi.py` / `asgi.py` cargaban un módulo de settings vacío** (#4). Apuntan a
  `config.settings.production`.
- **Producción insegura** (#9). `config/settings/production.py`:
  - `ALLOWED_HOSTS` y `CORS_ALLOWED_ORIGINS` se leen del entorno (antes eran `['*']` y no había CORS).
  - `SECURE_PROXY_SSL_HEADER`, `SECURE_SSL_REDIRECT` (configurable), `SESSION_COOKIE_SECURE`,
    `CSRF_COOKIE_SECURE`.
  - `SECURE_HSTS_SECONDS` es configurable y vale `0` por defecto, porque HSTS no se puede deshacer
    desde el servidor.
- **`STATIC_ROOT`** definido en `base.py` (`staticfiles/`, ignorado en `.gitignore`).

#### Instalación
- **`requirements.txt` no instalable** (#3). Antes era un `pip freeze` del sistema operativo:
  134 paquetes, rutas `file:///builddir/...` y faltaban dependencias. Ahora tiene las 6 directas:
  `Django`, `djangorestframework`, `django-filter`, `django-cors-headers`, `python-decouple`,
  `psycopg2-binary`.
- **`.env.example` vacío** (#15). Ahora documenta todas las variables.
- **README pedía Python 3.9** (#8), incompatible con Django 6.0. Corregido a ≥ 3.12.

### Añadido
- `config/test_runner.py`: runner que crea en la BD de pruebas las tablas de los modelos
  `managed=False` y la extensión `pg_trgm`. Se activa con `TEST_RUNNER` en `base.py` (#21).
- `apps/alimentos/tests.py`: 17 tests de regresión (solo lectura, población, grupos,
  orden, detalle y búsqueda). Con el código anterior fallan 13.
- `select_related('grupo')` en `AlimentoViewSet`: evita una consulta extra por alimento al
  serializar el grupo anidado.
- Constante `UMBRAL_SIMILITUD = 0.1` en `filters.py` (antes era un número fijo en la vista).
- `docs/ANALISIS_ERRORES_LOGICOS.md` y este `CHANGELOG.md`.

### Eliminado
- `rest_framework.filters.SearchFilter` de los filtros globales: estaba activo sin
  `search_fields` y no hacía nada (#13).
- Bloque de código comentado en `views.py`, que consultaba un campo inexistente y tenía una rama inalcanzable,
  el `.distinct()` innecesario y el import `Q` sin uso (#20).
- Dependencias ajenas al proyecto en `requirements.txt` (Flask, mitmproxy, dnf, selinux, etc.),
  además de `djangorestframework_simplejwt` y `PyJWT`, que no se usan.

### Sin cambios (documentado)
- **Decimales como texto** (#18). `COERCE_DECIMAL_TO_STRING` sigue en `True` para no romper
  el frontend. El README explica que hay que convertir con `Number(...)` antes de sumar.
- **Unicidad con `NULL`** (#19). Requiere cambiar el esquema de la BD (los modelos son
  `managed=False`). El README propone `UNIQUE NULLS NOT DISTINCT`.
- **`DEBUG`** (#14). Sigue fijado por módulo de settings. El README aclara que no se lee del `.env`.

---

### Archivos modificados

| Archivo | Cambio |
|---|---|
| `apps/alimentos/views.py` | ViewSets de solo lectura, mixin de filtros, `select_related` |
| `apps/alimentos/filters.py` | `POBLACIONES_EQUIVALENTES`, filtros `poblacion` y `q`, `GrupoAlimentoFilter` |
| `apps/alimentos/models.py` | `Meta.ordering`, comentarios corregidos |
| `apps/alimentos/tests.py` | 17 tests de regresión |
| `config/settings/base.py` | Permisos DRF, sin `SearchFilter`, `STATIC_ROOT`, `TEST_RUNNER` |
| `config/settings/production.py` | Hosts/CORS desde el entorno, ajustes HTTPS |
| `config/test_runner.py` | **Nuevo**: crea tablas no gestionadas y `pg_trgm` en la BD de test |
| `config/wsgi.py`, `config/asgi.py` | `config.settings.production` |
| `requirements.txt` | Solo dependencias del proyecto |
| `.env.example` | Variables documentadas |
| `.gitignore` | `staticfiles/` |
| `README.md` | Requisitos, endpoints, regla de población, tests, producción |

### Cómo verificar
```bash
pip install -r requirements.txt          # en un venv limpio con Python >= 3.12
python manage.py test apps.alimentos     # 17 tests, requiere PostgreSQL
DJANGO_SETTINGS_MODULE=config.settings.production python manage.py check --deploy
# Solo debe avisar security.W004 (HSTS en 0, intencional)
```
