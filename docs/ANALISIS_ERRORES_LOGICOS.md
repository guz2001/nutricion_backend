# Análisis de errores lógicos — NutriConsulta Backend

> Fecha del análisis: 2026-12-03 · Rama analizada: `main` (commit `f704eb5`)
> Alcance: `config/`, `apps/alimentos/`, `requirements.txt`, `.env.example`, `README.md`.

## Cómo se verificó

Cada hallazgo marcado como **✅ Reproducido** se ejecutó contra un PostgreSQL 16 local
con Django 6.0.6 + DRF 3.17.1, usando un esquema reconstruido a partir de los modelos
(`managed=False`): tabla `grupos_alimentos`, tabla `alimentos` con `poblacion` como
`ENUM` real, `creado_en DEFAULT now()`, FK `grupo_id NOT NULL` y extensión `pg_trgm`.

Datos de prueba usados:

| id | nombre            | grupo     | poblacion              |
|----|-------------------|-----------|------------------------|
| 1  | Leche entera      | Lácteos   | `niños_y_adultos`      |
| 2  | Leche de fórmula  | Lácteos   | `menores_de_dos_anios` |
| 3  | Plátano           | Frutas    | `niños`                |
| 4  | Manzana           | Frutas    | `niños_y_adultos`      |
| 5  | Arroz             | Cereales  | `adultos`              |

> ⚠️ El esquema real de `nutricion_db` no está en el repositorio. Si difiere (p. ej.
> `poblacion` no es ENUM o `creado_en` no tiene `DEFAULT`), algún síntoma puede cambiar,
> pero el error lógico de fondo se mantiene.

---

## Resumen por severidad

| #  | Severidad   | Hallazgo                                                                 | Archivo                                    | Estado          |
|----|-------------|--------------------------------------------------------------------------|--------------------------------------------|-----------------|
| 1  | 🔴 Crítica  | API de solo lectura expuesta como CRUD anónimo (PATCH/DELETE sin auth)    | `apps/alimentos/views.py`                  | ✅ Reproducido  |
| 2  | 🔴 Crítica  | Filtro `poblacion` excluye `niños_y_adultos` (contradice la regla de negocio) | `apps/alimentos/views.py:48-53`            | ✅ Reproducido  |
| 3  | 🔴 Crítica  | `requirements.txt` no instala y le faltan dependencias del proyecto      | `requirements.txt`                         | ✅ Reproducido  |
| 4  | 🔴 Crítica  | `wsgi.py` / `asgi.py` apuntan a un módulo de settings vacío              | `config/wsgi.py:14`, `config/asgi.py:14`   | ✅ Reproducido  |
| 5  | 🟠 Alta     | `?poblacion=<valor inválido>` provoca error 500                          | `apps/alimentos/views.py:52-53`            | ✅ Reproducido  |
| 6  | 🟠 Alta     | Mismo error de población en `/api/grupos/`                               | `apps/alimentos/views.py:12-21`            | ✅ Reproducido  |
| 7  | 🟠 Alta     | Paginación sobre queryset sin orden → páginas inconsistentes             | `apps/alimentos/views.py:49,63`            | ✅ Reproducido  |
| 8  | 🟠 Alta     | Python 3.9 (README) es incompatible con Django 6.0.6                     | `README.md:9,21`                           | Estático        |
| 9  | 🟠 Alta     | Producción: `ALLOWED_HOSTS=['*']`, sin CORS ni hardening                 | `config/settings/production.py`            | ✅ `check --deploy` |
| 10 | 🟡 Media    | Escrituras rotas: POST siempre falla (400/500)                           | `serializers.py`, `models.py:63`           | ✅ Reproducido  |
| 11 | 🟡 Media    | DELETE de un grupo con alimentos → 500 (`DO_NOTHING`)                    | `apps/alimentos/models.py:30`              | ✅ Reproducido  |
| 12 | 🟡 Media    | Filtros de listado aplicados también al detalle → 404 inesperado         | `apps/alimentos/views.py:48-63`            | ✅ Reproducido  |
| 13 | 🟡 Media    | `SearchFilter` activo pero sin `search_fields` (`?search=` se ignora)     | `config/settings/base.py:94`               | ✅ Reproducido  |
| 14 | 🟡 Media    | `DEBUG` documentado como variable de entorno pero está fijado en código  | `README.md:47`, `settings/*.py`            | Estático        |
| 15 | 🟡 Media    | `.env.example` vacío                                                     | `.env.example`                             | Estático        |
| 16 | 🟢 Baja     | `q` con solo espacios devuelve lista vacía                              | `apps/alimentos/views.py:51-57`            | ✅ Reproducido  |
| 17 | 🟢 Baja     | Orden de búsqueda no determinista ante empates de similitud             | `apps/alimentos/views.py:60`               | Estático        |
| 18 | 🟢 Baja     | Valores nutricionales serializados como *string*                         | `config/settings/base.py:98`               | ✅ Reproducido  |
| 19 | 🟢 Baja     | `unique_together` con columnas `NULL` no garantiza unicidad              | `apps/alimentos/models.py:69`              | Estático        |
| 20 | 🟢 Baja     | `.distinct()` innecesario y código muerto con lógica errónea             | `apps/alimentos/views.py:33-46,53`         | Estático        |
| 21 | 🟢 Baja     | Sin tests (y los modelos no gestionados no crean tablas en la BD de test) | `apps/alimentos/tests.py`                  | Estático        |

