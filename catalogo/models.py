from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core.exceptions import ValidationError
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
        verbose_name = "Plataforma"
        verbose_name_plural = "Plataformas"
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

    titulo = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    tipo_producto = models.CharField(
        max_length=20,
        choices=TipoProducto.choices,
        default=TipoProducto.DIGITAL,
        verbose_name="Tipo de producto",
    )
    descripcion = models.TextField(blank=True)
    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    descuento_porcentaje = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name="Descuento (%)",
        help_text="Porcentaje de descuento entre 0 y 100.",
    )
    stock = models.PositiveIntegerField(default=0)
    marca = models.CharField(
        max_length=100,
        blank=True,
        help_text="Opcional para herramientas físicas.",
    )
    garantia_meses = models.PositiveIntegerField(
        default=0,
        help_text="Meses de garantía (para productos físicos).",
    )
    fecha_lanzamiento = models.DateField(null=True, blank=True)
    portada = models.ImageField(upload_to="portadas/", null=True, blank=True)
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
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Producto (Todos)"
        verbose_name_plural = "Productos (Todos)"
        ordering = ["-creado_en"]

    @property
    def tiene_descuento(self) -> bool:
        return (self.descuento_porcentaje or 0) > 0

    @property
    def precio_final(self) -> Decimal:
        precio_base = Decimal(self.precio or 0)
        descuento = Decimal(self.descuento_porcentaje or 0)
        if descuento <= 0:
            return precio_base.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        factor = (Decimal("100") - descuento) / Decimal("100")
        return (precio_base * factor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @property
    def promedio_calificacion(self) -> float:
        resenas = list(self.resenas.all())
        if not resenas:
            return 0.0
        total = sum(r.calificacion for r in resenas)
        return round(total / len(resenas), 1)

    @property
    def total_resenas(self) -> int:
        return self.resenas.count()

    def clean(self):
        super().clean()
        if self.precio is not None and self.precio < 0:
            raise ValidationError({"precio": "El precio no puede ser negativo."})
        if self.descuento_porcentaje is not None and not (0 <= self.descuento_porcentaje <= 100):
            raise ValidationError(
                {"descuento_porcentaje": "El descuento debe estar entre 0 y 100%."}
            )

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.titulo) or "producto"
            slug = base_slug
            contador = 1
            while Juego.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{contador}"
                contador += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.titulo} ({self.get_tipo_producto_display()})"


class Videojuego(Juego):
    class Meta:
        proxy = True
        verbose_name = "Videojuego (Digital)"
        verbose_name_plural = "Videojuegos (Digitales)"


class Herramienta(Juego):
    class Meta:
        proxy = True
        verbose_name = "Herramienta (Física)"
        verbose_name_plural = "Herramientas (Físicas)"


class Resena(models.Model):
    juego = models.ForeignKey(
        Juego,
        on_delete=models.CASCADE,
        related_name="resenas",
        verbose_name="Producto",
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="resenas_productos",
        verbose_name="Usuario",
    )
    calificacion = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        verbose_name="Calificación (1 a 5)",
    )
    comentario = models.TextField(
        max_length=1000,
        verbose_name="Comentario",
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Reseña"
        verbose_name_plural = "Reseñas"
        ordering = ["-actualizado_en"]
        constraints = [
            models.UniqueConstraint(
                fields=["juego", "usuario"],
                name="unique_resena_usuario_por_juego",
            )
        ]

    def __str__(self):
        return f"{self.juego.titulo} - {self.usuario} ({self.calificacion}★)"


class HistorialProducto(models.Model):
    class TipoMovimiento(models.TextChoices):
        CREACION = "creacion", "Creación"
        ENTRADA = "entrada", "Entrada / Reposición"
        VENTA = "venta", "Venta"
        AJUSTE = "ajuste", "Ajuste manual"
        CAMBIO_PRECIO = "cambio_precio", "Cambio de precio"

    juego = models.ForeignKey(
        Juego,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="historial",
    )
    titulo_producto = models.CharField(max_length=200, default="")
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
        default=TipoMovimiento.AJUSTE,
    )
    cantidad_cambio = models.IntegerField(default=0)
    stock_anterior = models.PositiveIntegerField(default=0)
    stock_nuevo = models.PositiveIntegerField(default=0)
    precio_anterior = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    precio_nuevo = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    motivo = models.CharField(max_length=255, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Historial de producto"
        verbose_name_plural = "Historial de productos"
        ordering = ["-creado_en"]

    def __str__(self):
        return f"{self.titulo_producto} - {self.get_tipo_movimiento_display()} ({self.creado_en:%Y-%m-%d %H:%M})"