from django.urls import path
from . import views
urlpatterns=[
    path("",views.page,name="finance"),
    path("reportes/<str:fmt>/",views.report),
    path("documento/<int:pk>/",views.page,name="bill"),
    path("documento/<int:pk>/pdf/",views.pdf),
    path("documento/<int:pk>/<str:action>/",views.page),
    path("<str:action>/",views.page),
]
