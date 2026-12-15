from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Curso(models.Model):
    """Ruta de inducción o curso de capacitación."""

    class Estado(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        PUBLICADO = "PUBLICADO", "Publicado"
        ARCHIVADO = "ARCHIVADO", "Archivado"

    titulo = models.CharField(max_length=250)
    descripcion = models.TextField(blank=True, default="")
    portada = models.ImageField(
        upload_to="cursos/portadas/", max_length=500, null=True, blank=True
    )
    es_obligatorio = models.BooleanField(default=False)
    tiempo_estimado_minutos = models.PositiveIntegerField(default=0)
    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.BORRADOR
    )
    generado_por_ia = models.BooleanField(default=False)
    documento_fuente = models.FileField(
        upload_to="documentos_cursos/", max_length=500, null=True, blank=True
    )
    unidades_objetivo = models.ManyToManyField(
        "users.Unidad", blank=True, related_name="cursos_objetivo"
    )
    paises_objetivo = models.ManyToManyField(
        "users.Pais", blank=True, related_name="cursos_objetivo"
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Curso"
        verbose_name_plural = "Cursos"
        ordering = ["id"]

    def __str__(self):
        return self.titulo


class Modulo(models.Model):
    """Módulo temático ordenado perteneciente a un Curso."""

    curso = models.ForeignKey(
        Curso, on_delete=models.CASCADE, related_name="modulos"
    )
    titulo = models.CharField(max_length=255)
    descripcion = models.TextField(blank=True, default="")
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Módulo"
        verbose_name_plural = "Módulos"
        ordering = ["orden", "id"]

    def __str__(self):
        return f"{self.curso.titulo} - {self.titulo}"


class Leccion(models.Model):
    """Lección polimórfica (Video, Lectura o Documento) dentro de un Módulo."""

    class Tipo(models.TextChoices):
        VIDEO = "VIDEO", "Video"
        LECTURA = "LECTURA", "Lectura"
        DOCUMENTO = "DOCUMENTO", "Documento"

    modulo = models.ForeignKey(
        Modulo, on_delete=models.CASCADE, related_name="lecciones"
    )
    titulo = models.CharField(max_length=255)
    tipo = models.CharField(
        max_length=20, choices=Tipo.choices, default=Tipo.VIDEO
    )
    contenido_texto = models.TextField(blank=True, default="")
    archivo_documento = models.FileField(
        upload_to="lecciones/documentos/", max_length=500, null=True, blank=True
    )
    video_url = models.URLField(max_length=500, blank=True, default="")
    archivo_video = models.FileField(
        upload_to="lecciones/videos/", max_length=500, null=True, blank=True
    )
    duracion_minutos = models.PositiveIntegerField(default=0)
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Lección"
        verbose_name_plural = "Lecciones"
        ordering = ["orden", "id"]

    def clean(self):
        super().clean()
        if self.tipo == self.Tipo.VIDEO:
            tiene_url = bool(self.video_url and self.video_url.strip())
            tiene_archivo = bool(self.archivo_video)
            if not (tiene_url or tiene_archivo):
                raise ValidationError(
                    "Una lección de tipo VIDEO requiere 'video_url' o 'archivo_video'."
                )
        elif self.tipo == self.Tipo.LECTURA:
            if not (self.contenido_texto and self.contenido_texto.strip()):
                raise ValidationError(
                    {
                        "contenido_texto": "Una lección de tipo LECTURA requiere 'contenido_texto'."
                    }
                )
        elif self.tipo == self.Tipo.DOCUMENTO:
            if not self.archivo_documento:
                raise ValidationError(
                    {
                        "archivo_documento": "Una lección de tipo DOCUMENTO requiere 'archivo_documento'."
                    }
                )

    def __str__(self):
        return f"{self.titulo} ({self.get_tipo_display()})"


class AsignacionCurso(models.Model):
    """Asignación obligatoria o voluntaria de un curso a un usuario."""

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        EN_PROCESO = "EN_PROCESO", "En proceso"
        COMPLETADO = "COMPLETADO", "Completado"
        VENCIDO = "VENCIDO", "Vencido"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="asignaciones_curso",
    )
    curso = models.ForeignKey(
        Curso, on_delete=models.CASCADE, related_name="asignaciones"
    )
    fecha_asignacion = models.DateTimeField(auto_now_add=True)
    fecha_limite = models.DateField(null=True, blank=True)
    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.PENDIENTE
    )

    class Meta:
        verbose_name = "Asignación de Curso"
        verbose_name_plural = "Asignaciones de Cursos"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "curso"],
                name="unique_asignacion_usuario_curso",
            )
        ]

    def __str__(self):
        return f"{self.usuario} - {self.curso} ({self.estado})"


class ProgresoLeccion(models.Model):
    """Registro de completitud de una lección por usuario."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="progreso_lecciones",
    )
    leccion = models.ForeignKey(
        Leccion, on_delete=models.CASCADE, related_name="progresos"
    )
    completado = models.BooleanField(default=False)
    fecha_completado = models.DateTimeField(null=True, blank=True)
    porcentaje_visto = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "Progreso de Lección"
        verbose_name_plural = "Progresos de Lecciones"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "leccion"],
                name="unique_progreso_usuario_leccion",
            )
        ]

    def __str__(self):
        return f"{self.usuario} - {self.leccion} ({'OK' if self.completado else 'Pendiente'})"