---

## 🔴 Críticos

### 1. API de catálogo expuesta como CRUD anónimo

**Dónde:** `views.py:8` y `views.py:23` usan `viewsets.ModelViewSet`; `settings/base.py` no
define `DEFAULT_PERMISSION_CLASSES`, así que DRF aplica `AllowAny`.

**Error lógico:** el README documenta solo endpoints `GET` y los modelos son `managed=False`
(la BD es la fuente de verdad), pero el router publica `POST`, `PUT`, `PATCH` y `DELETE`
para cualquier visitante sin autenticación.

**Evidencia:**

```text
PATCH  /api/alimentos/5/  {"kcal": "9999"}   → 200  (kcal del Arroz pasó a 9999.000)
DELETE /api/alimentos/4/                     → 204  (Manzana borrada de la BD)
```

**Impacto:** cualquiera puede alterar o borrar la tabla de intercambios nutricionales que
consume el frontend. En un dominio de salud, un valor alterado es un riesgo real para el usuario final.

**Corrección sugerida:**

```python
class GrupoAlimentoViewSet(viewsets.ReadOnlyModelViewSet): ...
class AlimentoViewSet(viewsets.ReadOnlyModelViewSet): ...
```

y, como defensa en profundidad, en `REST_FRAMEWORK`:

```python
'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticatedOrReadOnly'],
```

---

### 2. El filtro `poblacion` no incluye los alimentos `niños_y_adultos`

**Dónde:** `views.py:52-53`

```python
if poblacion:
    queryset = queryset.filter(poblacion=poblacion).distinct()
```

**Error lógico:** la regla de negocio (commit `ff362f7`: *"niños y adultos aparezca todo,
niños aparezca todos los datos, adultos todos los datos"*, y el bloque comentado en
`views.py:33-46`) indica que un alimento marcado `niños_y_adultos` es válido **tanto para
niños como para adultos**. El código hace una igualdad exacta, así que esos alimentos
desaparecen al filtrar por `niños` o `adultos`.

**Evidencia:**

```text
GET /api/alimentos/?poblacion=niños    → ['Plátano']   (faltan Leche entera y Manzana)
GET /api/alimentos/?poblacion=adultos  → ['Arroz']     (faltan Leche entera y Manzana)
```

**Corrección sugerida** (centralizar la regla en un solo lugar):

