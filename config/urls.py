from apps.public_site import editor
from apps.dashboard import desk
from apps.dashboard.analytics import insights
from apps.chats import views as chat
from apps.portal import studio, premium, selection, cinema, transfers
from apps.portal import views as deliveries
from apps.portfolio.views import public_asset
from django.contrib import admin
from django.contrib.auth.views import LogoutView, PasswordChangeView, PasswordChangeDoneView
from django.urls import path, include
from apps.accounts.views import Access
from apps.public_site.views import home, account, quote
from apps.core.views import health
from apps.dashboard.views import dashboard
from apps.dashboard import operations as ops
from apps.portal.client import home as portal, portrait, mark_read

urlpatterns = [
    path("panel/galerias/<uuid:pk>/cargas/",transfers.uploads,name="uploads"),
    path("panel/cine/",cinema.board,name="cinema_board"),
    path("portal/cine/<int:pk>/",cinema.room,name="cinema"),
    path("portal/cine/<int:pk>/<int:number>/<slug:kind>/",cinema.media,name="cinema_media"),
    path("portal/<uuid:pk>/seleccion/",selection.choose,name="choose"),
    path("panel/galerias/<uuid:pk>/seleccion/",selection.manage,name="manage_selection"),
    path("panel/galerias/<uuid:pk>/gestionar/",premium.manage,name="premium"),
    path("panel/galerias/<uuid:pk>/subir/",premium.upload,name="upload_asset"),
    path("invitacion/<uuid:token>/",premium.guest,name="guest"),
    path("invitacion/foto/<int:pk>/",premium.guest_media,name="guest_media"),
    path("invitacion/mini/<int:pk>/",premium.guest_media,{"thumbnail":True},name="guest_thumb"),
    path("panel/web/",editor.edit,name="web_editor"),
    path("panel/web/version/<int:version>/",editor.preview,name="web_version"),
    path("panel/web/vista/",editor.preview,name="web_preview"),
    path("panel/tareas/",ops.tasks,name="desk_tasks"),
    path("panel/tareas/<int:pk>/estado/",ops.task_state,name="task_state"),
    path("panel/entregas/<uuid:pk>/tarea/",ops.task_edit,name="task_add"),
    path("panel/entregas/<uuid:pk>/tarea/<int:task_id>/",ops.task_edit,name="task_edit"),
    path("panel/solicitudes/<int:pk>/seguimiento/",ops.follow,name="desk_follow"),
    path("panel/configuracion/",ops.settings_page,name="desk_settings"),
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
    path("panel/galerias/<uuid:pk>/vista/",studio.review,name="studio_view"),
    path("panel/galerias/<uuid:pk>/album/",studio.assign_album,name="assign_album"),
    path("panel/galerias/archivo/<int:pk>/",studio.media,name="studio_media"),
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
    path("portal/perfil/foto/",portrait,name="client_photo"),
    path("portal/avisos/leidos/",mark_read,name="client_read"),
    path("portal/", portal, name="portal"),
    path("portal/<uuid:pk>/", deliveries.gallery, name="gallery"),
    path("portal/<uuid:pk>/zip/", deliveries.archive, name="archive"),
    path("portal/vista/<int:pk>/", deliveries.content, name="preview"),
    path("portal/original/<int:pk>/", deliveries.content, {"download":True}, name="download"),
    path("portal/favorito/<int:pk>/", deliveries.favorite, name="favorite"),
    path("panel/", dashboard, name="dashboard"),
    path("panel/equipo/", ops.team, name="team"),
    path("panel/equipo/nuevo/", ops.staff_new, name="desk_staff_new"),
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
]
