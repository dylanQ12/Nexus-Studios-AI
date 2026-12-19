from django.urls import path
from . import views
urlpatterns=[
    path("",views.panel,name="security"),
    path("verificar/",views.verify,name="verify"),
    path("cerrar/<uuid:pk>/",views.revoke,name="revoke"),
]
