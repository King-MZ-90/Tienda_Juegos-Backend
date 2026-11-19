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
    list_display = ("titulo", "categoria", "precio", "stock", "activo")
    list_filter = ("activo", "categoria", "plataformas")
    prepopulated_fields = {"slug": ("titulo",)}
    filter_horizontal = ("plataformas",)
    search_fields = ("titulo", "descripcion")