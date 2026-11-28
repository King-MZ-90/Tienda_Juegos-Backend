from decimal import Decimal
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
        return total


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
        return self.juego.precio_final * self.cantidad