from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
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
        EMPLEADO = "EMPLEADO", "Empleado"
        SUPERVISOR = "SUPERVISOR", "Supervisor"
        RRHH = "RRHH", "RRHH"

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
    supervisor = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="empleados_a_cargo",
    )
    supervisor_manual = models.BooleanField(
        default=False,
        help_text="Asignado por RRHH: Microsoft no lo reemplaza al iniciar sesión.",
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

    @property
    def es_rrhh(self) -> bool:
        """Acceso total: cursos, asignaciones, reportes y usuarios."""
        return bool(self.is_superuser or self.is_staff or self.rol == self.Rol.RRHH)

    @property
    def es_supervisor(self) -> bool:
        """Puede consultar el avance de sus empleados directos."""
        return self.rol == self.Rol.SUPERVISOR

    def _normalizar_azure_oid(self):
        if isinstance(self.azure_oid, str):
            limpio = self.azure_oid.strip()
            self.azure_oid = limpio or None

    def clean(self):
        super().clean()
        self._normalizar_azure_oid()
        if self.pk and self.supervisor_id == self.pk:
            raise ValidationError(
                {"supervisor": "Una persona no puede ser su propio supervisor."}
            )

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