```python
POBLACIONES_EQUIVALENTES = {
    'niños':   ['niños', 'niños_y_adultos'],
    'adultos': ['adultos', 'niños_y_adultos'],
    'niños_y_adultos': ['niños', 'adultos', 'niños_y_adultos'],  # o solo la exacta: decisión de negocio
    'menores_de_dos_anios': ['menores_de_dos_anios'],
}
queryset = queryset.filter(poblacion__in=POBLACIONES_EQUIVALENTES[poblacion])
```

> ❓ Decisión pendiente de negocio: ¿`?poblacion=niños_y_adultos` debe devolver *todo* o
> solo los registros marcados exactamente así? El mensaje del commit sugiere "todo".

---

### 3. `requirements.txt` no es instalable y le faltan dependencias reales

**Error lógico:** el archivo es un `pip freeze` del Python del sistema operativo (Fedora),
no del entorno virtual del proyecto.

- Incluye rutas locales inexistentes: `cockpit @ file:///builddir/...`, `pykickstart`,
  `selinux`, `sepolicy`.
- Incluye paquetes del SO o ajenos: `dnf`, `rpm`, `libvirt-python`, `PyAudio`, `Flask`,
  `mitmproxy`, `pyinstaller`, etc.
- **Faltan** paquetes que el código sí importa: `python-decouple` (`base.py:7`),
  `django-cors-headers` y `django-filter` (`INSTALLED_APPS`).

**Evidencia:**

```text
$ pip install -r requirements.txt
ERROR: Could not install packages due to an OSError: [Errno 2] No such file or directory:
'/builddir/build/BUILD/cockpit-365-build/cockpit-365/tmp/wheel/cockpit-365-py3-none-any.whl'
```

**Corrección sugerida:** regenerarlo desde un venv limpio con solo lo necesario:

```text
Django==6.0.6
djangorestframework==3.17.1
django-filter
django-cors-headers
python-decouple
psycopg2-binary==2.9.12
```

(`djangorestframework_simplejwt` y `PyJWT` están en el archivo pero no se usan en el código.)

---

### 4. `wsgi.py` / `asgi.py` cargan un módulo de settings vacío

**Dónde:** `config/wsgi.py:14` y `config/asgi.py:14`

```python
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
```

`config/settings/__init__.py` está vacío; la configuración vive en
`config.settings.development` / `config.settings.production`. `manage.py` sí apunta al módulo
correcto, por eso `runserver` funciona y el error queda oculto hasta el despliegue
(gunicorn/uvicorn usan `wsgi.py`/`asgi.py`).

**Evidencia:**

```text
$ python -c "from config.wsgi import application; ..."  (sin DJANGO_SETTINGS_MODULE)
AttributeError: 'Settings' object has no attribute 'ROOT_URLCONF'
```

**Corrección sugerida:** `os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.production')`
en ambos archivos, y definir la variable explícitamente en el servicio (systemd/Docker).

---

## 🟠 Altos

### 5. `?poblacion=<valor inválido>` → error 500

El valor del query param llega sin validar a un `WHERE poblacion = 'xyz'` sobre una
columna `ENUM` de PostgreSQL, que lanza `DataError`.

```text
GET /api/alimentos/?poblacion=xyz  → 500  DataError: invalid input value for enum poblacion_enum: "xyz"
```

Además, como el filtro vive en `get_queryset()` y no en `AlimentoFilter`, no aparece en el
formulario de filtros del Browsable API ni en un posible esquema OpenAPI.

**Corrección sugerida:** mover `poblacion` a `AlimentoFilter` como `ChoiceFilter`
(`choices=Alimento.POBLACION_CHOICES`) con un `method=` que aplique la regla del hallazgo #2.
Un valor fuera de las opciones devuelve `400` en lugar de `500`.

### 6. `/api/grupos/?poblacion=` hereda el mismo error de población

`views.py:17-18` filtra con `alimento__poblacion=poblacion` (igualdad exacta).

