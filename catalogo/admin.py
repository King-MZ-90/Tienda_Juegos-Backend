from django.contrib import admin

from .models import (
    Categoria,
    Herramienta,
    HistorialProducto,
    Juego,
    Plataforma,
    Resena,
    Videojuego,
)


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "slug")
    prepopulated_fields = {"slug": ("nombre",)}
    search_fields = ("nombre",)


@admin.register(Plataforma)
class PlataformaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "slug")
    prepopulated_fields = {"slug": ("nombre",)}
    search_fields = ("nombre",)


class BaseProductoAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("titulo",)}
    list_editable = ("precio", "descuento_porcentaje", "stock", "activo")
    ordering = ("-creado_en",)

    @admin.display(description="Precio final")
    def precio_final_display(self, obj):
        return f"${obj.precio_final}"

    def save_model(self, request, obj, form, change):
        if not change:
            super().save_model(request, obj, form, change)
            HistorialProducto.objects.create(
                juego=obj,
                titulo_producto=obj.titulo,
                usuario=request.user if request.user.is_authenticated else None,
                tipo_movimiento=HistorialProducto.TipoMovimiento.CREACION,
                cantidad_cambio=obj.stock,
                stock_anterior=0,
                stock_nuevo=obj.stock,
                precio_anterior=None,
                precio_nuevo=obj.precio,
                motivo="Producto creado desde el panel de administración.",
            )
            return

        anterior = Juego.objects.get(pk=obj.pk)
        super().save_model(request, obj, form, change)

        if anterior.stock != obj.stock:
            diff = obj.stock - anterior.stock
            tipo_mov = (
                HistorialProducto.TipoMovimiento.ENTRADA
                if diff > 0
                else HistorialProducto.TipoMovimiento.AJUSTE
            )
            HistorialProducto.objects.create(
                juego=obj,
                titulo_producto=obj.titulo,
                usuario=request.user if request.user.is_authenticated else None,
                tipo_movimiento=tipo_mov,
                cantidad_cambio=diff,
                stock_anterior=anterior.stock,
                stock_nuevo=obj.stock,
                precio_anterior=anterior.precio,
                precio_nuevo=obj.precio,
                motivo="Actualización de stock en el panel de administración.",
            )

        if anterior.precio != obj.precio:
            HistorialProducto.objects.create(
                juego=obj,
                titulo_producto=obj.titulo,
                usuario=request.user if request.user.is_authenticated else None,
                tipo_movimiento=HistorialProducto.TipoMovimiento.CAMBIO_PRECIO,
                cantidad_cambio=0,
                stock_anterior=obj.stock,
                stock_nuevo=obj.stock,
                precio_anterior=anterior.precio,
                precio_nuevo=obj.precio,
                motivo=f"Precio actualizado de ${anterior.precio} a ${obj.precio}.",
            )

    def delete_model(self, request, obj):
        HistorialProducto.objects.create(
            juego=None,
            titulo_producto=obj.titulo,
            usuario=request.user if request.user.is_authenticated else None,
            tipo_movimiento=HistorialProducto.TipoMovimiento.AJUSTE,
            cantidad_cambio=-obj.stock,
            stock_anterior=obj.stock,
            stock_nuevo=0,
            precio_anterior=obj.precio,
            precio_nuevo=None,
            motivo="Producto eliminado desde el panel de administración.",
        )
        super().delete_model(request, obj)


@admin.register(Videojuego)
class VideojuegoAdmin(BaseProductoAdmin):
    list_display = (
        "titulo",
        "precio",
        "descuento_porcentaje",
        "precio_final_display",
        "stock",
        "categoria",
        "activo",
    )
    list_filter = ("activo", "categoria", "plataformas")
    search_fields = ("titulo", "descripcion")
    filter_horizontal = ("plataformas",)
    exclude = ("tipo_producto", "marca", "garantia_meses")

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            tipo_producto=Juego.TipoProducto.DIGITAL
        )

    def save_model(self, request, obj, form, change):
        obj.tipo_producto = Juego.TipoProducto.DIGITAL
        super().save_model(request, obj, form, change)


@admin.register(Herramienta)
class HerramientaAdmin(BaseProductoAdmin):
    list_display = (
        "titulo",
        "precio",
        "descuento_porcentaje",
        "precio_final_display",
        "stock",
        "marca",
        "garantia_meses",
        "activo",
    )
    list_filter = ("activo", "marca", "garantia_meses")
    search_fields = ("titulo", "descripcion", "marca")
    exclude = ("tipo_producto", "categoria", "plataformas", "fecha_lanzamiento")

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            tipo_producto=Juego.TipoProducto.FISICO
        )

    def save_model(self, request, obj, form, change):
        obj.tipo_producto = Juego.TipoProducto.FISICO
        super().save_model(request, obj, form, change)


@admin.register(Juego)
class JuegoAdmin(BaseProductoAdmin):
    list_display = (
        "titulo",
        "tipo_producto",
        "precio",
        "descuento_porcentaje",
        "precio_final_display",
        "stock",
        "marca",
        "garantia_meses",
        "categoria",
        "activo",
    )
    list_filter = ("tipo_producto", "activo", "categoria", "plataformas", "marca")
    search_fields = ("titulo", "descripcion", "marca")
    filter_horizontal = ("plataformas",)


@admin.register(Resena)
class ResenaAdmin(admin.ModelAdmin):
    list_display = ("juego", "usuario", "calificacion", "actualizado_en")
    list_filter = ("calificacion", "actualizado_en")
    search_fields = ("juego__titulo", "usuario__username", "comentario")
    readonly_fields = ("creado_en", "actualizado_en")


@admin.register(HistorialProducto)
class HistorialProductoAdmin(admin.ModelAdmin):
    list_display = (
        "creado_en",
        "titulo_producto",
        "tipo_movimiento",
        "cantidad_cambio",
        "stock_anterior",
        "stock_nuevo",
        "precio_anterior",
        "precio_nuevo",
        "usuario",
    )
    list_filter = ("tipo_movimiento", "creado_en")
    search_fields = ("titulo_producto", "motivo", "usuario__username")
    readonly_fields = (
        "juego",
        "titulo_producto",
        "usuario",
        "tipo_movimiento",
        "cantidad_cambio",
        "stock_anterior",
        "stock_nuevo",
        "precio_anterior",
        "precio_nuevo",
        "motivo",
        "creado_en",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False