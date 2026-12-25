import logging
from typing import Any

from django.conf import settings
from django.db import transaction
import msal
import requests

from users.models import CustomUser, MapeoPaisAzure, MapeoUnidadAzure, Pais, Unidad

logger = logging.getLogger(__name__)

GRAPH_ME_URL = "https://graph.microsoft.com/v1.0/me"
GRAPH_SELECT_FIELDS = (
    "id,displayName,givenName,surname,mail,userPrincipalName,"
    "jobTitle,department,country,officeLocation"
)
GRAPH_MANAGER_URL = f"{GRAPH_ME_URL}/manager"
GRAPH_SCOPES = ["User.Read"]
# Leer el jefe exige este permiso, con consentimiento del administrador del tenant.
GRAPH_SCOPE_MANAGER = "User.Read.All"

MOCK_PROFILES: dict[str, dict[str, Any]] = {
    "empleado": {
        "id": "mock-oid-empleado-001",
        "displayName": "Laura Gómez",
        "givenName": "Laura",
        "surname": "Gómez",
        "mail": "laura.gomez@nrc.no",
        "userPrincipalName": "laura.gomez@nrc.no",
        "jobTitle": "Oficial de Programas",
        "department": "ICT",
        "country": "Colombia",
        "officeLocation": "Bogota",
        "manager": {"id": "mock-oid-supervisor-002"},
        "_mock_rol": CustomUser.Rol.EMPLEADO,
        "_etiqueta": "Empleado (Laura Gómez — ICT / Colombia)",
    },
    "supervisor": {
        "id": "mock-oid-supervisor-002",
        "displayName": "Carlos Méndez",
        "givenName": "Carlos",
        "surname": "Méndez",
        "mail": "carlos.mendez@nrc.no",
        "userPrincipalName": "carlos.mendez@nrc.no",
        "jobTitle": "Coordinador de Programas",
        "department": "ICT",
        "country": "Colombia",
        "officeLocation": "Medellin",
        "_mock_rol": CustomUser.Rol.SUPERVISOR,
        "_etiqueta": "Supervisor (Carlos Méndez — ICT)",
    },
    "rrhh": {
        "id": "mock-oid-admin-003",
        "displayName": "Administrador Corporativo",
        "givenName": "Admin",
        "surname": "Corporativo",
        "mail": "admin.sso@nrc.no",
        "userPrincipalName": "admin.sso@nrc.no",
        "jobTitle": "Gerente de Talento Humano",
        "department": "ICT",
        "country": "Colombia",
        "officeLocation": "Bogota",
        "_mock_rol": CustomUser.Rol.RRHH,
        "_etiqueta": "RRHH (Admin Corporativo)",
    },
}


class MicrosoftAuthError(Exception):
    """Error durante el flujo OAuth2/MSAL o consulta a Microsoft Graph."""


def esta_configurado_microsoft() -> bool:
    """Indica si las credenciales reales de Azure Entra ID están configuradas."""
    return bool(
        settings.AZURE_CLIENT_ID
        and settings.AZURE_CLIENT_SECRET
        and settings.AZURE_TENANT_ID
    )


def _scopes_graph() -> list[str]:
    if settings.AZURE_SYNC_SUPERVISOR:
        return [*GRAPH_SCOPES, GRAPH_SCOPE_MANAGER]
    return list(GRAPH_SCOPES)


def construir_app_msal() -> msal.ConfidentialClientApplication:
    """Construye el cliente confidencial MSAL para el tenant configurado."""
    if not esta_configurado_microsoft():
        raise MicrosoftAuthError(
            "La integración con Microsoft Entra ID no está configurada."
        )
    authority = f"https://login.microsoftonline.com/{settings.AZURE_TENANT_ID}"
    return msal.ConfidentialClientApplication(
        client_id=settings.AZURE_CLIENT_ID,
        authority=authority,
        client_credential=settings.AZURE_CLIENT_SECRET,
    )


def generar_url_autorizacion(state: str, redirect_uri: str | None = None) -> str:
    """Genera la URL de inicio de sesión OAuth2 en Microsoft Entra ID."""
    app = construir_app_msal()
    destino = redirect_uri or settings.AZURE_REDIRECT_URI
    return app.get_authorization_request_url(
        scopes=_scopes_graph(),
        state=state,
        redirect_uri=destino,
    )