```text
GET /api/grupos/?poblacion=adultos → ['Cereales']   (faltan Lácteos y Frutas, que tienen alimentos niños_y_adultos)
```

El frontend ocultaría grupos enteros que sí tienen alimentos aptos para adultos. La misma
tabla de equivalencias del hallazgo #2 debe aplicarse aquí (`alimento__poblacion__in=...`).
El input inválido también produce 500 aquí.

### 7. Paginación sobre un queryset sin orden

Ni los modelos (`Meta.ordering`) ni los `get_queryset()` sin `q` definen un orden, pero
`PageNumberPagination` está activo (`PAGE_SIZE=20`). PostgreSQL no garantiza el orden de un
`SELECT` sin `ORDER BY`: entre la página 1 y la 2 un alimento puede repetirse o no aparecer nunca.

```text
UnorderedObjectListWarning: Pagination may yield inconsistent results with an unordered
object_list: <class 'apps.alimentos.models.Alimento'> QuerySet.   (también GrupoAlimento)
```

**Corrección sugerida:** `ordering = ['nombre', 'id']` en `Meta` de ambos modelos, o un
`order_by` explícito en `get_queryset()`.

### 8. README pide Python 3.9, pero Django 6.0.6 requiere Python ≥ 3.12

`README.md:9,21` justifica Python 3.9 como versión estable, pero `requirements.txt` fija
`Django==6.0.6`, que no se instala en 3.9. Quien siga el README al pie de la letra no puede
montar el proyecto. Actualizar el README a Python 3.12+.

### 9. Configuración de producción insegura e incompleta

`config/settings/production.py`:

- `ALLOWED_HOSTS = ['*']` anula la protección contra *Host header injection* (el comentario
  dice lo contrario: "solo el dominio real del servidor").
- `CORS_ALLOWED_ORIGINS` está comentado → en producción **ningún** frontend de otro origen
  puede consumir la API (el navegador bloqueará las respuestas).
- `python manage.py check --deploy` reporta: `security.W004` (HSTS), `W008` (SSL redirect),
  `W009` (SECRET_KEY débil en la prueba), `W012` (cookie de sesión sin `Secure`), `W016`
  (CSRF cookie sin `Secure`).
- Falta `STATIC_ROOT`, necesario para `collectstatic` (admin y Browsable API).

---

## 🟡 Medios

### 10. Las escrituras están rotas por diseño (POST siempre falla)

Aunque el hallazgo #1 recomienda eliminar las escrituras, hoy su comportamiento es incoherente:

- `creado_en = models.DateTimeField()` es obligatorio en el serializer, aunque lo natural es
  que lo asigne la BD (`DEFAULT now()`) o `auto_now_add=True`.
  → `POST {"nombre":"X","poblacion":"adultos"}` → `400 {"creado_en": ["Este campo es requerido."]}`
- `grupo` es `read_only=True` en `AlimentoAllSerializer`, así que el cliente no puede
  asignarlo; Django inserta `grupo_id = NULL` y la BD lo rechaza.
  → `POST {..., "creado_en": "...", "grupo": 1}` → `500 IntegrityError`

### 11. Borrar un grupo con alimentos → error 500

`grupo = models.ForeignKey(GrupoAlimento, on_delete=models.DO_NOTHING)` delega la integridad
a la BD; al borrar un grupo referenciado, PostgreSQL lanza `IntegrityError` y DRF responde 500.

```text
DELETE /api/grupos/1/  → 500
```

Si el esquema real tuviera `ON DELETE CASCADE`, el efecto sería peor: borraría en silencio
todos los alimentos del grupo. Se resuelve con el hallazgo #1 (solo lectura).

### 12. Los filtros de listado también se aplican al detalle

`get_queryset()` se usa tanto en `list` como en `retrieve`, así que los query params alteran
el detalle:

```text
GET /api/alimentos/5/?poblacion=niños  → 404 "No Alimento matches the given query."
```

