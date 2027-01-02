# NutriConsulta explicado con analogías

> Documento para cualquier persona, sepa o no programar. Explica qué es el proyecto,
> qué se cambió y por qué. El detalle técnico de cada cambio está en
> [`CHANGELOG.md`](../CHANGELOG.md).

---

## ¿Qué es NutriConsulta?

Imagina un **consultorio de nutrición**.

| En el consultorio… | En el proyecto… |
|---|---|
| El **archivador** donde se guardan las fichas | La **base de datos** PostgreSQL, alojada en **Neon** (un servicio en la nube) |
| La **recepcionista** que recibe pedidos y entrega fichas | El **backend**: este repositorio (Django + Django REST Framework) |
| La **sala de espera** con pantallas donde se consultan las fichas | El **frontend**: la página web hecha con Astro, desplegada en Vercel |
| El **catálogo de alimentos** pegado en la pared | Las tablas `alimentos` (553) y `grupos_alimentos` (14) |

Hoy el consultorio solo tiene el **catálogo de alimentos**. Por cada alimento informa sus
calorías, proteínas, grasas, vitaminas, la porción y para qué población es apto
(niños, adultos, menores de 2 años). Las nutricionistas lo consultan para armar planes de
intercambio.

**El objetivo de este trabajo** es que cada nutricionista pueda **entrar con su propia
cuenta** y llevar **las fichas de sus pacientes**, sin que ninguna pueda ver las de otra.

---

## Antes de empezar: preparar el edificio

| Qué se hizo | Analogía |
|---|---|
| Se clonó el repositorio desde GitHub a WSL (`~/proyectos/nutricion_backend`) | Sacar una **copia de las llaves** del consultorio para trabajar en él |
| Se creó un entorno virtual (`venv`) con las librerías exactas del proyecto | Una **caja de herramientas propia**: lo que se instale aquí no se mezcla con otros proyectos del computador |
| Se añadió `DB_SSLMODE` para conectarse a Neon con SSL | Neon solo abre el archivador a quien llega por un **túnel con candado**. Ahora el backend sabe usar ese túnel |
| El archivo `.env` guarda usuario y contraseña de la base, y **nunca** se sube a GitHub | La **combinación de la caja fuerte** se guarda en un papel en tu cajón, no se pega en la puerta |

---

## Fase 0: Diagnóstico (mirar sin tocar)

Antes de reformar algo, se **inspecciona la casa**. Solo se hicieron consultas de lectura.

Hallazgos:
- No había **ningún usuario** registrado, ni sesiones abiertas, ni historial en el panel de administración.
- Existía una tabla vieja, `alimentos_guardados`, vacía. Es como un **cajón olvidado** de una
  versión anterior del proyecto. No se tocó y quedó anotada como pendiente.

**Precaución tomada:** en Neon se creó la rama **`dev`**, una **fotocopia exacta del
archivador**. Todas las pruebas se hacen sobre la fotocopia. El archivador original
(`production`) sigue intacto. Si algo sale mal, se tira la fotocopia y se saca otra.

---

## Fase 1: Carnés propios para las nutricionistas

### El problema
Django trae un **carné genérico** de usuario (`auth_user`). Sirve, pero si más adelante quieres
añadirle datos (por ejemplo, la tarjeta profesional), cambiarlo cuando ya hay personas
registradas es como **reimprimir los carnés de todo un hospital**: lento y arriesgado.

### Lo que se hizo
| Cambio | Analogía |
|---|---|
| Nueva app `cuentas` con el modelo `Usuario` | Diseñar un **carné propio del consultorio**, con espacio libre para añadir datos en el futuro |
| `AUTH_USER_MODEL = 'cuentas.Usuario'` | Avisar a todo el edificio: "a partir de hoy, **este** es el carné oficial" |
| "Estrategia A": se borraron las 4 tablas del carné viejo (todas vacías) y se crearon las nuevas | Como **nadie tenía carné todavía**, se tiró el talonario viejo y se imprimió uno nuevo. El catálogo de alimentos no se tocó |
| Panel `/admin/` para crear usuarios | La **recepción**: solo el administrador entrega carnés. No existe la opción de "inscribirse uno mismo" |
| Alimentos y grupos visibles en el admin como **solo lectura** | El catálogo queda en una **vitrina con vidrio**: se ve todo, pero no se puede cambiar ni borrar nada, ni siquiera siendo el administrador |

