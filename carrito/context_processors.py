from .models import Carrito


def contador_carrito(request):
    if not request.user.is_authenticated:
        return {"carrito_total_items": 0}

    carrito = Carrito.objects.filter(usuario=request.user).prefetch_related("items").first()
    if not carrito:
        return {"carrito_total_items": 0}

    return {"carrito_total_items": sum(item.cantidad for item in carrito.items.all())}