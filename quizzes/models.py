from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class Examen(models.Model):
    """Evaluación asociada exactamente a un Curso o a un Módulo."""

    curso = models.ForeignKey(
        "courses.Curso",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="examenes",
    )
    modulo = models.ForeignKey(
        "courses.Modulo",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="examenes",
    )
    titulo = models.CharField(max_length=255)
    descripcion = models.TextField(blank=True, default="")
    puntaje_minimo_aprobacion = models.PositiveIntegerField(
        default=70,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    max_intentos = models.PositiveIntegerField(
        default=3, validators=[MinValueValidator(1)]
    )
    tiempo_limite_minutos = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        verbose_name = "Examen"
        verbose_name_plural = "Exámenes"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(curso__isnull=False, modulo__isnull=True)
                    | Q(curso__isnull=True, modulo__isnull=False)
                ),
                name="examen_exactamente_curso_o_modulo",
            )
        ]

    def clean(self):
        super().clean()
        tiene_curso = self.curso_id is not None
        tiene_modulo = self.modulo_id is not None
        if tiene_curso == tiene_modulo:
            raise ValidationError(
                "El examen debe asociarse exactamente a un curso o a un módulo (no a ambos ni a ninguno)."
            )

    def __str__(self):
        return self.titulo


class Pregunta(models.Model):
    """Pregunta perteneciente a un Examen."""

    class Tipo(models.TextChoices):
        OPCION_UNICA = "OPCION_UNICA", "Opción única"
        OPCION_MULTIPLE = "OPCION_MULTIPLE", "Opción múltiple"
        VERDADERO_FALSO = "VERDADERO_FALSO", "Verdadero / Falso"

    examen = models.ForeignKey(
        Examen, on_delete=models.CASCADE, related_name="preguntas"
    )
    texto = models.TextField()
    tipo = models.CharField(
        max_length=20, choices=Tipo.choices, default=Tipo.OPCION_UNICA
    )
    puntos = models.PositiveIntegerField(default=1)
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Pregunta"
        verbose_name_plural = "Preguntas"
        ordering = ["orden", "id"]

    def __str__(self):
        return self.texto[:80]


class OpcionRespuesta(models.Model):
    """Alternativa de respuesta para una Pregunta."""

    pregunta = models.ForeignKey(
        Pregunta, on_delete=models.CASCADE, related_name="opciones"
    )
    texto = models.CharField(max_length=600)
    es_correcta = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Opción de Respuesta"
        verbose_name_plural = "Opciones de Respuesta"

    def __str__(self):
        return self.texto[:80]


class IntentoExamen(models.Model):
    """Registro de cada intento realizado por un usuario en un Examen."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="intentos_examen",
    )
    examen = models.ForeignKey(
        Examen, on_delete=models.CASCADE, related_name="intentos"
    )
    numero_intento = models.PositiveIntegerField(default=1)
    puntaje_obtenido = models.PositiveIntegerField(default=0)
    aprobado = models.BooleanField(default=False)
    fecha_inicio = models.DateTimeField(null=True, blank=True)
    fecha_finalizacion = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Intento de Examen"
        verbose_name_plural = "Intentos de Examen"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "examen", "numero_intento"],
                name="unique_intento_usuario_examen_numero",
            )
        ]

    def __str__(self):
        return f"{self.usuario} - {self.examen} (Intento {self.numero_intento})"


class RespuestaEstudiante(models.Model):
    """Opciones seleccionadas por el usuario para una pregunta en un intento."""

    intento = models.ForeignKey(
        IntentoExamen, on_delete=models.CASCADE, related_name="respuestas"
    )
    pregunta = models.ForeignKey(
        Pregunta, on_delete=models.CASCADE, related_name="respuestas_estudiantes"
    )
    opciones_seleccionadas = models.ManyToManyField(
        OpcionRespuesta, blank=True, related_name="respuestas_donde_elegida"
    )

    class Meta:
        verbose_name = "Respuesta de Estudiante"
        verbose_name_plural = "Respuestas de Estudiantes"
        constraints = [
            models.UniqueConstraint(
                fields=["intento", "pregunta"],
                name="unique_respuesta_intento_pregunta",
            )
        ]

    def __str__(self):
        return f"Respuesta {self.intento_id} - P{self.pregunta_id}"
