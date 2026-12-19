from django.urls import path
from . import views
urlpatterns = [
    path("",views.page,name="google"),
    path("retorno/",views.callback),
    path("conectar/",views.connect),
    path("desconectar/",views.disconnect),
    path("proyecto/<uuid:pk>/<str:kind>/",views.send),
]