def intercambiar_codigo_por_token(
    code: str, redirect_uri: str | None = None
) -> dict[str, Any]:
    """Intercambia el código de autorización por tokens de acceso MSAL."""
    if not code:
        raise MicrosoftAuthError("No se recibió el código de autorización de Microsoft.")
    app = construir_app_msal()
    destino = redirect_uri or settings.AZURE_REDIRECT_URI
    resultado = app.acquire_token_by_authorization_code(
        code=code,
        scopes=_scopes_graph(),
        redirect_uri=destino,
    )
    if not isinstance(resultado, dict) or "access_token" not in resultado:
        if isinstance(resultado, dict):
            logger.warning(
                "Microsoft rechazó el código de autorización: %s",
                resultado.get("error_description") or resultado.get("error"),
            )
        raise MicrosoftAuthError(
            "No fue posible obtener el token de acceso de Microsoft. "
            "El código pudo haber expirado o ser inválido; inicia sesión nuevamente."
        )
    return resultado


def obtener_perfil_graph(access_token: str) -> dict[str, Any]:
    """Consulta el perfil del usuario autenticado en Microsoft Graph (/v1.0/me)."""
    if not access_token:
        raise MicrosoftAuthError("Token de acceso inválido para Microsoft Graph.")
    try:
        respuesta = requests.get(
            GRAPH_ME_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            params={"$select": GRAPH_SELECT_FIELDS},
            timeout=10,
        )
    except requests.RequestException as exc:
        raise MicrosoftAuthError(
            "Error de conexión al consultar el perfil en Microsoft Graph."
        ) from exc

    if respuesta.status_code != 200:
        raise MicrosoftAuthError(
            f"Microsoft Graph respondió con estado HTTP {respuesta.status_code}."
        )

    try:
        datos = respuesta.json()
    except ValueError as exc:
        raise MicrosoftAuthError(
            "Respuesta inválida al leer los datos de Microsoft Graph."
        ) from exc

    if not isinstance(datos, dict):
        raise MicrosoftAuthError("Formato inesperado del perfil de Microsoft Graph.")
    if settings.AZURE_SYNC_SUPERVISOR:
        _agregar_manager_graph(access_token, datos)
    return datos


def _agregar_manager_graph(access_token: str, datos: dict[str, Any]) -> None:
    """Agrega datos["manager"] (None si no tiene). Un fallo aquí no impide el ingreso."""
    try:
        respuesta = requests.get(
            GRAPH_MANAGER_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            params={"$select": "id,mail,userPrincipalName"},
            timeout=10,
        )
        if respuesta.status_code == 404:
            datos["manager"] = None
        elif respuesta.status_code == 200:
            manager = respuesta.json()
            if isinstance(manager, dict) and manager.get("id"):
                datos["manager"] = manager
        else:
            logger.warning(
                "No se pudo leer el jefe en Microsoft Graph: HTTP %s",
                respuesta.status_code,
            )
    except (requests.RequestException, ValueError) as exc:
        logger.warning("No se pudo leer el jefe en Microsoft Graph: %s", exc)


def resolver_supervisor_azure(manager: dict[str, Any] | None) -> CustomUser | None:
    """Busca en el portal la cuenta del jefe informado por Microsoft."""
    if not manager:
        return None
    supervisor = CustomUser.objects.filter(azure_oid=manager.get("id")).first()
    upn = (manager.get("userPrincipalName") or "").strip()
    if supervisor is None and upn:
        supervisor = CustomUser.objects.filter(
            username__iexact=upn, azure_oid__isnull=True
        ).first()
    if supervisor is None:
        logger.warning("El jefe informado por Microsoft aún no tiene cuenta en el portal.")
    return supervisor


def resolver_unidad_azure(texto_departamento: str | None) -> Unidad | None:
    """Resuelve una Unidad interna a partir del alias configurado en MapeoUnidadAzure."""
    if not texto_departamento:
        return None
    limpio = texto_departamento.strip()
    if not limpio:
        return None
    mapeo = (
        MapeoUnidadAzure.objects.select_related("unidad")
        .filter(texto_azure__iexact=limpio)
        .first()
    )
    return mapeo.unidad if mapeo else None


