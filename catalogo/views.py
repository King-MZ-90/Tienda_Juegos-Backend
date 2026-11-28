from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Categoria, Juego, Plataforma


def _filtrar_productos(request, queryset):
    q = request.GET.get("q", "").strip()
    categoria_slug = request.GET.get("categoria", "").strip()
    plataforma_slug = request.GET.get("plataforma", "").strip()

    if q:
        queryset = queryset.filter(
            Q(titulo__icontains=q)
            | Q(descripcion__icontains=q)
            | Q(marca__icontains=q)
        )
    if categoria_slug:
        queryset = queryset.filter(categoria__slug=categoria_slug)
    if plataforma_slug:
        queryset = queryset.filter(plataformas__slug=plataforma_slug)

    contexto = {
        "juegos": queryset.distinct(),
        "categorias": Categoria.objects.all(),
        "plataformas": Plataforma.objects.all(),
        "q": q,
        "categoria_activa": categoria_slug,
        "plataforma_activa": plataforma_slug,
    }
    return contexto


def lista_juegos(request):
    productos = (
        Juego.objects.filter(
            activo=True,
            tipo_producto=Juego.TipoProducto.DIGITAL,
        )
        .select_related("categoria")
        .prefetch_related("plataformas")
    )
    contexto = _filtrar_productos(request, productos)
    contexto.update(
        {
            "seccion_actual": "juegos",
            "titulo_seccion": "Catálogo de Videojuegos (Entrega Digital)",
        }
    )
    return render(request, "catalogo/lista_juegos.html", contexto)


def lista_herramientas(request):
    herramientas = (
        Juego.objects.filter(
            activo=True,
            tipo_producto=Juego.TipoProducto.FISICO,
        )
        .select_related("categoria")
        .prefetch_related("plataformas")
    )
    contexto = _filtrar_productos(request, herramientas)
    contexto.update(
        {
            "seccion_actual": "herramientas",
            "titulo_seccion": "Herramientas (Retiro Presencial o Envío)",
        }
    )
    return render(request, "catalogo/lista_juegos.html", contexto)


def detalle_juego(request, slug):
    juego = get_object_or_404(
        Juego.objects.select_related("categoria").prefetch_related("plataformas"),
        activo=True,
        slug=slug,
    )
    return render(request, "catalogo/detalle_juego.html", {"juego": juego})