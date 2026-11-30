from django.contrib import admin

from .models import Categoria, HistorialProducto, Juego, Plataforma, Resena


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


class HistorialProductoInline(admin.TabularInline):
    model = HistorialProducto
    extra = 0
    can_delete = False
    readonly_fields = (
        "creado_en",
        "tipo_movimiento",
        "usuario",
        "stock_anterior",
        "stock_nuevo",
        "precio_anterior",
        "precio_nuevo",
        "descuento_anterior",
        "descuento_nuevo",
        "motivo",
    )

    def has_add_permission(self, request, obj=None):
        return False


class ResenaInline(admin.TabularInline):
    model = Resena
    extra = 0
    readonly_fields = ("usuario", "calificacion", "comentario", "creado_en")


@admin.register(Juego)
class JuegoAdmin(admin.ModelAdmin):
    list_display = (
        "titulo",
        "tipo_producto",
        "precio",
        "descuento_porcentaje",
        "precio_final",
        "stock",
        "marca",
        "garantia_meses",
        "categoria",
        "activo",
    )
    list_filter = ("tipo_producto", "activo", "categoria", "plataformas")
    search_fields = ("titulo", "marca", "descripcion")
    prepopulated_fields = {"slug": ("titulo",)}
    filter_horizontal = ("plataformas",)
    inlines = [ResenaInline, HistorialProductoInline]
    fieldsets = (
        (
            "Información general",
            {
                "fields": (
                    "titulo",
                    "slug",
                    "descripcion",
                    "portada",
                    "tipo_producto",
                    "activo",
                    "fecha_lanzamiento",
                )
            },
        ),
        (
            "Precio, descuento e inventario",
            {
                "fields": (
                    "precio",
                    "descuento_porcentaje",
                    "stock",
                )
            },
        ),
        (
            "Clasificación y detalles físicos",
            {
                "fields": (
                    "categoria",
                    "plataformas",
                    "marca",
                    "garantia_meses",
                )
            },
        ),
    )

    def save_model(self, request, obj, form, change):
        if not change:
            super().save_model(request, obj, form, change)
            HistorialProducto.objects.create(
                juego=obj,
                usuario=request.user,
                tipo_movimiento=HistorialProducto.TipoMovimiento.CREACION,
                stock_anterior=0,
                stock_nuevo=obj.stock,
                precio_anterior=obj.precio,
                precio_nuevo=obj.precio,
                descuento_anterior=0,
                descuento_nuevo=obj.descuento_porcentaje,
                motivo="Creación inicial del producto desde el panel Admin.",
            )
            return

        anterior = Juego.objects.get(pk=obj.pk)
        super().save_model(request, obj, form, change)

        cambios = []
        if anterior.stock != obj.stock:
            cambios.append(f"Stock: {anterior.stock} -> {obj.stock}")
        if anterior.precio != obj.precio:
            cambios.append(f"Precio: ${anterior.precio} -> ${obj.precio}")
        if anterior.descuento_porcentaje != obj.descuento_porcentaje:
            cambios.append(
                f"Descuento: {anterior.descuento_porcentaje}% -> {obj.descuento_porcentaje}%"
            )

        if cambios:
            HistorialProducto.objects.create(
                juego=obj,
                usuario=request.user,
                tipo_movimiento=HistorialProducto.TipoMovimiento.EDICION_ADMIN,
                stock_anterior=anterior.stock,
                stock_nuevo=obj.stock,
                precio_anterior=anterior.precio,
                precio_nuevo=obj.precio,
                descuento_anterior=anterior.descuento_porcentaje,
                descuento_nuevo=obj.descuento_porcentaje,
                motivo=" | ".join(cambios),
            )


@admin.register(Resena)
class ResenaAdmin(admin.ModelAdmin):
    list_display = ("juego", "usuario", "calificacion", "comentario", "actualizado_en")
    list_filter = ("calificacion", "creado_en")
    search_fields = ("juego__titulo", "usuario__username", "comentario")


@admin.register(HistorialProducto)
class HistorialProductoAdmin(admin.ModelAdmin):
    list_display = (
        "creado_en",
        "juego",
        "tipo_movimiento",
        "usuario",
        "stock_anterior",
        "stock_nuevo",
        "precio_anterior",
        "precio_nuevo",
        "descuento_anterior",
        "descuento_nuevo",
        "motivo",
    )
    list_filter = ("tipo_movimiento", "creado_en", "juego")
    search_fields = ("juego__titulo", "usuario__username", "motivo")
    readonly_fields = (
        "juego",
        "usuario",
        "tipo_movimiento",
        "stock_anterior",
        "stock_nuevo",
        "precio_anterior",
        "precio_nuevo",
        "descuento_anterior",
        "descuento_nuevo",
        "motivo",
        "creado_en",
    )

    def has_add_permission(self, request):
        return False