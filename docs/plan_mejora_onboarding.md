# Diagnóstico Crítico y Plan Maestro de Reestructuración: Plataforma Onboarding

---

## 1. Diagnóstico Crítico del Estado Actual

Tras una inspección minuciosa de la base de código de `Proyecto-Onboarding`, se identificaron debilidades estructurales que impiden que el sistema funcione eficazmente como una plataforma corporativa de inducción:

### 1.1 Jerarquía Invertida y Monocultura de Video
* **Estructura ilógica**: En el modelo actual, `Modulo` contiene `Curso` (`moduloCurso = ForeignKey(Modulo)`), y `Curso` solo contiene `videos`. En la arquitectura estándar de e-learning corporativo, un **Curso** o **Ruta de Inducción** se divide en **Módulos**, y estos a su vez en **Lecciones/Materiales**.
* **Ausencia de Textos y Documentos**: La plataforma solo admite archivos de video (`class videos`). No existe soporte para lecturas en texto enriquecido, documentos normativos, presentaciones ni manuales en PDF.
* **Exámenes rígidamente acoplados**: `Examen` tiene una relación `OneToOneField(videos)`. Esto obliga a que solo un video pueda tener examen, impidiendo exámenes globales de fin de módulo o de fin de curso. Además, el sistema crea automáticamente exámenes vacíos cada vez que se sube un video.

### 1.2 Dualidad y Fragilidad en el Modelo de Usuarios
* **Doble modelo sin clave foránea**: Coexisten dos modelos: `django.contrib.auth.models.User` (para credenciales y sesión) y `WebDjango.models.User` (`CustomUser` para rol, cargo, país y unidad).
* **Sincronización por texto**: En `views.py` se comunican con `CustomUser.objects.get_or_create(nombreUser=request.user.username)`. Si un usuario cambia de nombre o hay discordancias, se rompe la integridad referencial y se generan perfiles zombis.

### 1.3 Bloqueo de Rendimiento en el Servidor
* **Procesamiento de video síncrono**: En `validators.py`, se utiliza `moviepy.VideoFileClip` directamente en el ciclo de la petición HTTP POST para verificar la duración del video. Subir un archivo pesado bloquea el hilo del worker de Django durante decenas de segundos, consumiendo memoria RAM masiva y provocando caídas por timeout.
* **Almacenamiento local directo**: Los archivos multimedia se sirven mediante el servidor de desarrollo de Django (`static(settings.MEDIA_URL)`), lo cual no es escalable ni seguro para producción corporativa.

### 1.4 Motor de Exámenes Limitado y Hardcodeado
* **Regla fija en código**: La nota mínima de aprobación está quemada en código: `aprobado = puntaje >= 70`. No puede ser configurada por curso o módulo.
* **Pérdida de trazabilidad**: Solo se guarda el puntaje final y si aprobó; **no se almacenan las respuestas seleccionadas** por el usuario, imposibilitando la auditoría de cumplimiento o una retroalimentación formativa detallada (saber qué preguntas falló y por qué).
* **Falta de diversidad**: Solo admite preguntas de opción única con cuatro alternativas.

### 1.5 Ausencia de Reglas de Onboarding Empresarial
* No existe concepto de **asignación obligatoria de inducciones** por Cargo, Unidad o País.
* No existen **fechas límite (deadlines)** ni estados de cumplimiento (A tiempo, Vencido, En progreso).

### 1.6 Monolito Desordenado y Archivos Residuales
* Todo el sistema está concentrado en una única aplicación `WebDjango` con un archivo `views.py` de más de 630 líneas que mezcla autenticación, estudiantes, exámenes y administración.
* Existe una carpeta residual `nueva templates/` con un proyecto completo de React/Vite/TS generado por Google AI Studio que no está integrado y genera ruido en el repositorio.
* Duplicidad de plantillas en `templates/` (`cuestionario.html` vs `cuestionario_Cursos.html`, `examen.html` vs `cuestionario.html`, etc.).

---

## 2. Decisiones de Diseño Acordadas (Sesión /grill-me)

Durante la sesión de entrevistas técnicas se consensuaron las siguientes directrices arquitectónicas:

