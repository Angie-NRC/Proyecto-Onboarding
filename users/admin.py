from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, MapeoPaisAzure, MapeoUnidadAzure, Pais, Unidad


@admin.action(description="Recalcular inducciones de usuarios seleccionados")
def recalcular_asignaciones_seleccionados(modeladmin, request, queryset):
    from courses.services.asignaciones import recalcular_asignaciones_usuario

    total_creadas = 0
    for usuario in queryset:
        res = recalcular_asignaciones_usuario(usuario)
        total_creadas += res["creadas"]
    modeladmin.message_user(
        request,
        f"Asignaciones recalculadas para {queryset.count()} usuario(s). Nuevas creadas: {total_creadas}.",
        level=messages.SUCCESS,
    )


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "rol",
        "unidad",
        "pais",
        "is_staff",
        "is_active",
    )
    list_filter = ("rol", "unidad", "pais", "is_staff", "is_superuser", "is_active")
    search_fields = ("username", "email", "first_name", "last_name", "cargo", "azure_oid")
    autocomplete_fields = ("supervisor",)
    actions = [recalcular_asignaciones_seleccionados]
    fieldsets = UserAdmin.fieldsets + (
        (
            "Perfil Organizacional y SSO",
            {
                "fields": (
                    "rol",
                    "cargo",
                    "pais",
                    "unidad",
                    "supervisor",
                    "supervisor_manual",
                    "fecha_ingreso",
                    "azure_oid",
                    "avatar",
                )
            },
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Perfil Organizacional",
            {"fields": ("email", "rol", "cargo", "pais", "unidad", "fecha_ingreso")},
        ),
    )

    def save_model(self, request, obj, form, change):
        cambio_organizacion = not change or (
            form is not None
            and any(campo in form.changed_data for campo in ("unidad", "pais", "is_active"))
        )
        super().save_model(request, obj, form, change)
        if cambio_organizacion:
            from courses.services.asignaciones import recalcular_asignaciones_usuario

            recalcular_asignaciones_usuario(obj)


@admin.register(Pais)
class PaisAdmin(admin.ModelAdmin):
    list_display = ("nombre", "codigo")
    search_fields = ("nombre", "codigo")


@admin.register(Unidad)
class UnidadAdmin(admin.ModelAdmin):
    list_display = ("nombre",)
    search_fields = ("nombre",)
    filter_horizontal = ("paises",)


@admin.register(MapeoUnidadAzure)
class MapeoUnidadAzureAdmin(admin.ModelAdmin):
    list_display = ("texto_azure", "unidad")
    list_filter = ("unidad",)
    search_fields = ("texto_azure", "unidad__nombre")


@admin.register(MapeoPaisAzure)
class MapeoPaisAzureAdmin(admin.ModelAdmin):
    list_display = ("texto_azure", "pais")
    list_filter = ("pais",)
    search_fields = ("texto_azure", "pais__nombre")
