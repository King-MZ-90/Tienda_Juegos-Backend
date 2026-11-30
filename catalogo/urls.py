from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("", views.lista_juegos, name="lista_juegos"),
    path("herramientas/", views.lista_herramientas, name="lista_herramientas"),
    path("juego/<slug:slug>/", views.detalle_juego, name="detalle_juego"),
    path("juego/<slug:slug>/comentarios/", views.comentarios_juego, name="comentarios_juego"),
    path("juego/<slug:slug>/resena/", views.guardar_resena, name="guardar_resena"),
    path("resena/<int:resena_id>/eliminar/", views.eliminar_resena, name="eliminar_resena"),
]