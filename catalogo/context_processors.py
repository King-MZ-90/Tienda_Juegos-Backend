from .models import Categoria, Plataforma


def navegacion_catalogo(request):
    return {
        "nav_categorias": Categoria.objects.all(),
        "nav_plataformas": Plataforma.objects.all(),
    }