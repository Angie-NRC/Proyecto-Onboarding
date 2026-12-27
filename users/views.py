import logging
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import (
    authenticate,
    login as auth_login,
    logout as auth_logout,
    update_session_auth_hash,
)
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from users.forms import AvatarForm
from users.models import CustomUser
from users.services.microsoft_auth import (
    MOCK_PROFILES,
    MicrosoftAuthError,
    esta_configurado_microsoft,
    generar_url_autorizacion,
    intercambiar_codigo_por_token,
    obtener_perfil_graph,
    sincronizar_usuario_microsoft,
)

logger = logging.getLogger(__name__)


def _safe_next_url(request, candidate: str | None = None, fallback: str | None = None) -> str:
    destino = (
        candidate
        if candidate is not None
        else (request.POST.get("next") or request.GET.get("next") or "")
    )
    if destino and url_has_allowed_host_and_scheme(
        url=destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return destino
    return fallback or settings.LOGIN_REDIRECT_URL


def _iniciar_sesion(request, user, backend: str | None = None) -> None:
    """Abre la sesión y recuerda si es la primera vez que la persona entra."""
    primer_ingreso = user.last_login is None
    auth_login(request, user, backend=backend)
    request.session["primer_ingreso"] = primer_ingreso


@require_http_methods(["GET", "POST"])
def login_view(request):
    """Inicio de sesión híbrido (credenciales locales + botón Microsoft Entra ID)."""
    next_url = _safe_next_url(request)

    if request.method == "GET" and request.user.is_authenticated:
        return redirect(next_url)

    if request.method == "POST":
        identificador = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""

        user = authenticate(request, username=identificador, password=password)
        if user is None and "@" in identificador:
            candidatos = list(
                CustomUser.objects.filter(
                    email__iexact=identificador, is_active=True
                )[:2]
            )
            if len(candidatos) == 1:
                user = authenticate(
                    request, username=candidatos[0].username, password=password
                )

        if user is not None:
            _iniciar_sesion(request, user)
            messages.success(
                request, f"Bienvenido, {user.get_full_name() or user.username}."
            )
            return redirect(next_url)

        messages.error(
            request, "Credenciales inválidas. Verifica tu usuario y contraseña."
        )

    return render(
        request,
        "login.html",
        {
            "next": request.GET.get("next", ""),
            "microsoft_disponible": esta_configurado_microsoft()
            or settings.AZURE_MOCK_LOGIN,
            "es_modo_mock": not esta_configurado_microsoft()
            and settings.AZURE_MOCK_LOGIN,
        },
    )


def logout_view(request):
    """Cierra la sesión actual y redirige al login."""
    auth_logout(request)
    messages.info(request, "Has cerrado sesión correctamente.")
    return redirect("users:login")


def microsoft_login_view(request):
    """Inicia el flujo OAuth2 hacia Microsoft Entra ID o modo simulado."""
    next_url = _safe_next_url(request)
    state = secrets.token_urlsafe(32)
    request.session["ms_auth_state"] = state
    request.session["ms_auth_next"] = next_url

    if esta_configurado_microsoft():
        redirect_uri = settings.AZURE_REDIRECT_URI or request.build_absolute_uri(
            reverse("users:microsoft_callback")
        )
        return redirect(
            generar_url_autorizacion(state=state, redirect_uri=redirect_uri)
        )

    if settings.AZURE_MOCK_LOGIN:
        return redirect("users:microsoft_mock")

    messages.error(
        request,
        "El inicio de sesión con Microsoft no está configurado en este entorno.",
    )
    return redirect("users:login")


def microsoft_callback_view(request):
    """Procesa el callback de Microsoft Entra ID y sincroniza el perfil."""
    expected_state = request.session.pop("ms_auth_state", None)
    raw_next = request.session.pop("ms_auth_next", None)
    next_url = _safe_next_url(request, candidate=raw_next)

    received_state = request.GET.get("state")
    if not expected_state or received_state != expected_state:
        messages.error(
            request,
            "La validación de seguridad de Microsoft expiró o es inválida. Intenta nuevamente.",
        )
        return redirect("users:login")

    if "error" in request.GET:
        logger.warning(
            "Microsoft devolvió error en el callback: %s (%s)",
            request.GET.get("error"),
            request.GET.get("error_description", ""),
        )
        if request.GET.get("error") == "access_denied":
            messages.error(
                request,
                "Cancelaste el inicio de sesión con Microsoft. Puedes intentarlo de nuevo cuando quieras.",
            )
        else:
            messages.error(
                request,
                "Microsoft rechazó el inicio de sesión. Intenta nuevamente o contacta al administrador.",
            )
        return redirect("users:login")

    code = request.GET.get("code")
    if not code:
        messages.error(request, "No se recibió el código de autorización de Microsoft.")
        return redirect("users:login")

    redirect_uri = settings.AZURE_REDIRECT_URI or request.build_absolute_uri(
        reverse("users:microsoft_callback")
    )
    try:
        token_data = intercambiar_codigo_por_token(
            code=code, redirect_uri=redirect_uri
        )
        perfil = obtener_perfil_graph(token_data["access_token"])
        user, _ = sincronizar_usuario_microsoft(perfil)
    except MicrosoftAuthError as exc:
        messages.error(request, str(exc))
        return redirect("users:login")

    _iniciar_sesion(request, user, backend="django.contrib.auth.backends.ModelBackend")
    messages.success(
        request,
        f"Sesión corporativa iniciada como {user.get_full_name() or user.username}.",
    )
    return redirect(next_url)


@require_http_methods(["GET", "POST"])
def microsoft_mock_login_view(request):
    """Selector de perfiles simulados cuando AZURE_MOCK_LOGIN=True."""
    if not settings.AZURE_MOCK_LOGIN:
        return HttpResponseForbidden("El modo simulado de Microsoft está deshabilitado.")

    if request.method == "POST":
        profile_key = request.POST.get("profile_key", "")
        perfil = MOCK_PROFILES.get(profile_key)
        if not perfil:
            messages.error(request, "Perfil simulado no válido.")
            return redirect("users:microsoft_mock")

        raw_next = request.session.pop("ms_auth_next", None) or request.POST.get("next")
        next_url = _safe_next_url(request, candidate=raw_next)

        user, _ = sincronizar_usuario_microsoft(dict(perfil))
        _iniciar_sesion(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(
            request,
            f"Sesión simulada Microsoft iniciada como {user.get_full_name() or user.username}.",
        )
        return redirect(next_url)

    return render(
        request,
        "users/microsoft_mock.html",
        {"profiles": MOCK_PROFILES},
    )


@login_required
@require_http_methods(["GET", "POST"])
def perfil_cuenta_view(request):
    """Página "Mi cuenta": datos Microsoft (solo lectura), avatar y contraseña local."""
    user = request.user
    es_microsoft = user.azure_oid is not None
    avatar_form = AvatarForm(instance=user)
    password_form = None if es_microsoft else PasswordChangeForm(user)

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "avatar":
            avatar_form = AvatarForm(request.POST, request.FILES, instance=user)
            if avatar_form.is_valid():
                avatar_form.save()
                messages.success(request, "Tu foto de perfil se actualizó.")
                return redirect("users:perfil_cuenta")
            # Evita que la instancia muestre un avatar inválido sin guardar.
            user.refresh_from_db()
        elif accion == "password" and not es_microsoft:
            password_form = PasswordChangeForm(user, request.POST)
            if password_form.is_valid():
                usuario = password_form.save()
                update_session_auth_hash(request, usuario)
                messages.success(request, "Tu contraseña se cambió correctamente.")
                return redirect("users:perfil_cuenta")

    return render(
        request,
        "perfil_cuenta.html",
        {
            "es_microsoft": es_microsoft,
            "avatar_form": avatar_form,
            "password_form": password_form,
        },
    )
