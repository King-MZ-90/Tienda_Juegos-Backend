from django.shortcuts import get_object_or_404, render
from .models import Categoria, Juego, Plataforma

def lista_juegos(request):
    juegos = Juego.objects.filter(activo=True).select_related("categoria").prefetch_related("plataformas")
    categorias = Categoria.objects.all()
    plataformas = Plataforma.objects.all()
    return render(
        request,
        "catalogo/lista_juegos.html",
        {
            "juegos": juegos,
            "categorias": categorias,
            "plataformas": plataformas,
        },
    )


def detalle_juego(request, slug):
    juego = get_object_or_404(
        Juego.objects.filter(activo=True).select_related("categoria").prefetch_related("plataformas"),
        slug=slug,
    )
    return render(request, "catalogo/detalle_juego.html", {"juego": juego})