def resolver_pais_azure(
    texto_pais: str | None, texto_oficina: str | None = None
) -> Pais | None:
    """Resuelve un Pais interno probando primero country y luego officeLocation."""
    for candidato in (texto_pais, texto_oficina):
        if not candidato:
            continue
        limpio = candidato.strip()
        if not limpio:
            continue
        mapeo = (
            MapeoPaisAzure.objects.select_related("pais")
            .filter(texto_azure__iexact=limpio)
            .first()
        )
        if mapeo:
            return mapeo.pais
    return None


def _extraer_nombres(datos_graph: dict[str, Any]) -> tuple[str, str]:
    first_name = (datos_graph.get("givenName") or "").strip()
    last_name = (datos_graph.get("surname") or "").strip()
    if first_name or last_name:
        return first_name[:150], last_name[:150]

    display_name = (datos_graph.get("displayName") or "").strip()
    if not display_name:
        return "", ""
    partes = display_name.split(None, 1)
    first = partes[0][:150]
    last = partes[1][:150] if len(partes) > 1 else ""
    return first, last


def sincronizar_usuario_microsoft(
    datos_graph: dict[str, Any],
) -> tuple[CustomUser, bool]:
    """Sincroniza o crea un CustomUser a partir del payload de Microsoft Graph."""
    oid = (datos_graph.get("id") or "").strip()
    if not oid:
        raise MicrosoftAuthError(
            "El perfil de Microsoft Graph no incluye el identificador único 'id'."
        )

    email = (
        datos_graph.get("mail") or datos_graph.get("userPrincipalName") or ""
    ).strip()
    username = (
        datos_graph.get("userPrincipalName") or email or f"ms_{oid}"
    ).strip()[:150]
    first_name, last_name = _extraer_nombres(datos_graph)
    cargo = (datos_graph.get("jobTitle") or "").strip()[:150]
    department = (datos_graph.get("department") or "").strip()
    country = (datos_graph.get("country") or "").strip()
    office = (datos_graph.get("officeLocation") or "").strip()

    from courses.services.asignaciones import recalcular_asignaciones_usuario

    with transaction.atomic():
        user = CustomUser.objects.filter(azure_oid=oid).first()
        if user is None:
            user = CustomUser.objects.filter(username=username).first()

        creado = user is None
        if creado:
            rol_inicial = CustomUser.Rol.EMPLEADO
            mock_rol = datos_graph.get("_mock_rol")
            if mock_rol in CustomUser.Rol.values:
                rol_inicial = mock_rol
            user = CustomUser(
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                cargo=cargo,
                rol=rol_inicial,
                azure_oid=oid,
            )
            user.set_unusable_password()
        else:
            user.azure_oid = oid
            if email:
                user.email = email
            if first_name:
                user.first_name = first_name
            if last_name:
                user.last_name = last_name
            if "jobTitle" in datos_graph and datos_graph.get("jobTitle") is not None:
                user.cargo = cargo

        if department:
            unidad_resuelta = resolver_unidad_azure(department)
            if unidad_resuelta is not None:
                user.unidad = unidad_resuelta
            else:
                logger.warning(
                    "Sin equivalencia en MapeoUnidadAzure para department=%r",
                    department,
                )

        if country or office:
            pais_resuelto = resolver_pais_azure(country, office)
            if pais_resuelto is not None:
                user.pais = pais_resuelto
            else:
                logger.warning(
                    "Sin equivalencia en MapeoPaisAzure para country=%r office=%r",
                    country,
                    office,
                )

        # Sin la clave "manager" no hubo lectura: se conserva el supervisor actual.
        # La marca manual solo protege si hay supervisor (su cuenta pudo eliminarse).
        protegido = user.supervisor_manual and user.supervisor_id is not None
        if "manager" in datos_graph and not protegido:
            user.supervisor_manual = False
            supervisor = resolver_supervisor_azure(datos_graph["manager"])
            user.supervisor = supervisor if supervisor != user else None

        user.save()
        recalcular_asignaciones_usuario(user)

    return user, creado
