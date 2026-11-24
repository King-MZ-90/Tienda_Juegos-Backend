from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from catalogo.models import Juego

from .models import Carrito, ItemCarrito


def _redirigir_a_origen(request):
    referer = request.META.get("HTTP_REFERER")
    if referer and url_has_allowed_host_and_scheme(
        url=referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(referer)
    return redirect("catalogo:lista_juegos")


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

    if juego.stock <= 0:
        messages.warning(request, f"{juego.titulo} no tiene stock disponible.")
        return _redirigir_a_origen(request)

    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    _, creado = ItemCarrito.objects.get_or_create(
        carrito=carrito,
        juego=juego,
        defaults={"cantidad": 1},
    )

    if creado:
        messages.success(request, f"Se agregó {juego.titulo} al carrito.")
    else:
        messages.info(request, f"{juego.titulo} ya está en tu carrito (1 copia por persona).")

    return _redirigir_a_origen(request)


@login_required
@require_POST
def eliminar_item(request, item_id):
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    item = get_object_or_404(ItemCarrito, id=item_id, carrito=carrito)
    titulo = item.juego.titulo
    item.delete()

    messages.info(request, f"Se quitó {titulo} del carrito.")
    return redirect("carrito:ver_carrito")


@login_required
@require_POST
def procesar_pago(request):
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    items = list(carrito.items.select_related("juego"))

    if not items:
        messages.info(request, "Tu carrito está vacío.")
        return redirect("carrito:ver_carrito")

    with transaction.atomic():
        juego_ids = [item.juego_id for item in items]
        juegos_bloqueados = {
            juego.id: juego
            for juego in Juego.objects.select_for_update().filter(id__in=juego_ids)
        }

        no_disponibles = []
        for item in items:
            juego = juegos_bloqueados.get(item.juego_id)
            if not juego or not juego.activo or juego.stock < item.cantidad:
                no_disponibles.append(item.juego.titulo)

        if no_disponibles:
            juegos_str = ", ".join(no_disponibles)
            messages.warning(
                request,
                f"No se pudo procesar el pago porque ya no hay stock o disponibilidad para: {juegos_str}.",
            )
            return redirect("carrito:ver_carrito")

        for item in items:
            juego = juegos_bloqueados[item.juego_id]
            juego.stock = F("stock") - item.cantidad
            juego.save(update_fields=["stock"])

        carrito.items.all().delete()

    messages.success(request, "¡Compra realizada con éxito!")
    return redirect("catalogo:lista_juegos")