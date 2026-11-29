from django.contrib import admin

from .models import Carrito, DetallePedido, ItemCarrito, Pedido


class ItemCarritoInline(admin.TabularInline):
    model = ItemCarrito
    extra = 0
    readonly_fields = ("juego", "cantidad", "subtotal")


@admin.register(Carrito)
class CarritoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "total_items", "total_precio", "actualizado_en")
    search_fields = ("usuario__username", "usuario__email")
    inlines = [ItemCarritoInline]


class DetallePedidoInline(admin.TabularInline):
    model = DetallePedido
    extra = 0
    readonly_fields = (
        "juego",
        "titulo",
        "tipo_producto",
        "precio_unitario",
        "descuento_porcentaje",
        "cantidad",
        "subtotal",
    )


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "usuario",
        "tipo_entrega",
        "estado",
        "total_items",
        "total",
        "creado_en",
    )
    list_filter = ("tipo_entrega", "estado", "creado_en")
    search_fields = ("usuario__username", "correo_entrega", "direccion_envio", "ciudad_envio")
    readonly_fields = ("creado_en",)
    inlines = [DetallePedidoInline]