| Área | Decisión Acordada |
| :--- | :--- |
| **Jerarquía de Contenido** | `Curso -> Módulos -> Lecciones polimórficas (Video, Lectura/Texto, Documento/PDF)`. Exámenes desacoplados a nivel de Módulo o Curso. |
| **Autenticación y Usuarios** | Unificar en un único modelo `CustomUser` heredando de `AbstractUser` de Django, incorporando `cargo`, `unidad`, `pais` y `fecha_ingreso`. |
| **Gestión Multimedia** | Enfoque Híbrido: Videos vía URL/embed (YouTube, Vimeo corporativo, Loom, Drive) o subida directa optimizada; Documentos (PDF, DOCX) con visor web nativo. Eliminación de `moviepy` síncrono. |
| **Motor de Evaluación** | Nota mínima configurable por examen, límite de intentos parametrizable, soporte para opción múltiple y V/F, registro histórico detallado de respuestas (`RespuestaUsuario`) y avance condicionado a aprobación. |
| **Lógica de Onboarding** | Asignación automática de inducciones según Cargo/Unidad/País con fecha límite y semáforo de cumplimiento, manteniendo un catálogo libre para cursos optativos. |
| **Arquitectura de Código** | Modularización en apps Django desacopladas: `users`, `courses`, `quizzes`, `dashboard`. Limpieza de templates redundantes y de la carpeta `nueva templates`. |
| **Frontend** | Django Templates SSR moderno con Tailwind CSS y JavaScript interactivo ligero (visor PDF, reproductor embebido, tabs), aprovechando el diseño actual de `templates/`. |
| **Base de Datos e Infraestructura AWS** | Migración de SQLite a **PostgreSQL** al 100% (instalación nativa en Windows para desarrollo + `docker-compose.yml` de respaldo, y **Amazon RDS for PostgreSQL** en producción). Almacenamiento de archivos físicos (PDFs, documentos, videos) en **Amazon S3** en producción (`django-storages` + `boto3`) y carpeta `media/` en entorno local. |
| **Estrategia de Datos** | Script de migración personalizado para extraer los 5 cursos, lecciones y usuarios existentes desde `db.sqlite3` e importarlos en la nueva base de datos PostgreSQL. |
| **SSO Microsoft (Entra ID / Graph)** | Flujo híbrido con detección de sesión corporativa mediante MSAL (Microsoft Authentication Library). Extracción de perfil desde `/me` de Graph API. Sincronización en cada login de cargo, unidad y país con tabla de equivalencias/alias en BD y modo simulado (mock) para desarrollo. |

---

## 3. Modelo de Datos Propuesto

```mermaid
erDiagram
    CustomUser ||--o{ AsignacionCurso : "tiene"
    CustomUser ||--o{ ProgresoLeccion : "registra"
    CustomUser ||--o{ IntentoExamen : "realiza"
    
    Pais ||--o{ CustomUser : "pertenece"
    Unidad ||--o{ CustomUser : "pertenece"

    Curso ||--o{ Modulo : "contiene"
    Curso ||--o{ AsignacionCurso : "asignado_a"
    Curso ||--o{ Examen : "puede_tener"

    Modulo ||--o{ Leccion : "contiene"
    Modulo ||--o{ Examen : "puede_tener"

    Leccion ||--o{ ProgresoLeccion : "seguimiento"
    
    Examen ||--o{ Pregunta : "contiene"
    Pregunta ||--o{ OpcionRespuesta : "tiene"
    
    IntentoExamen ||--o{ RespuestaEstudiante : "incluye"
    IntentoExamen }|--|| Examen : "evalua"
```

### 3.1 Apps y Modelos Clave

1. **`users`**:
   - `CustomUser(AbstractUser)`: `cargo`, `pais (FK)`, `unidad (FK)`, `rol (Admin, Instructor, Empleado)`, `azure_oid (ID único de Microsoft)`, `avatar`.
   - `Pais`: `nombre`, `codigo`.
   - `Unidad`: `nombre`, `descripcion`, `icono`.
   - `MapeoUnidadAzure`: `texto_azure` (ej. "ICT", "TI", "Information Technology"), `unidad (FK a Unidad)`. Permite normalizar cualquier variación de nombre proveniente de Microsoft Entra ID.
   - `MapeoPaisAzure`: `texto_azure` (ej. "CO", "Colombia", "Bogota Office"), `pais (FK a Pais)`.

2. **`courses`**:
   - `Curso`: `titulo`, `descripcion`, `portada`, `es_obligatorio`, `tiempo_estimado_minutos`.
   - `Modulo`: `curso (FK)`, `titulo`, `descripcion`, `orden`.
   - `Leccion`: `modulo (FK)`, `titulo`, `tipo (VIDEO, LECTURA, DOCUMENTO)`, `contenido_texto`, `archivo_documento`, `video_url`, `archivo_video`, `duracion_minutos`, `orden`.
   - `AsignacionCurso`: `usuario (FK)`, `curso (FK)`, `fecha_limite`, `estado (PENDIENTE, EN_PROCESO, COMPLETADO, VENCIDO)`.
   - `ProgresoLeccion`: `usuario (FK)`, `leccion (FK)`, `completado (bool)`, `fecha_completado`.