> 🔑 Una nutricionista **sin permisos de staff** no puede entrar a `/admin/`. Es correcto:
> la recepción es para el administrador. Las nutricionistas entran por la "puerta de la API"
> (Fase 2).

---

## Fase 2: Pulseras de acceso (login con JWT)

### Cómo funciona
Piensa en un **parque de diversiones**:

| Pieza | Analogía | Duración |
|---|---|---|
| **Login** (`POST /api/auth/token/`) | Mostrar el carné en la taquilla | — |
| **Access token** | Una **pulsera** que se muestra en cada atracción (cada petición) | 15 minutos |
| **Refresh token** | Un **ticket** para pedir una pulsera nueva sin volver a mostrar el carné | 7 días |
| **Refresh** (`POST /api/auth/token/refresh/`) | Cambiar el ticket por **pulsera nueva + ticket nuevo**. El ticket viejo se rompe | — |
| **Logout** (`POST /api/auth/logout/`) | Romper el ticket y anotarlo en la **lista negra** de la entrada | — |
| **¿Quién soy?** (`GET /api/auth/me/`) | Mostrar la pulsera y que te digan tu nombre | — |

### ¿Por qué tan corta la pulsera y por qué se rompe el ticket?
- Si alguien **roba una pulsera**, solo le sirve unos minutos.
- Si alguien **roba un ticket** y lo usa, el dueño se dará cuenta, porque su propio ticket deja de
  funcionar. Y un ticket ya usado no sirve dos veces (*rotación + lista negra*).

### Lo que NO cambió
- El **catálogo de alimentos sigue con la puerta abierta**: se puede consultar sin login.
  Se dejó así a propósito para no romper el frontend que ya está publicado. Cerrarlo quedó como
  pendiente para cuando el frontend aprenda a usar las pulseras.

### Un detalle técnico explicado
Antes, si alguien sin carné intentaba modificar el catálogo, la respuesta era **403**
("prohibido"). Ahora es **401** ("identifícate primero"), porque la puerta ahora sabe pedir
pulsera. El resultado es el mismo: **no puede modificar nada**.

---

## Extra: el botón "guardar y enviar" (`push.sh`)

Subir cambios a GitHub requería tres comandos (`add`, `commit`, `push`). El script `push.sh`
ahora es un **botón único**: escribes una descripción de lo que hiciste y él guarda y envía todo.

```bash
./push.sh "descripción del cambio"
```

- Si no hay cambios, no hace nada.
- Si la descripción está vacía, se cancela.
- Nunca sube el `.env` (contraseñas), el `venv` ni archivos temporales de editores.

> ⚠️ Sube **todo** lo que haya cambiado. No lo uses mientras alguien está a mitad de un cambio:
> sería como **enviar una carta a medio escribir**.

---

## Las pruebas automáticas (tests)

Después de cada fase se ejecutan **40 pruebas automáticas**. Son como los **simulacros de incendio**:
comprueban, sin intervención humana, que cada puerta abre a quien debe y se cierra a quien no.
Por ejemplo:
- Que una contraseña incorrecta sea rechazada.
- Que un ticket usado no sirva dos veces.
- Que el catálogo no se pueda modificar.
- Que los filtros de alimentos sigan devolviendo lo correcto.

Las pruebas usan una **base de datos temporal** (`test_neondb`) que se crea y se destruye sola:
nunca tocan los datos reales.

---

## Fase 3: Archivadores con llave para cada nutricionista (pacientes)

### La idea
Cada nutricionista tiene **su propio archivador con llave**. Dentro hay dos tipos de documentos:

| Documento | Analogía | Qué guarda |
|---|---|---|
| **Paciente** | La **carátula de la carpeta** | Nombre, documento, fecha de nacimiento, sexo, contacto, consentimiento |
| **Valoración** | Cada **hoja de consulta** dentro de la carpeta | Fecha, peso, talla, cintura y notas. El IMC se calcula solo |

