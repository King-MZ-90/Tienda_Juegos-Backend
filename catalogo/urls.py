from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("", views.lista_juegos, name="lista_juegos"),
    path("herramientas/", views.lista_herramientas, name="lista_herramientas"),
    path("juego/<slug:slug>/", views.detalle_juego, name="detalle_juego"),
]