3. **`quizzes`**:
   - `Examen`: `curso (FK, opcional)`, `modulo (FK, opcional)`, `titulo`, `descripcion`, `puntaje_minimo_aprobacion` (default: 70), `max_intentos` (default: 3), `tiempo_limite_minutos`.
   - `Pregunta`: `examen (FK)`, `texto`, `tipo (OPCION_UNICA, OPCION_MULTIPLE, VERDADERO_FALSO)`, `puntos`.
   - `OpcionRespuesta`: `pregunta (FK)`, `texto`, `es_correcta`.
   - `IntentoExamen`: `usuario (FK)`, `examen (FK)`, `numero_intento`, `puntaje_obtenido`, `aprobado`, `fecha_inicio`, `fecha_finalizacion`.
   - `RespuestaEstudiante`: `intento (FK)`, `pregunta (FK)`, `opciones_seleccionadas (M2M)`.

4. **`dashboard` / `core`**:
   - Vistas del estudiante: Dashboard personal, mis inducciones pendientes, catálogo general, vista de lección polimórfica (video/texto/pdf), toma de cuestionario y resultados formativos.
   - Vistas administrativas: Asignaciones masivas, monitoreo de cumplimiento de inducciones por departamento, CRUD de cursos y preguntas.

---

## 4. Plan de Implementación por Fases

### Fase 1: Infraestructura, Base de Datos y Aplicaciones Modulares
- [ ] Respaldar la base de datos actual `db.sqlite3`.
- [ ] Instalar y configurar **PostgreSQL** en el entorno local de Windows y generar el archivo `docker-compose.yml` de respaldo.
- [ ] Configurar variables de entorno (`.env` con `python-dotenv`), adaptador `psycopg[binary]` para PostgreSQL (Local / Amazon RDS) y almacenamiento condicional en **Amazon S3** (`django-storages` + `boto3`).
- [ ] Archivar o limpiar la carpeta `nueva templates/` y templates obsoletos.
- [ ] Crear las aplicaciones modulares: `users`, `courses`, `quizzes`, `dashboard`.
- [ ] Configurar `settings.py` con `AUTH_USER_MODEL = 'users.CustomUser'`.

### Fase 2: Modelos, Migraciones en PostgreSQL y Script de Migración de Datos
- [ ] Definir los modelos en sus respectivas aplicaciones siguiendo las directrices acordadas.
- [ ] Ejecutar las migraciones iniciales sobre PostgreSQL.
- [ ] Desarrollar y ejecutar el script de extracción y carga (ETL) para transferir los 5 cursos, lecciones de video y usuarios desde el archivo `db.sqlite3` antiguo hacia PostgreSQL.

### Fase 3: Lógica de Negocio y Servicios (Back-end)
- [ ] Implementar el módulo de autenticación con **MSAL** (`users/services/microsoft_auth.py`):
  - Flujo de login con Azure Entra ID / Microsoft 365.
  - Consulta a Microsoft Graph API (`GET /v1.0/me`) para extraer nombre, email, cargo (`jobTitle`), departamento y país/oficina.
  - Sincronización automática de perfil con resolución de equivalencias (`MapeoUnidadAzure`, `MapeoPaisAzure`).
  - Modo simulado (Mock Login) configurable vía variables de entorno (`AZURE_MOCK_LOGIN=True`) para desarrollo local sin depender del registro en Azure Portal.
- [ ] Implementar el visor polimórfico de lecciones (soporte para embeds de video, lectura markdown/HTML y visor de PDFs).
- [ ] Implementar el motor de cálculo y auditoría de exámenes con notas configurables y almacenamiento de respuestas.
- [ ] Implementar la regla de asignación automática de cursos al crear o sincronizar empleados según cargo/unidad/país.

### Fase 4: Frontend y Consolidación de Interfaces
- [ ] Integrar las plantillas existentes (`dashboard.html`, `catalogo.html`, `leccion.html`, `cuestionario.html`, `reportes_admin.html`) con las nuevas apps.
- [ ] Añadir componentes interactivos para PDFs embebidos y reproductores de video.
- [ ] Mejorar la pantalla de resultados del examen para mostrar retroalimentación formativa pregunta por pregunta.

### Fase 5: Pruebas y Validación Final
- [ ] Pruebas de flujo completo: Empleado nuevo ingresa -> ve sus inducciones asignadas -> consume lección de video, lectura y PDF -> presenta examen -> aprueba y recibe estado de completado.
- [ ] Pruebas de panel administrativo: seguimiento de métricas y cumplimiento.