### Las reglas de seguridad
| Regla | Analogía |
|---|---|
| Cada consulta a la base se filtra por "la nutricionista que pregunta" | La llave de B **no entra** en el archivador de A |
| Un paciente ajeno responde **404 "no existe"**, no **403 "prohibido"** | Si B pregunta por una carpeta de A, la recepcionista dice "no tenemos esa carpeta", no "esa carpeta es secreta" (eso revelaría que existe) |
| El campo "nutricionista" lo pone el sistema, nunca el formulario | Nadie puede **dejar una carpeta en el archivador de otra** escribiendo otro nombre en la etiqueta |
| Una valoración no se puede cambiar de paciente | Una hoja de consulta **queda cosida** a su carpeta: no se puede pasar a la carpeta de otro |
| Sin **consentimiento** no se crea el paciente (Ley 1581 de 2012) | Sin la **firma de autorización**, la carpeta no se abre. La fecha de la firma la estampa el sistema con un **sello de fecha**, así nadie puede escribir una fecha inventada |
| La propia base de datos también exige el consentimiento | Además de la recepcionista, **el archivador tiene un candado** que rechaza carpetas sin firma, aunque alguien intente meterlas por la puerta de atrás |
| Borrar = archivar (`activo=false`) | La carpeta pasa al **archivo muerto**. Sus consultas se conservan y se puede reactivar |
| Documento único por nutricionista | No puede haber **dos carpetas con la misma cédula** en un archivador. "1.020.304" y "1020304" cuentan como la misma |

### Validaciones de sentido común
- No se aceptan fechas futuras, ni consultas anteriores al nacimiento del paciente.
- Peso entre 0,5 y 400 kg, talla entre 30 y 250 cm. Atrapa errores típicos, como escribir
  "1.70" (metros) donde se piden centímetros.
- Los pacientes se ordenan como en un **diccionario en español**: "Álvarez" va al principio y
  "Ñañez" entre la N y la O. La base de datos, por defecto, ponía todo lo que lleva tilde después de la Z.

### Las pruebas
**52 pruebas nuevas** (92 en total). 13 de ellas son de "intento de robo": la nutricionista B
intenta ver, editar, borrar o anotar en las carpetas de A, y en todos los casos el sistema le
responde "no existe".

---

## Extra: búsqueda sin tildes

Antes, si buscabas "maria", no aparecía "María". Ahora la búsqueda de pacientes es como una
**recepcionista que entiende lo que quisiste decir**: le da igual si escribes con o sin tilde, en
mayúsculas o minúsculas. Por dentro, PostgreSQL "quita las tildes" a los dos lados antes de comparar
(extensión `unaccent`).

---

## Fase 4: La mudanza a producción (Render + Neon) ✅

| Qué se hizo | Analogía |
|---|---|
| `render.yaml` describe el servicio | Los **planos del local**: Render los lee y monta el local solo |
| **gunicorn** reemplaza a `runserver` | Cambiar al **recepcionista en prácticas** por uno **de planta**, que atiende a varias personas a la vez |
| **WhiteNoise** sirve el CSS del admin | El local trae su **propia vitrina de folletos**: no hace falta contratar a otra empresa para repartirlos |
| `DATABASE_URL` en una sola línea | La **dirección completa del archivador** escrita en un sobre, en vez de en cinco papelitos |
| El **pooler** de Neon (`-pooler`) | Un **portero** que reparte los turnos de acceso al archivador. Como cambia de ventanilla en cada turno, se desactivan los "cursores del servidor" (es como no dejar una carpeta abierta en una ventanilla para seguir leyéndola en el siguiente turno) |
| La **Estrategia A** en `production` | El cambio de talonario de carnés que ya se había hecho en la fotocopia (`dev`) se repitió en el **archivador original**. Antes se comprobó que nadie tuviera carné |

