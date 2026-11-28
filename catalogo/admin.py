from django.contrib import admin

from .models import Categoria, Juego, Plataforma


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