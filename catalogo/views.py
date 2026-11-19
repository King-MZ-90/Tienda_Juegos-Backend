from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Categoria, Juego, Plataforma


def lista_juegos(request):
    q = request.GET.get("q", "").strip()
    categoria_slug = request.GET.get("categoria", "").strip()
    plataforma_slug = request.GET.get("plataforma", "").strip()

    juegos = Juego.objects.filter(activo=True).select_related("categoria").prefetch_related("plataformas")

    if q:
        juegos = juegos.filter(Q(titulo__icontains=q) | Q(descripcion__icontains=q))
    if categoria_slug:
        juegos = juegos.filter(categoria__slug=categoria_slug)
    if plataforma_slug:
        juegos = juegos.filter(plataformas__slug=plataforma_slug)

    contexto = {
        "juegos": juegos.distinct(),
        "categorias": Categoria.objects.all(),
        "plataformas": Plataforma.objects.all(),
        "q": q,
        "categoria_activa": categoria_slug,
        "plataforma_activa": plataforma_slug,
    }
    return render(request, "catalogo/lista_juegos.html", contexto)


def detalle_juego(request, slug):
    juego = get_object_or_404(
        Juego.objects.filter(activo=True).select_related("categoria").prefetch_related("plataformas"),
        slug=slug,
    )
    return render(request, "catalogo/detalle_juego.html", {"juego": juego})