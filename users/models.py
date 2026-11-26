from django.contrib.auth.models import AbstractUser
from django.db import models


class Pais(models.Model):
    """País corporativo donde opera el colaborador."""

    nombre = models.CharField(max_length=100, unique=True)
    codigo = models.CharField(max_length=10, blank=True, default="")

    class Meta:
        verbose_name = "País"
        verbose_name_plural = "Países"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Unidad(models.Model):
    """Unidad o área organizacional (ej. ICT, Finanzas, RH)."""

    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(blank=True, default="")
    icono = models.ImageField(
        upload_to="iconos_unidades/", max_length=500, null=True, blank=True
    )
    paises = models.ManyToManyField(Pais, blank=True, related_name="unidades")

    class Meta:
        verbose_name = "Unidad"
        verbose_name_plural = "Unidades"
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class CustomUser(AbstractUser):
    """Modelo unificado de usuario para autenticación y perfil organizacional."""

    class Rol(models.TextChoices):
        ADMIN = "ADMIN", "Administrador"
        INSTRUCTOR = "INSTRUCTOR", "Instructor"
        EMPLEADO = "EMPLEADO", "Empleado"

    cargo = models.CharField(max_length=150, blank=True, default="")
    pais = models.ForeignKey(
        Pais,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="usuarios",
    )
    unidad = models.ForeignKey(
        Unidad,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="usuarios",
    )
    rol = models.CharField(
        max_length=20, choices=Rol.choices, default=Rol.EMPLEADO
    )
    azure_oid = models.CharField(
        max_length=128, unique=True, null=True, blank=True
    )
    fecha_ingreso = models.DateField(null=True, blank=True)
    avatar = models.ImageField(
        upload_to="avatars/", max_length=500, null=True, blank=True
    )

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"

    def _normalizar_azure_oid(self):
        if isinstance(self.azure_oid, str):
            limpio = self.azure_oid.strip()
            self.azure_oid = limpio or None

    def clean(self):
        super().clean()
        self._normalizar_azure_oid()

    def save(self, *args, **kwargs):
        self._normalizar_azure_oid()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.username


class MapeoUnidadAzure(models.Model):
    """Equivalencia entre el texto de departamento en Entra ID y una Unidad."""

    texto_azure = models.CharField(max_length=150, unique=True)
    unidad = models.ForeignKey(
        Unidad, on_delete=models.CASCADE, related_name="mapeos_azure"
    )

    class Meta:
        verbose_name = "Mapeo de Unidad Azure"
        verbose_name_plural = "Mapeos de Unidades Azure"
        ordering = ["texto_azure"]

    def __str__(self):
        return f"{self.texto_azure} -> {self.unidad}"


class MapeoPaisAzure(models.Model):
    """Equivalencia entre el texto de país/oficina en Entra ID y un Pais."""

    texto_azure = models.CharField(max_length=150, unique=True)
    pais = models.ForeignKey(
        Pais, on_delete=models.CASCADE, related_name="mapeos_azure"
    )

    class Meta:
        verbose_name = "Mapeo de País Azure"
        verbose_name_plural = "Mapeos de Países Azure"
        ordering = ["texto_azure"]

    def __str__(self):
        return f"{self.texto_azure} -> {self.pais}"
