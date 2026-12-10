from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from courses import views as course_views
from users import views as user_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("auth/", include("users.urls")),
    path("login/", user_views.login_view, name="login"),
    path("logout/", user_views.logout_view, name="logout"),
    path("mis-cursos/", course_views.mis_cursos_view, name="mis_cursos_raiz"),
    # name "catalogo" primero (resuelve y marca el menu); "mis_cursos_catalogo" es alias de reverse
    path("mis-cursos/catalogo/", course_views.catalogo_view, name="catalogo"),
    path("mis-cursos/catalogo/", course_views.catalogo_view, name="mis_cursos_catalogo"),
    path(
        "catalogo/",
        RedirectView.as_view(pattern_name="catalogo", permanent=True),
        name="catalogo_legacy",
    ),
    path("cursos/", include("courses.urls")),
    path("evaluaciones/", include("quizzes.urls")),
    path("", include("dashboard.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
