from apps.dashboard import desk
from apps.dashboard.analytics import insights
from apps.chats import views as chat
from apps.portal import studio
from apps.portal import views as deliveries
from apps.portfolio.views import public_asset
from django.contrib import admin
from django.contrib.auth.views import LogoutView, PasswordChangeView, PasswordChangeDoneView
from django.urls import path, include
from apps.accounts.views import Access
from apps.public_site.views import home, account, quote
from apps.core.views import health
from apps.dashboard.views import dashboard, team
from apps.portal.views import portal

urlpatterns = [
    path("panel/clientes/",desk.directory,name="desk_clients"),
    path("panel/clientes/nuevo/", desk.new_client, name="desk_new"),
    path("panel/clientes/<int:pk>/",desk.client,name="desk_client"),
    path("panel/entregas/",desk.deliveries,name="desk_deliveries"),
    path("panel/entregas/<uuid:pk>/",desk.plan,name="desk_plan"),
    path("panel/solicitudes/",desk.inbox,name="desk_inbox"),
    path("panel/solicitudes/<int:pk>/",desk.handle,name="desk_handle"),
    path("seguridad/", include("apps.safety.urls")),
    path("google/",include("apps.integrations.urls")),
    path("panel/analitica/",insights,name="analytics"),
    path("finanzas/",include("apps.billing.urls")),
    path("ia/",chat.page,name="nexus_chat"),
    path("ia/enviar/",chat.ask),
    path("ia/historial/",chat.history),
    path("ia/modelos/",chat.probe),
    path("ia/hilo/<uuid:pk>/",chat.detail),
    path("panel/galerias/", studio.index, name="studio"),
    path("panel/galerias/nueva/", studio.edit, name="studio_new"),
    path("panel/galerias/<uuid:pk>/", studio.edit, name="studio_edit"),
    path("panel/galerias/<uuid:pk>/portada/<int:item>/", studio.set_cover, name="set_cover"),
    path("panel/miniatura/<int:pk>/", studio.studio_thumb, name="studio_thumb"),
    path("portal/miniatura/<int:pk>/", studio.thumb, name="thumb"),
    path("obra/<str:key>/", public_asset, name="public_asset"),
    path("", home, name="home"),
    path("mi-cuenta/", account, name="account"),
    path("cotizar/", quote, name="quote"),
    path("acceso/", Access.as_view(), name="login"),
    path("salir/", LogoutView.as_view(), name="logout"),
    path("clave/", PasswordChangeView.as_view(template_name="password.html", success_url="/clave/lista/"), name="password"),
    path("clave/lista/", PasswordChangeDoneView.as_view(template_name="done.html"), name="done"),
    path("portal/", portal, name="portal"),
    path("portal/<uuid:pk>/", deliveries.gallery, name="gallery"),
    path("portal/<uuid:pk>/zip/", deliveries.archive, name="archive"),
    path("portal/vista/<int:pk>/", deliveries.content, name="preview"),
    path("portal/original/<int:pk>/", deliveries.content, {"download":True}, name="download"),
    path("portal/favorito/<int:pk>/", deliveries.favorite, name="favorite"),
    path("panel/", dashboard, name="dashboard"),
    path("panel/equipo/", team, name="team"),
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
]
