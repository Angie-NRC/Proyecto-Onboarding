# Generador de Cursos Asistido por IA Local: Especificación Técnica y Arquitectura

---

## 1. Visión General del Sistema

Esta funcionalidad permite que un administrador de la plataforma cargue cualquier documento corporativo en formato PDF (manuales de inducción, normativas internas, políticas de seguridad, manuales de puesto) y un motor de **IA Local auto-hospedado (Ollama con Llama 3 / Mistral)** analice el contenido y genere automáticamente una propuesta completa de curso en estado **Borrador**, incluyendo:

* Título didáctico y descripción del curso.
* Estructura modular y temario ordenado.
* Lecciones en texto didáctico con puntos clave y resúmenes estructurados.
* Exámenes por módulo o curso con preguntas de opción múltiple / verdadero y falso, opciones de respuesta y justificación de la respuesta correcta.
* Un **Editor Visual Interactivo (Course Builder)** que permite al administrador revisar, reordenar, agregar, modificar o descartar cualquier elemento antes de publicarlo formalmente a los empleados.

> [!IMPORTANT]
> **Privacidad Empresarial Garantizada**: Al ejecutarse sobre una instancia de **Ollama en el servidor local**, ningún fragmento del documento ni información confidencial sale de la red de la empresa.

---

## 2. Arquitectura de Componentes

```mermaid
flowchart TD
    subgraph Frontend["Panel de Administración"]
        A["Subida de PDF + Parámetros"] --> B["Monitor de Progreso en Vivo (Polling)"]
        B --> C["Course Builder (Editor en Borrador)"]
        C --> D["Publicación del Curso"]
    end

    subgraph Backend["Django Server"]
        E["Vista de Carga (admin_ia_views.py)"]
        F["Worker Asíncrono (TareaGeneracionIA)"]
        G["Extractor de Texto (PyMuPDF / pdfplumber)"]
        H["Pipeline de Prompts JSON"]
    end

    subgraph AI_Engine["Motor de IA Local"]
        I["Ollama Server (http://localhost:11434)"]
        J["Modelo: Llama 3 (8B Instruct)"]
    end

    subgraph Database["Base de Datos PostgreSQL (Local / AWS RDS) + S3"]
        K[("Cursos / Módulos / Lecciones (Estado: Borrador)")]
        L[("Exámenes / Preguntas / Opciones")]
    end

    A -->|POST PDF + Config| E
    E -->|Crea Registro y Lanza Tarea| F
    F -->|1. Extrae Texto| G
    G -->|Texto Limpio| H
    H -->|2. Invocación REST /api/generate| I
    I -->|Ejecución Local| J
    J -->|Respuestas JSON Validadas| H
    H -->|3. Persistencia en Borrador| K
    H -->|4. Persistencia de Evaluaciones| L
    B <-->|Consulta Estado y % de Avance| F
    C <-->|CRUD Visual de Contenido| K
```

---

## 3. Pipeline de Generación en 2 Pasos (Macro a Micro)

Para evitar saturar la ventana de contexto del modelo local de 8B parámetros y asegurar una alta calidad pedagógica en los textos, el procesamiento se divide en dos fases consecutivas:

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Administrador
    participant Worker as Worker Asíncrono
    participant Extractor as Extractor PyMuPDF
    participant Ollama as Servidor Ollama (Local)
    participant BD as Base de Datos

    Admin->>Worker: Sube PDF y parámetros (preguntas, tono, profundidad)
    Worker->>Extractor: Parsea documento y extrae índice / resumen
    Extractor-->>Worker: Texto estructurado por páginas y títulos

    Note over Worker,Ollama: Paso 1: Estructuración Macro (Temario)
    Worker->>Ollama: Prompt Macro: Generar Título, Descripción y N Módulos
    Ollama-->>Worker: JSON con estructura de módulos y conceptos clave
    Worker->>BD: Crea Curso (Borrador) y esqueletos de Módulos
    Worker->>Admin: Actualiza progreso al 35%

    Note over Worker,Ollama: Paso 2: Generación Micro (Por cada módulo)
    loop Para cada Módulo identificado
        Worker->>Ollama: Prompt Micro: Generar lecciones detalladas y examen con N preguntas
        Ollama-->>Worker: JSON con contenido didáctico, preguntas y respuestas correctas
        Worker->>BD: Guarda Lecciones, Examen y Opciones asociadas
        Worker->>Admin: Actualiza progreso porcentual (ej. 50%, 75%, 90%)
    end

    Worker->>BD: Marca TareaGeneracionIA como 'COMPLETADA' (100%)
    Worker->>Admin: Redirige automáticamente al Course Builder
