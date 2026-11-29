from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify


class Categoria(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        ordering = ["nombre"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nombre)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class Plataforma(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)

    class Meta:
        ordering = ["nombre"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nombre)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class Juego(models.Model):
    class TipoProducto(models.TextChoices):
        DIGITAL = "digital", "Digital (Videojuego)"
        FISICO = "fisico", "Físico (Herramienta)"

    titulo = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170, unique=True, blank=True)
    descripcion = models.TextField(blank=True)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    descuento_porcentaje = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(90)],
        help_text="Porcentaje de descuento (0 a 90). 0 = sin descuento.",
    )
    stock = models.PositiveIntegerField(default=0)
    portada = models.ImageField(upload_to="portadas/", blank=True, null=True)
    tipo_producto = models.CharField(
        max_length=10,
        choices=TipoProducto.choices,
        default=TipoProducto.DIGITAL,
    )
    marca = models.CharField(max_length=100, blank=True)
    garantia_meses = models.PositiveIntegerField(default=0)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="juegos",
    )
    plataformas = models.ManyToManyField(
        Plataforma,
        blank=True,
        related_name="juegos",
    )
    activo = models.BooleanField(default=True)
    fecha_lanzamiento = models.DateField(blank=True, null=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado_en"]

    @property
    def tiene_descuento(self):
        return bool(self.descuento_porcentaje and self.descuento_porcentaje > 0)

    @property
    def precio_final(self):
        precio_base = Decimal(str(self.precio))
        if not self.tiene_descuento:
            return precio_base.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        factor = (Decimal("100") - Decimal(str(self.descuento_porcentaje))) / Decimal("100")
        return (precio_base * factor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.titulo)
            slug = base_slug
            contador = 1
            while Juego.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{contador}"
                contador += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.titulo


class HistorialProducto(models.Model):
    class TipoMovimiento(models.TextChoices):
        CREACION = "creacion", "Creación de producto"
        EDICION_ADMIN = "edicion_admin", "Edición desde Admin"
        VENTA = "venta", "Venta / Checkout"
        AJUSTE = "ajuste", "Ajuste de inventario"

    juego = models.ForeignKey(
        Juego,
        on_delete=models.CASCADE,
        related_name="historial",
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movimientos_productos",
    )
    tipo_movimiento = models.CharField(
        max_length=20,
        choices=TipoMovimiento.choices,
        default=TipoMovimiento.EDICION_ADMIN,
    )
    stock_anterior = models.PositiveIntegerField()
    stock_nuevo = models.PositiveIntegerField()
    precio_anterior = models.DecimalField(max_digits=10, decimal_places=2)
    precio_nuevo = models.DecimalField(max_digits=10, decimal_places=2)
    descuento_anterior = models.PositiveSmallIntegerField(default=0)
    descuento_nuevo = models.PositiveSmallIntegerField(default=0)
    motivo = models.CharField(max_length=255, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Historial de producto"
        verbose_name_plural = "Historial de productos"
        ordering = ["-creado_en"]

    def __str__(self):
        return f"{self.juego.titulo} - {self.get_tipo_movimiento_display()} ({self.creado_en:%d/%m/%Y %H:%M})"