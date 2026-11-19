from django.contrib import admin

from .models import Perfil

@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("usuario", "gamertag", "telefono", "fecha_creacion")
    search_fields = ("usuario__username", "usuario__email", "gamertag")