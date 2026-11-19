from django.contrib.auth.decorators import login_required
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect,render
from django.views.decorators.http import require_POST

from catalogo.models import Juego

from .models import Carrito, ItemCarrito


@login_required
def ver_carrito(request):
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    items = carrito.items.select_related("juego")
    return render(
        request,
        "carrito/detalle_carrito.html",
        {"carrito": carrito, "items": items},
    )


@login_required
@require_POST
def agregar_al_carrito(request, juego_id):
    juego = get_object_or_404(Juego, id=juego_id, activo=True)
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)

    item, creado = ItemCarrito.objects.get_or_create(
        carrito=carrito,
        juego=juego,
        defaults={"cantidad": 1},
    )
    if not creado:
        ItemCarrito.objects.filter(pk=item.pk).update(cantidad=F("cantidad") + 1)

    return redirect("carrito:ver_carrito")