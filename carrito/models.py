from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import models

from catalogo.models import Juego


class Carrito(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="carrito",
    )
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Carrito"
        verbose_name_plural = "Carritos"

    def __str__(self):
        return f"Carrito de {self.usuario.username}"

    @property
    def total_items(self):
        return sum(item.cantidad for item in self.items.all())

    @property
    def total_precio(self):
        total = sum((item.subtotal for item in self.items.all()), Decimal("0.00"))
        return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class ItemCarrito(models.Model):
    carrito = models.ForeignKey(
        Carrito,
        on_delete=models.CASCADE,
        related_name="items",
    )
    juego = models.ForeignKey(
        Juego,
        on_delete=models.CASCADE,
        related_name="items_carrito",
    )
    cantidad = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Ítem de carrito"
        verbose_name_plural = "Ítems de carrito"
        constraints = [
            models.UniqueConstraint(
                fields=["carrito", "juego"],
                name="unique_juego_por_carrito",
            )
        ]

    def __str__(self):
        return f"{self.cantidad} x {self.juego.titulo}"

    @property
    def precio_unitario(self):
        return self.juego.precio_final

    @property
    def subtotal(self):
        return (self.juego.precio_final * self.cantidad).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )


class Pedido(models.Model):
    class TipoEntrega(models.TextChoices):
        DIGITAL = "digital", "Entrega Digital"
        RETIRO = "retiro", "Retiro en Tienda"
        ENVIO = "envio", "Envío a Domicilio"

    class EstadoPedido(models.TextChoices):
        COMPLETADO = "completado", "Completado"
        PENDIENTE = "pendiente", "Pendiente"
        CANCELADO = "cancelado", "Cancelado"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pedidos",
    )
    tipo_entrega = models.CharField(
        max_length=15,
        choices=TipoEntrega.choices,
        default=TipoEntrega.DIGITAL,
    )
    estado = models.CharField(
        max_length=15,
        choices=EstadoPedido.choices,
        default=EstadoPedido.COMPLETADO,
    )
    correo_entrega = models.EmailField(blank=True)
    direccion_envio = models.CharField(max_length=255, blank=True)
    ciudad_envio = models.CharField(max_length=100, blank=True)
    sucursal_retiro = models.CharField(max_length=120, blank=True)
    notas = models.CharField(max_length=255, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"
        ordering = ["-creado_en"]

    def __str__(self):
        return f"Pedido #{self.id} - {self.usuario.username} ({self.get_tipo_entrega_display()})"

    @property
    def total_items(self):
        return sum(detalle.cantidad for detalle in self.detalles.all())


class DetallePedido(models.Model):
    pedido = models.ForeignKey(
        Pedido,
        on_delete=models.CASCADE,
        related_name="detalles",
    )
    juego = models.ForeignKey(
        Juego,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="detalles_pedido",
    )
    titulo = models.CharField(max_length=150)
    tipo_producto = models.CharField(
        max_length=10,
        choices=Juego.TipoProducto.choices,
        default=Juego.TipoProducto.DIGITAL,
    )
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    descuento_porcentaje = models.PositiveSmallIntegerField(default=0)
    cantidad = models.PositiveIntegerField(default=1)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "Detalle de pedido"
        verbose_name_plural = "Detalles de pedido"

    def __str__(self):
        return f"{self.cantidad} x {self.titulo} (Pedido #{self.pedido_id})"