Si el frontend reutiliza la querystring del listado al abrir un detalle, verá "no
encontrado" para alimentos que existen. Aplicar `poblacion` y `q` solo cuando
`self.action == 'list'` (o moverlos al `FilterSet`, que solo actúa en `list`).

### 13. `SearchFilter` registrado sin `search_fields`

`base.py:94` activa `rest_framework.filters.SearchFilter` globalmente, pero ningún ViewSet
define `search_fields`, por lo que `?search=` se ignora sin aviso:

```text
GET /api/alimentos/?search=arroz → devuelve los 5 alimentos
```

Hay dos mecanismos de búsqueda (`q` con trigramas y `search` inerte). Elegir uno: quitar
`SearchFilter` o definir `search_fields`.

### 14. `DEBUG` se documenta como variable de entorno, pero está fijado en código

`README.md:47` lista `DEBUG` entre las variables del `.env`, pero `development.py` y
`production.py` lo asignan literalmente (`True` / `False`). Cambiar `DEBUG` en el `.env` no
tiene efecto, lo que puede llevar a creer que producción tiene `DEBUG` desactivado (o activado)
cuando no es así. Documentar que se controla con `DJANGO_SETTINGS_MODULE`, o leerlo con
`config('DEBUG', cast=bool)`.

### 15. `.env.example` está vacío

El README (`Configuración`, paso 1) indica copiarlo a `.env`, pero no contiene nada. Debería
listar las claves sin valores reales:

```dotenv
SECRET_KEY=
DB_NAME=nutricion_db
DB_USER=
DB_PASSWORD=
DB_HOST=localhost
DB_PORT=5432
```

---

## 🟢 Bajos

### 16. `q` compuesto solo de espacios devuelve lista vacía

`if q:` considera verdadero `" "`; la similitud con un espacio es 0 y el filtro
`parecido__gt=0.1` descarta todo. `GET /api/alimentos/?q=%20` → `[]` en lugar del listado
completo. Usar `q = (... or '').strip()`.

### 17. Orden de búsqueda no determinista ante empates

`order_by('-parecido')` sin criterio secundario: alimentos con igual similitud pueden cambiar
de posición entre páginas. Usar `order_by('-parecido', 'nombre', 'id')`.

Nota relacionada: el umbral `0.1` está fijo en código y es bastante permisivo (el valor por
defecto de `pg_trgm` es `0.3`). Conviene que sea una constante/configuración. La búsqueda
depende de que la extensión `pg_trgm` exista en la BD; si falta, `?q=` devuelve 500. El README
no lo menciona como requisito.

### 18. Valores nutricionales serializados como *string*

`COERCE_DECIMAL_TO_STRING: True` hace que `kcal`, `porcion_g`, etc. lleguen como `"120.000"`.
Si el frontend suma intercambios (`a.kcal + b.kcal`) sin `parseFloat`, **concatena**
(`"120.000" + "90.000"` → `"120.00090.000"`). No es un bug del backend por sí mismo, pero es
un contrato que debe documentarse o cambiarse a `False` si el frontend hace cálculos.

### 19. `unique_together` no garantiza unicidad con columnas `NULL`

`('grupo', 'subgrupo', 'nombre', 'poblacion', 'porcion_g', 'unidad_medida')` incluye tres
columnas anulables. En PostgreSQL `NULL <> NULL`, así que dos filas idénticas con
`subgrupo = NULL` no violan la restricción → posibles duplicados en el catálogo. En
PostgreSQL 15+ se puede usar `UNIQUE NULLS NOT DISTINCT` en la BD.

### 20. `.distinct()` innecesario y código muerto con lógica errónea

- `views.py:53`: `.distinct()` sobre un filtro sin JOIN no cambia el resultado y añade
  `SELECT DISTINCT` (coste extra). En `GrupoAlimentoViewSet` sí es necesario.