```

### 3.1 Contratos de Datos JSON del Modelo

#### Salida del Paso 1 (Macro):
```json
{
  "titulo_curso": "Inducción a Políticas de Seguridad de la Información",
  "descripcion_curso": "Curso fundamental sobre normativas de protección de datos, contraseñas y uso de activos corporativos.",
  "tiempo_estimado_minutos": 45,
  "modulos": [
    {
      "orden": 1,
      "titulo": "Fundamentos y Clasificación de la Información",
      "resumen_seccion": "Define información pública, interna, confidencial y restringida según el manual."
    },
    {
      "orden": 2,
      "titulo": "Control de Acceso y Gestión de Contraseñas",
      "resumen_seccion": "Reglas para contraseñas robustas, doble factor de autenticación y uso de VPN."
    }
  ]
}
```

#### Salida del Paso 2 (Micro - Por cada módulo):
```json
{
  "lecciones": [
    {
      "orden": 1,
      "titulo": "Niveles de Confidencialidad",
      "tipo": "LECTURA",
      "contenido_markdown": "### Niveles de Información\n\nEn nuestra organización clasificamos los datos en...\n\n* **Pública**: Accesible libremente.\n* **Confidencial**: Solo personal autorizado.\n\n> **Regla de oro**: Nunca comparta credenciales por correo electrónico.",
      "duracion_minutos": 10
    }
  ],
  "examen": {
    "titulo": "Evaluación: Fundamentos de Seguridad",
    "puntaje_minimo": 80,
    "preguntas": [
      {
        "texto": "¿Cuál es la acción correcta ante un correo sospechoso que solicita actualizar contraseñas?",
        "tipo": "OPCION_UNICA",
        "opciones": [
          {"texto": "Hacer clic en el enlace para verificar", "es_correcta": false},
          {"texto": "Reportarlo de inmediato al equipo de Seguridad/TI", "es_correcta": true},
          {"texto": "Reenviarlo a todos los compañeros", "es_correcta": false}
        ]
      }
    ]
  }
}
```

---

## 4. Modelo de Datos de Soporte en Django

Se integran los siguientes modelos en la aplicación `courses` y `quizzes`:

### 4.1 Modelo `TareaGeneracionIA`
Controla el estado del trabajo en segundo plano para que el navegador pueda consultar el avance mediante polling cada 2 segundos:

```python
class TareaGeneracionIA(models.Model):
    ESTADOS = [
        ('PENDIENTE', 'Pendiente'),
        ('EXTRAYENDO', 'Extrayendo texto del PDF'),
        ('ESTRUCTURANDO', 'Diseñando estructura de módulos'),
        ('GENERANDO_CONTENIDO', 'Redactando lecciones y preguntas'),
        ('COMPLETADO', 'Completado'),
        ('ERROR', 'Error'),
    ]

    archivo_pdf = models.FileField(upload_to='ia_uploads/%Y/%m/')
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    estado = models.CharField(max_length=30, choices=ESTADOS, default='PENDIENTE')
    progreso = models.PositiveIntegerField(default=0) # 0 a 100
    mensaje_estado = models.CharField(max_length=255, default='Iniciando...')
    
    # Parámetros elegidos por el admin
    profundidad = models.CharField(max_length=20, default='DETALLADO') # RESUMIDO / DETALLADO
    preguntas_por_modulo = models.PositiveIntegerField(default=5)
    instrucciones_adicionales = models.TextField(blank=True, null=True)

    # Resultado
    curso_generado = models.ForeignKey('Curso', on_delete=models.SET_NULL, null=True, blank=True)
    error_detalle = models.TextField(blank=True, null=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
```

### 4.2 Estados en el Modelo `Curso`
Se añade el campo de control de publicación:

```python
class Curso(models.Model):
    ESTADOS = [
        ('BORRADOR', 'Borrador'),
        ('PUBLICADO', 'Publicado'),
        ('ARCHIVADO', 'Archivado'),
    ]
    estado = models.CharField(max_length=20, choices=ESTADOS, default='BORRADOR')
    generado_por_ia = models.BooleanField(default=False)
    documento_fuente = models.FileField(upload_to='documentos_cursos/', null=True, blank=True)
```

---

## 5. Experiencia de Usuario: Editor Visual Interactivo (Course Builder)

Una vez completada la generación al 100%, la interfaz redirige a la vista **`/admin/cursos/<id>/builder/`**, diseñada como un editor en árbol tipo *Notion/LMS*:

```
+-----------------------------------------------------------------------------------------+
| [<- Volver]  Curso: Inducción a Seguridad [Borrador]           [Vista Previa] [PUBLICAR]|
+-----------------------------------------------------------------------------------------+
| [General] Título: [Inducción a Seguridad___________]  Duración: [45] min                |
| Descripción: [Curso fundamental sobre normativas de protección de datos...            ] |
+-----------------------------------------------------------------------------------------+
| MÓDULOS DEL CURSO                                                  [+ Agregar Módulo]   |
|                                                                                         |
| v MÓDULO 1: Fundamentos y Clasificación de la Información            [^ v] [x Eliminar] |
|   |-- Lección 1.1: Niveles de Confidencialidad (Lectura)             [Editar] [Eliminar]|
|   |-- Lección 1.2: Buenas prácticas de escritorio limpio (Lectura)   [Editar] [Eliminar]|
|   |-- [+ Agregar Lección] (Texto / Video / Archivo PDF)                                  |
|   |                                                                                     |
|   +-- Examen del Módulo (3 preguntas)                                [Editar Cuestionario]|
|         P1: ¿Cuál es la acción ante correo sospechoso? [Opciones: 3] [Correcta: TI]     |
|         P2: ¿Con qué frecuencia se cambian contraseñas? [Opciones: 4]                    |
|         [+ Agregar Pregunta]                                                            |
|                                                                                         |
| > MÓDULO 2: Control de Acceso y Redes VPN                           [^ v] [x Eliminar] |
+-----------------------------------------------------------------------------------------+
```

### Funcionalidades del Course Builder para el Administrador:
1. **Reordenar con facilidad**: Flechas de subir/bajar o arrastre para modificar el orden de módulos y lecciones.
2. **Edición de textos en vivo**: Modificar cualquier párrafo que la IA haya redactado para adaptarlo al vocabulario específico de la empresa.
3. **Conversión de tipos de lección**: Cambiar una lección generada como "Lectura" a "Video" pegando un enlace corporativo de YouTube/Vimeo/Loom, o adjuntar un PDF descargable.
4. **Control total de preguntas de examen**: Cambiar enunciados, agregar distractores, corregir respuestas o eliminar preguntas ambiguas.
5. **Botón de Publicación**: Al presionar `Publicar`, el curso cambia a `PUBLICADO`, activando automáticamente las reglas de asignación a los colaboradores que cumplan con los criterios de Cargo, Unidad o País.

---

## 6. Configuración e Instalación del Entorno Local

### 6.1 Dependencias de Python
En el entorno virtual de Django:
```bash
pip install pymupdf requests
```
*(PyMuPDF realiza la extracción veloz y limpia del texto de cada página del PDF; `requests` interactúa con el daemon de Ollama).*

### 6.2 Servicio de Ollama
1. Descargar e instalar Ollama en el servidor o máquina local (disponible para Windows, Linux y macOS):
   ```bash
   ollama pull llama3:8b
   ```
2. El servicio queda escuchando en `http://localhost:11434`.
3. Para forzar respuestas estrictamente en formato JSON sin texto introductorio, la llamada a la API utiliza:
   ```json
   POST http://localhost:11434/api/generate
   {
     "model": "llama3:8b",
     "prompt": "...",
     "format": "json",
     "stream": false
   }
   ```
