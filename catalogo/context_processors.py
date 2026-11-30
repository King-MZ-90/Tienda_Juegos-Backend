from .models import Categoria, Juego, Plataforma


def navegacion_catalogo(request):
    marcas = list(
        Juego.objects.filter(
            activo=True,
            tipo_producto=Juego.TipoProducto.FISICO,
        )
        .exclude(marca="")
        .values_list("marca", flat=True)
        .distinct()
        .order_by("marca")
    )

    return {
        "nav_categorias": Categoria.objects.order_by("nombre"),
        "nav_plataformas": Plataforma.objects.order_by("nombre"),
        "nav_marcas": marcas,
    }