- `views.py:33-46`: el docstring con la lógica antigua consulta `GrupoAlimento.poblacion`
  (campo inexistente) y la condición `elif ... poblacion == 'niños_y_adultos'` es
  inalcanzable porque el primer `if` ya la captura. Conviene eliminarlo para que no se
  reutilice por error.
- `views.py:6`: `from django.db.models import Q` no se usa.

### 21. Sin tests

`apps/alimentos/tests.py` está vacío. Además, al ser modelos `managed=False`, la BD de
pruebas de Django **no** crea sus tablas: cualquier test futuro fallará con
`relation "alimentos" does not exist` salvo que se configure un test runner que active
`managed=True` durante los tests o se cree el esquema en un fixture. Los hallazgos #2, #5,
#6, #7 y #12 son candidatos directos a tests de regresión.

---

## Orden de corrección recomendado

1. **#1** → `ReadOnlyModelViewSet` (cierra también #10 y #11).
2. **#3, #4, #8, #15** → que el proyecto se pueda instalar y desplegar.
3. **#2, #5, #6, #12** → mover `poblacion` a `AlimentoFilter` con la tabla de equivalencias.
4. **#7, #17** → orden determinista.
5. **#9, #14** → hardening de producción.
6. Resto (#13, #16, #18–#21) + tests de regresión.

---

## Estado de corrección

Corregido en la rama `claude/funny-keller-amvr3e`. Los tests de regresión están en
`apps/alimentos/tests.py`: 17 tests que pasan con el código nuevo. Con el código anterior
fallan 13 de ellos.

| #  | Estado | Cómo |
|----|--------|------|
| 1  | ✅ Corregido | `ReadOnlyModelViewSet` + `IsAuthenticatedOrReadOnly` global |
| 2  | ✅ Corregido | `POBLACIONES_EQUIVALENTES` en `filters.py`. `niños_y_adultos` → niños + adultos + niños_y_adultos (sin menores de 2 años) |
| 3  | ✅ Corregido | `requirements.txt` con solo las 6 dependencias directas |
| 4  | ✅ Corregido | `wsgi.py`/`asgi.py` → `config.settings.production` |
| 5  | ✅ Corregido | `ChoiceFilter` en `AlimentoFilter` → `400` |
| 6  | ✅ Corregido | `GrupoAlimentoFilter` con la misma regla |
| 7  | ✅ Corregido | `Meta.ordering = ['nombre', 'id']` en ambos modelos |
| 8  | ✅ Corregido | README: Python ≥ 3.12 |
| 9  | ✅ Corregido | `ALLOWED_HOSTS`/`CORS_ALLOWED_ORIGINS` desde el entorno, cookies `Secure`, SSL redirect, `STATIC_ROOT`. HSTS es configurable y por defecto vale `0` (`security.W004` sigue avisando a propósito) |
| 10 | ✅ Resuelto por #1 | Ya no hay escrituras |
| 11 | ✅ Resuelto por #1 | Ya no hay DELETE |
| 12 | ✅ Corregido | `FiltrarSoloEnListadoMixin` |
| 13 | ✅ Corregido | `SearchFilter` eliminado. La búsqueda es `?q=` |
| 14 | ✅ Documentado | README explica que `DEBUG` depende del módulo de settings |
| 15 | ✅ Corregido | `.env.example` completo |
| 16 | ✅ Corregido | `q.strip()` |
| 17 | ✅ Corregido | `order_by('-parecido', 'nombre', 'id')`. El umbral queda en la constante `UMBRAL_SIMILITUD` |
| 18 | 📄 Documentado | Se mantiene como texto para no romper el frontend. El contrato está en el README |
| 19 | 📄 Documentado | Es un cambio de esquema en la BD (`managed=False`). Solución propuesta en el README |
| 20 | ✅ Corregido | Código muerto, `distinct()` e import sin uso eliminados |
| 21 | ✅ Corregido | `config/test_runner.py` crea las tablas no gestionadas y `pg_trgm` en la BD de test |
