from django.urls import path

from . import views

app_name = "carrito"

urlpatterns = [
    path("", views.ver_carrito, name="ver_carrito"),
    path("agregar/<int:juego_id>/", views.agregar_al_carrito, name="agregar"),
]