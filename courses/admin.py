from django.contrib import admin, messages

from .models import AsignacionCurso, Curso, Leccion, Modulo, ProgresoLeccion


@admin.action(description="Recalcular asignaciones a usuarios objetivo")
def recalcular_asignaciones_cursos_seleccionados(modeladmin, request, queryset):
    from courses.services.asignaciones import recalcular_asignaciones_curso

    total_creadas = 0
    for curso in queryset:
        res = recalcular_asignaciones_curso(curso)
        total_creadas += res["creadas"]
    modeladmin.message_user(
        request,
        f"Asignaciones recalculadas para {queryset.count()} curso(s). Nuevas creadas: {total_creadas}.",
        level=messages.SUCCESS,
    )


class ModuloInline(admin.TabularInline):
    model = Modulo
    extra = 0
    fields = ("orden", "titulo", "descripcion")


class LeccionInline(admin.StackedInline):
    model = Leccion
    extra = 0
    fields = (
        "orden",
        "titulo",
        "tipo",
        "duracion_minutos",
        "video_url",
        "archivo_video",
        "archivo_documento",
        "contenido_texto",
    )


@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):
    list_display = (
        "titulo",
        "estado",
        "es_obligatorio",
        "generado_por_ia",
        "tiempo_estimado_minutos",
        "fecha_creacion",
    )
    list_filter = ("estado", "es_obligatorio", "generado_por_ia", "unidades_objetivo", "paises_objetivo")
    search_fields = ("titulo", "descripcion")
    filter_horizontal = ("unidades_objetivo", "paises_objetivo")
    actions = [recalcular_asignaciones_cursos_seleccionados]
    inlines = [ModuloInline]


@admin.register(Modulo)
class ModuloAdmin(admin.ModelAdmin):
    list_display = ("titulo", "curso", "orden")
    list_filter = ("curso",)
    search_fields = ("titulo", "curso__titulo")
    inlines = [LeccionInline]


@admin.register(Leccion)
class LeccionAdmin(admin.ModelAdmin):
    list_display = ("titulo", "modulo", "tipo", "orden", "duracion_minutos")
    list_filter = ("tipo", "modulo__curso")
    search_fields = ("titulo", "modulo__titulo", "modulo__curso__titulo")


@admin.register(AsignacionCurso)
class AsignacionCursoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "curso", "estado", "fecha_limite", "fecha_asignacion")
    list_filter = ("estado", "curso")
    search_fields = ("usuario__username", "curso__titulo")


@admin.register(ProgresoLeccion)
class ProgresoLeccionAdmin(admin.ModelAdmin):
    list_display = ("usuario", "leccion", "completado", "fecha_completado")
    list_filter = ("completado", "leccion__modulo__curso")
    search_fields = ("usuario__username", "leccion__titulo")
