from django.urls import path
from . import views

app_name = "carrito"

urlpatterns = [
    path("", views.ver_carrito, name="ver_carrito"),
    path("entrega/", views.modalidad_entrega, name="modalidad_entrega"),
    path("agregar/<int:juego_id>/", views.agregar_al_carrito, name="agregar"),
    path("eliminar/<int:item_id>/", views.eliminar_item, name="eliminar_item"),
    path("mp/iniciar/", views.iniciar_pago_mp, name="mp_iniciar"),
    path("mp/retorno/", views.retorno_pago_mp, name="mp_retorno"),
    path("pedidos/", views.mis_pedidos, name="mis_pedidos"),
    path("pedidos/<int:pedido_id>/cancelar/", views.cancelar_pedido, name="cancelar_pedido"),
    path("pedidos/<int:pedido_id>/entregado/", views.marcar_entregado, name="marcar_entregado"),
]