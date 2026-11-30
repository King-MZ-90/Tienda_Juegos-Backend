from django.urls import path

from . import views

app_name = "carrito"

urlpatterns = [
    path("", views.ver_carrito, name="ver_carrito"),
    path("agregar/<int:juego_id>/", views.agregar_al_carrito, name="agregar"),
    path("eliminar/<int:item_id>/", views.eliminar_item, name="eliminar_item"),
    path("entrega/", views.modalidad_entrega, name="modalidad_entrega"),
    path("pagar/", views.procesar_pago, name="procesar_pago"),
    path("mis-pedidos/", views.mis_pedidos, name="mis_pedidos"),
    path("pedidos/<int:pedido_id>/cancelar/", views.cancelar_pedido, name="cancelar_pedido"),
]