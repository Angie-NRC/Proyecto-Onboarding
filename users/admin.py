from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser, MapeoPaisAzure, MapeoUnidadAzure, Pais, Unidad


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
    fieldsets = UserAdmin.fieldsets + (
        (
            "Perfil Organizacional y SSO",
            {
                "fields": (
                    "rol",
                    "cargo",
                    "pais",
                    "unidad",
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
