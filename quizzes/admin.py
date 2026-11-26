from django.contrib import admin

from .models import (
    Examen,
    IntentoExamen,
    OpcionRespuesta,
    Pregunta,
    RespuestaEstudiante,
)


class PreguntaInline(admin.TabularInline):
    model = Pregunta
    extra = 0
    fields = ("orden", "texto", "tipo", "puntos")


class OpcionRespuestaInline(admin.TabularInline):
    model = OpcionRespuesta
    extra = 0
    fields = ("texto", "es_correcta")


@admin.register(Examen)
class ExamenAdmin(admin.ModelAdmin):
    list_display = (
        "titulo",
        "curso",
        "modulo",
        "puntaje_minimo_aprobacion",
        "max_intentos",
        "tiempo_limite_minutos",
    )
    list_filter = ("curso", "modulo")
    search_fields = ("titulo", "curso__titulo", "modulo__titulo")
    inlines = [PreguntaInline]


@admin.register(Pregunta)
class PreguntaAdmin(admin.ModelAdmin):
    list_display = ("texto", "examen", "tipo", "puntos", "orden")
    list_filter = ("tipo", "examen")
    search_fields = ("texto", "examen__titulo")
    inlines = [OpcionRespuestaInline]


@admin.register(OpcionRespuesta)
class OpcionRespuestaAdmin(admin.ModelAdmin):
    list_display = ("texto", "pregunta", "es_correcta")
    list_filter = ("es_correcta", "pregunta__examen")
    search_fields = ("texto", "pregunta__texto")


@admin.register(IntentoExamen)
class IntentoExamenAdmin(admin.ModelAdmin):
    list_display = (
        "usuario",
        "examen",
        "numero_intento",
        "puntaje_obtenido",
        "aprobado",
        "fecha_finalizacion",
    )
    list_filter = ("aprobado", "examen")
    search_fields = ("usuario__username", "examen__titulo")


@admin.register(RespuestaEstudiante)
class RespuestaEstudianteAdmin(admin.ModelAdmin):
    list_display = ("intento", "pregunta")
    search_fields = ("intento__usuario__username", "pregunta__texto")
    filter_horizontal = ("opciones_seleccionadas",)