### El día de la mudanza (2026-12-06)
- **API:** https://nutricion-backend-xq3n.onrender.com
- **Web:** https://nutriconsulta-zeta.vercel.app
- **Primer intento fallido:** la dirección del frontend se escribió con una **barra al final**
  (`…vercel.app/`). Es como poner en la **lista de invitados** "Juan Pérez." con un punto: el portero no
  la reconocía y no abrió el local. Se corrigió, y el backend ahora **limpia solo** esos errores de escritura.
- **Sorpresa:** el frontend todavía apuntaba a un **local antiguo** (otro servicio de Render de septiembre).
  Ahora apunta al nuevo. El viejo hay que **cerrarlo** (suspenderlo).

> 💤 En el plan gratuito, el local **cierra si nadie entra en 15 minutos**. El primer cliente que llega
> espera unos 50 segundos mientras se encienden las luces.

---

## Después de la mudanza ✅

### Límite de intentos de login
La taquilla ahora **bloquea a quien prueba contraseñas seguidas**: 10 intentos por hora para un mismo
usuario y 20 por minuto desde un mismo equipo. Después responde `429` ("espera un momento") y el
frontend muestra cuánto falta.

Había un problema: el servidor tiene **dos porteros** (dos procesos) y cada uno apuntaba los intentos en
**su propia libreta**, así que entraban casi el doble. Ahora los dos apuntan en **la misma pizarra**
(la tabla `django_cache` de la base de datos). Se comprobó en producción: del intento 11 en adelante, `429`.

### Paciente archivado y vistas previas
- Si se intenta registrar un documento que ya está en una **carpeta archivada**, el sistema dice cuál es
  y el frontend puede ofrecer **"Reactivar"**, en vez de dejar abrir una carpeta duplicada.
- Las **vistas previas** de Vercel (maquetas del local antes de abrirlo) pueden conectarse al backend si
  se configura la variable `CORS_ALLOWED_ORIGIN_REGEXES`.

### El frontend: la recepción que ve la nutricionista
Se hizo en su propio repositorio (`intercambios_nutricionales_frontend`):
- Login, páginas privadas, pacientes, valoraciones y evolución del IMC.
- Reglas de seguridad del navegador (CSP): una **lista de proveedores autorizados**; lo demás no entra.
- Una prueba de punta a punta (`npm run test:e2e`): un **cliente de ensayo** recorre el local con un
  backend simulado, sin tocar datos reales.

### El equipo de agentes
Tres ayudantes guardados en [`Claude-AGENTES`](https://github.com/guz2001/Claude-AGENTES): un
**arquitecto** que dibuja los planos, un **desarrollador** que construye y un **inspector** que busca
fallos e informa al arquitecto.

---

## Pendientes anotados

| Pendiente | Analogía |
|---|---|
| Cerrar el catálogo con login | Poner torniquete en la puerta del catálogo cuando el frontend use pulseras |
| Limitar intentos en `/admin/login/` | La puerta de la oficina todavía no tiene el bloqueo de la taquilla |
| Mensaje de login fallido en inglés | Traducir un letrero |
| Tabla `alimentos_guardados` (1 fila en producción) | Decidir qué hacer con el cajón olvidado |
| Borrar del todo el backend antiguo (hoy solo suspendido) | Desmontar el local viejo, que ya está cerrado |
| Avisos de `npm audit` en el frontend | Revisar repuestos con aviso del fabricante |

---

## Glosario rápido

| Término | Qué es |
|---|---|
| **Backend / API** | El programa que recibe pedidos del frontend y responde con datos |
| **Frontend** | La página web que ve la nutricionista |
| **Base de datos** | Donde se guardan los datos de forma permanente |
| **Neon** | Servicio que aloja la base de datos PostgreSQL en la nube |
| **Rama (Neon)** | Una copia de la base de datos para probar sin riesgo |
| **Rama (git)** | Una línea de trabajo separada del código; se fusiona con `main` cuando está lista |
| **Commit** | Una "foto" guardada del código con una descripción |
| **Migración** | Instrucciones para crear o cambiar tablas en la base de datos |
| **JWT** | El formato de las "pulseras" de acceso |
| **Endpoint** | Una "ventanilla" de la API, por ejemplo `/api/auth/me/` |
| **401 / 403 / 404** | "Identifícate" / "No tienes permiso" / "No existe" |
