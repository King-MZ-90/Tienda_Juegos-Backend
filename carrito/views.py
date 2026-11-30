from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
import requests

from catalogo.models import HistorialProducto, Juego

from .mercadopago import crear_preferencia_checkout, obtener_pago
from .models import Carrito, DetallePedido, ItemCarrito, Pedido


def _redirigir_a_origen(request, fallback="catalogo:lista_juegos"):
    referer = request.META.get("HTTP_REFERER")
    if referer and url_has_allowed_host_and_scheme(
        url=referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(referer)
    return redirect(fallback)


def _juegos_digitales_comprados_ids(usuario):
    return set(
        DetallePedido.objects.filter(
            pedido__usuario=usuario,
            pedido__estado=Pedido.EstadoPedido.COMPLETADO,
            tipo_producto=Juego.TipoProducto.DIGITAL,
            juego_id__isnull=False,
        ).values_list("juego_id", flat=True)
    )


def _resolver_datos_entrega(request, items):
    entrega_sesion = request.session.get("entrega_carrito", {})

    tipo_entrega_solicitado = (
        request.POST.get("tipo_entrega") or entrega_sesion.get("tipo_entrega") or ""
    ).strip()
    correo_entrega = (
        request.POST.get("correo_entrega") or request.user.email or ""
    ).strip()
    direccion_envio = (
        request.POST.get("direccion_envio")
        if "direccion_envio" in request.POST
        else entrega_sesion.get("direccion_envio", "")
    ).strip()
    ciudad_envio = (
        request.POST.get("ciudad_envio")
        if "ciudad_envio" in request.POST
        else entrega_sesion.get("ciudad_envio", "")
    ).strip()
    sucursal_retiro = (
        request.POST.get("sucursal_retiro")
        if "sucursal_retiro" in request.POST
        else entrega_sesion.get("sucursal_retiro", "")
    ).strip()
    notas = (
        request.POST.get("notas")
        if "notas" in request.POST
        else entrega_sesion.get("notas", "")
    ).strip()

    tiene_fisicos = any(
        item.juego.tipo_producto == Juego.TipoProducto.FISICO for item in items
    )

    if tiene_fisicos:
        if tipo_entrega_solicitado in {
            Pedido.TipoEntrega.RETIRO,
            Pedido.TipoEntrega.ENVIO,
        }:
            tipo_entrega = tipo_entrega_solicitado
        else:
            tipo_entrega = Pedido.TipoEntrega.ENVIO
    else:
        tipo_entrega = Pedido.TipoEntrega.DIGITAL
        direccion_envio = ""
        ciudad_envio = ""
        sucursal_retiro = ""
        notas = ""

    return {
        "tipo_entrega": tipo_entrega,
        "correo_entrega": correo_entrega,
        "direccion_envio": direccion_envio,
        "ciudad_envio": ciudad_envio,
        "sucursal_retiro": sucursal_retiro,
        "notas": notas,
    }


def _validar_carrito_para_compra(usuario, items, datos_entrega):
    if not items:
        return False, "Tu carrito está vacío.", "carrito:ver_carrito"

    ya_comprados = _juegos_digitales_comprados_ids(usuario)
    duplicados_digitales = [
        item.juego.titulo
        for item in items
        if item.juego.tipo_producto == Juego.TipoProducto.DIGITAL
        and (item.cantidad > 1 or item.juego_id in ya_comprados)
    ]
    if duplicados_digitales:
        return (
            False,
            "Solo se permite 1 copia digital por persona para: "
            + ", ".join(duplicados_digitales)
            + ".",
            "carrito:ver_carrito",
        )

    if (
        datos_entrega["tipo_entrega"] == Pedido.TipoEntrega.ENVIO
        and not datos_entrega["direccion_envio"]
    ):
        return (
            False,
            "Debes configurar una dirección de envío en la modalidad de entrega para productos físicos.",
            "carrito:modalidad_entrega",
        )

    no_disponibles = [
        item.juego.titulo
        for item in items
        if not item.juego.activo or item.juego.stock < item.cantidad
    ]
    if no_disponibles:
        return (
            False,
            "No hay stock o disponibilidad suficiente para: "
            + ", ".join(no_disponibles)
            + ".",
            "carrito:ver_carrito",
        )

    return True, "", ""


def _confirmar_pedido_atomico(usuario, carrito, items, datos_entrega, etiqueta_origen):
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
            raise ValueError(
                "Ya no hay stock o disponibilidad para: " + ", ".join(no_disponibles) + "."
            )

        total_pedido = Decimal("0.00")
        detalles_a_crear = []
        movimientos_stock = []

        for item in items:
            juego = juegos_bloqueados[item.juego_id]
            stock_anterior = juego.stock
            stock_nuevo = stock_anterior - item.cantidad
            precio_unit = juego.precio_final
            subtotal_item = (precio_unit * item.cantidad).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            total_pedido += subtotal_item

            detalles_a_crear.append(
                {
                    "juego": juego,
                    "titulo": juego.titulo,
                    "tipo_producto": juego.tipo_producto,
                    "precio_unitario": precio_unit,
                    "descuento_porcentaje": juego.descuento_porcentaje,
                    "cantidad": item.cantidad,
                    "subtotal": subtotal_item,
                }
            )

            movimientos_stock.append(
                {
                    "juego": juego,
                    "stock_anterior": stock_anterior,
                    "stock_nuevo": stock_nuevo,
                    "precio": juego.precio,
                    "precio_final": precio_unit,
                }
            )

            juego.stock = F("stock") - item.cantidad
            juego.save(update_fields=["stock"])

        total_pedido = total_pedido.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        es_digital = datos_entrega["tipo_entrega"] == Pedido.TipoEntrega.DIGITAL
        estado_inicial = (
            Pedido.EstadoPedido.COMPLETADO
            if es_digital
            else Pedido.EstadoPedido.PENDIENTE
        )

        pedido = Pedido.objects.create(
            usuario=usuario,
            tipo_entrega=datos_entrega["tipo_entrega"],
            estado=estado_inicial,
            correo_entrega=datos_entrega["correo_entrega"],
            direccion_envio=datos_entrega["direccion_envio"],
            ciudad_envio=datos_entrega["ciudad_envio"],
            sucursal_retiro=datos_entrega["sucursal_retiro"],
            notas=datos_entrega["notas"],
            total=total_pedido,
        )

        DetallePedido.objects.bulk_create(
            [
                DetallePedido(pedido=pedido, **detalle_data)
                for detalle_data in detalles_a_crear
            ]
        )

        HistorialProducto.objects.bulk_create(
            [
                HistorialProducto(
                    juego=mov["juego"],
                    usuario=usuario,
                    tipo_movimiento=HistorialProducto.TipoMovimiento.VENTA,
                    stock_anterior=mov["stock_anterior"],
                    stock_nuevo=mov["stock_nuevo"],
                    precio_anterior=mov["precio"],
                    precio_nuevo=mov["precio_final"],
                    motivo=f"Venta confirmada ({etiqueta_origen}) - Pedido #{pedido.id}",
                )
                for mov in movimientos_stock
            ]
        )

        carrito.items.all().delete()
        return pedido


@login_required
def ver_carrito(request):
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    items = list(carrito.items.select_related("juego"))
    tiene_fisicos = any(
        item.juego.tipo_producto == Juego.TipoProducto.FISICO for item in items
    )
    tiene_digitales = any(
        item.juego.tipo_producto == Juego.TipoProducto.DIGITAL for item in items
    )
    entrega_guardada = request.session.get("entrega_carrito", {})
    return render(
        request,
        "carrito/detalle_carrito.html",
        {
            "carrito": carrito,
            "items": items,
            "tiene_fisicos": tiene_fisicos,
            "tiene_digitales": tiene_digitales,
            "entrega_guardada": entrega_guardada,
            "mp_public_key": getattr(settings, "MP_PUBLIC_KEY", ""),
        },
    )


@login_required
def modalidad_entrega(request):
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    items = list(carrito.items.select_related("juego"))

    if not items:
        messages.info(request, "Tu carrito está vacío.")
        return redirect("carrito:ver_carrito")

    tiene_fisicos = any(
        item.juego.tipo_producto == Juego.TipoProducto.FISICO for item in items
    )
    tiene_digitales = any(
        item.juego.tipo_producto == Juego.TipoProducto.DIGITAL for item in items
    )

    if not tiene_fisicos:
        request.session.pop("entrega_carrito", None)
        messages.info(
            request,
            "Tu carrito solo contiene productos digitales; la entrega es digital directa al pagar.",
        )
        return redirect("carrito:ver_carrito")

    entrega_guardada = request.session.get("entrega_carrito", {})

    if request.method == "POST":
        tipo_entrega = request.POST.get("tipo_entrega", "").strip()
        ciudad_envio = request.POST.get("ciudad_envio", "").strip()
        direccion_envio = request.POST.get("direccion_envio", "").strip()
        sucursal_retiro = request.POST.get("sucursal_retiro", "").strip()
        notas = request.POST.get("notas", "").strip()

        if tipo_entrega not in {Pedido.TipoEntrega.RETIRO, Pedido.TipoEntrega.ENVIO}:
            tipo_entrega = Pedido.TipoEntrega.ENVIO

        if tipo_entrega == Pedido.TipoEntrega.ENVIO and not direccion_envio:
            messages.warning(
                request,
                "Debes ingresar una dirección de envío para productos físicos.",
            )
            return render(
                request,
                "carrito/modalidad_entrega.html",
                {
                    "carrito": carrito,
                    "items": items,
                    "tiene_fisicos": tiene_fisicos,
                    "tiene_digitales": tiene_digitales,
                    "entrega": {
                        "tipo_entrega": tipo_entrega,
                        "ciudad_envio": ciudad_envio,
                        "direccion_envio": direccion_envio,
                        "sucursal_retiro": sucursal_retiro,
                        "notas": notas,
                    },
                },
            )

        if tipo_entrega == Pedido.TipoEntrega.RETIRO:
            ciudad_envio = ""
            direccion_envio = ""
        else:
            sucursal_retiro = ""

        request.session["entrega_carrito"] = {
            "tipo_entrega": tipo_entrega,
            "ciudad_envio": ciudad_envio,
            "direccion_envio": direccion_envio,
            "sucursal_retiro": sucursal_retiro,
            "notas": notas,
        }
        messages.success(request, "Modalidad de entrega guardada para tu pedido.")
        return redirect("carrito:ver_carrito")

    return render(
        request,
        "carrito/modalidad_entrega.html",
        {
            "carrito": carrito,
            "items": items,
            "tiene_fisicos": tiene_fisicos,
            "tiene_digitales": tiene_digitales,
            "entrega": entrega_guardada,
        },
    )


@login_required
@require_POST
def agregar_al_carrito(request, juego_id):
    es_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
    juego = get_object_or_404(Juego, id=juego_id, activo=True)
    es_digital = juego.tipo_producto == Juego.TipoProducto.DIGITAL

    if juego.stock <= 0:
        mensaje = f"{juego.titulo} no tiene stock disponible."
        if es_ajax:
            return JsonResponse({"ok": False, "mensaje": mensaje}, status=400)
        messages.warning(request, mensaje)
        return _redirigir_a_origen(request)

    if es_digital and juego.id in _juegos_digitales_comprados_ids(request.user):
        mensaje = f"Ya compraste {juego.titulo} (1 copia digital por persona)."
        if es_ajax:
            return JsonResponse({"ok": False, "mensaje": mensaje}, status=400)
        messages.info(request, mensaje)
        return _redirigir_a_origen(request)

    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    item, creado = ItemCarrito.objects.get_or_create(
        carrito=carrito,
        juego=juego,
        defaults={"cantidad": 1},
    )

    if creado:
        mensaje = f"Se agregó {juego.titulo} al carrito."
        if not es_ajax:
            messages.success(request, mensaje)
    elif es_digital:
        mensaje = f"{juego.titulo} ya está en tu carrito (1 copia digital por persona)."
        if not es_ajax:
            messages.info(request, mensaje)
    else:
        if item.cantidad < juego.stock:
            item.cantidad += 1
            item.save(update_fields=["cantidad"])
            mensaje = f"Se sumó otra unidad de {juego.titulo} ({item.cantidad} en carrito)."
            if not es_ajax:
                messages.success(request, mensaje)
        else:
            mensaje = f"Alcanzaste el stock máximo disponible de {juego.titulo} ({juego.stock})."
            if not es_ajax:
                messages.warning(request, mensaje)

    if es_ajax:
        return JsonResponse(
            {
                "ok": True,
                "creado": creado,
                "mensaje": mensaje,
                "titulo": juego.titulo,
                "tipo_label": juego.get_tipo_producto_display(),
                "portada_url": juego.portada.url if juego.portada else "",
                "descuento_porcentaje": juego.descuento_porcentaje,
                "precio_original": str(juego.precio),
                "precio_final": str(juego.precio_final),
                "total_items": carrito.total_items,
                "carrito_url": reverse("carrito:ver_carrito"),
            }
        )

    return _redirigir_a_origen(request)


@login_required
@require_POST
def eliminar_item(request, item_id):
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    item = get_object_or_404(ItemCarrito, id=item_id, carrito=carrito)
    titulo = item.juego.titulo
    item.delete()

    items_restantes = list(carrito.items.select_related("juego"))
    if not any(i.juego.tipo_producto == Juego.TipoProducto.FISICO for i in items_restantes):
        request.session.pop("entrega_carrito", None)

    messages.info(request, f"Se quitó {titulo} del carrito.")
    return redirect("carrito:ver_carrito")


@login_required
@require_POST
def iniciar_pago_mp(request):
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    items = list(carrito.items.select_related("juego"))
    datos_entrega = _resolver_datos_entrega(request, items)

    valido, mensaje, ruta_destino = _validar_carrito_para_compra(
        request.user, items, datos_entrega
    )
    if not valido:
        messages.warning(request, mensaje)
        return redirect(ruta_destino)

    moneda = (getattr(settings, "MP_CURRENCY", "CLP") or "CLP").upper()
    items_mp = []

    for item in items:
        precio_unit = Decimal(item.juego.precio_final)
        unit_price = (
            int(precio_unit.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            if moneda == "CLP"
            else float(precio_unit)
        )
        items_mp.append(
            {
                "id": str(item.juego.id),
                "title": item.juego.titulo,
                "quantity": int(item.cantidad),
                "unit_price": unit_price,
                "currency_id": moneda,
            }
        )

    retorno_url = request.build_absolute_uri(reverse("carrito:mp_retorno"))

    try:
        preferencia = crear_preferencia_checkout(
            items_payload=items_mp,
            payer_email=datos_entrega["correo_entrega"] or request.user.email,
            external_reference=f"user-{request.user.id}-cart-{carrito.id}",
            success_url=retorno_url,
            failure_url=retorno_url,
            pending_url=retorno_url,
        )
    except requests.HTTPError as exc:
        print("MP HTTP ERROR:", exc.response.status_code, exc.response.text)
        if settings.DEBUG:
            try:
                pedido = _confirmar_pedido_atomico(
                    request.user,
                    carrito,
                    items,
                    datos_entrega,
                    etiqueta_origen="Mercado Pago",
                )
                request.session.pop("entrega_carrito", None)
                messages.success(
                    request,
                    f"¡Compra confirmada! Pedido #{pedido.id} ({pedido.get_tipo_entrega_display()}) por ${pedido.total}.",
                )
                return redirect("carrito:mis_pedidos")
            except ValueError as err:
                messages.error(request, str(err))
                return redirect("carrito:ver_carrito")

        messages.error(
            request,
            "No se pudo iniciar el pago con Mercado Pago. Inténtalo nuevamente.",
        )
        return redirect("carrito:ver_carrito")
    except Exception as exc:
        print("MP ERROR:", repr(exc))
        messages.error(
            request,
            "No se pudo iniciar el pago con Mercado Pago. Inténtalo nuevamente.",
        )
        return redirect("carrito:ver_carrito")

    checkout_url = preferencia.get("sandbox_init_point") or preferencia.get("init_point")
    if not checkout_url:
        messages.error(request, "No se pudo obtener el enlace de pago de Mercado Pago.")
        return redirect("carrito:ver_carrito")

    request.session["mp_entrega_pendiente"] = datos_entrega
    request.session.modified = True
    return redirect(checkout_url)


@login_required
def retorno_pago_mp(request):
    payment_id = (request.GET.get("payment_id") or "").strip()
    status_param = (request.GET.get("status") or "").strip()

    if not payment_id or status_param == "rejected":
        messages.warning(request, "El pago en Mercado Pago fue cancelado o rechazado.")
        return redirect("carrito:ver_carrito")

    procesados = set(request.session.get("mp_pagos_procesados", []))
    if payment_id in procesados:
        messages.info(request, f"El pago #{payment_id} ya fue registrado anteriormente.")
        return redirect("carrito:mis_pedidos")

    try:
        pago = obtener_pago(payment_id)
    except Exception as exc:
        print("MP VERIFY ERROR:", repr(exc))
        messages.error(request, "No se pudo verificar el estado del pago con Mercado Pago.")
        return redirect("carrito:ver_carrito")

    estado_real = (pago.get("status") or "").lower()
    if estado_real != "approved":
        messages.warning(
            request,
            "El pago aún no ha sido aprobado por Mercado Pago.",
        )
        return redirect("carrito:ver_carrito")

    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    items = list(carrito.items.select_related("juego"))
    datos_entrega = request.session.get("mp_entrega_pendiente") or _resolver_datos_entrega(
        request, items
    )

    try:
        pedido = _confirmar_pedido_atomico(
            request.user,
            carrito,
            items,
            datos_entrega,
            etiqueta_origen="Mercado Pago",
        )
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("carrito:ver_carrito")

    procesados.add(payment_id)
    request.session["mp_pagos_procesados"] = list(procesados)
    request.session.pop("mp_entrega_pendiente", None)
    request.session.pop("entrega_carrito", None)
    request.session.modified = True

    messages.success(
        request,
        f"¡Pago aprobado con Mercado Pago! Pedido #{pedido.id} ({pedido.get_tipo_entrega_display()}) por ${pedido.total}.",
    )
    return redirect("carrito:mis_pedidos")


@login_required
@require_POST
def cancelar_pedido(request, pedido_id):
    with transaction.atomic():
        pedido = get_object_or_404(
            Pedido.objects.select_for_update().prefetch_related("detalles"),
            id=pedido_id,
            usuario=request.user,
        )

        if pedido.tipo_entrega == Pedido.TipoEntrega.DIGITAL:
            messages.info(
                request,
                "Los pedidos de entrega digital son inmediatos y no se pueden cancelar.",
            )
            return _redirigir_a_origen(request, fallback="carrito:mis_pedidos")

        if not request.user.is_staff:
            messages.warning(
                request,
                "Solo un administrador puede gestionar o cancelar pedidos físicos.",
            )
            return _redirigir_a_origen(request, fallback="carrito:mis_pedidos")

        if pedido.estado == Pedido.EstadoPedido.CANCELADO:
            messages.info(request, f"El pedido #{pedido.id} ya se encuentra cancelado.")
            return _redirigir_a_origen(request, fallback="carrito:mis_pedidos")

        detalles = list(pedido.detalles.all())
        juego_ids = [d.juego_id for d in detalles if d.juego_id]
        juegos_bloqueados = {
            juego.id: juego
            for juego in Juego.objects.select_for_update().filter(id__in=juego_ids)
        }

        movimientos_reposicion = []
        for detalle in detalles:
            if not detalle.juego_id or detalle.juego_id not in juegos_bloqueados:
                continue
            juego = juegos_bloqueados[detalle.juego_id]
            stock_anterior = juego.stock
            stock_nuevo = stock_anterior + detalle.cantidad

            juego.stock = F("stock") + detalle.cantidad
            juego.save(update_fields=["stock"])

            movimientos_reposicion.append(
                HistorialProducto(
                    juego=juego,
                    usuario=request.user,
                    tipo_movimiento=HistorialProducto.TipoMovimiento.AJUSTE,
                    stock_anterior=stock_anterior,
                    stock_nuevo=stock_nuevo,
                    precio_anterior=juego.precio,
                    precio_nuevo=juego.precio,
                    motivo=f"Reposición por cancelación - Pedido #{pedido.id}",
                )
            )

        if movimientos_reposicion:
            HistorialProducto.objects.bulk_create(movimientos_reposicion)

        pedido.estado = Pedido.EstadoPedido.CANCELADO
        pedido.save(update_fields=["estado"])

    messages.success(
        request,
        f"Pedido #{pedido.id} cancelado y stock repuesto correctamente.",
    )
    return _redirigir_a_origen(request, fallback="carrito:mis_pedidos")


@login_required
@require_POST
def marcar_entregado(request, pedido_id):
    if not request.user.is_staff:
        messages.warning(
            request,
            "Solo un administrador puede marcar un pedido como entregado.",
        )
        return _redirigir_a_origen(request, fallback="carrito:mis_pedidos")

    pedido = get_object_or_404(Pedido, id=pedido_id)

    if pedido.tipo_entrega == Pedido.TipoEntrega.DIGITAL:
        messages.info(
            request,
            f"El Pedido #{pedido.id} es de entrega digital directa.",
        )
        return _redirigir_a_origen(request, fallback="carrito:mis_pedidos")

    if pedido.estado == Pedido.EstadoPedido.CANCELADO:
        messages.warning(
            request,
            f"El Pedido #{pedido.id} está cancelado y no se puede marcar como entregado.",
        )
        return _redirigir_a_origen(request, fallback="carrito:mis_pedidos")

    pedido.estado = Pedido.EstadoPedido.COMPLETADO
    if "[ENTREGADO]" not in (pedido.notas or ""):
        pedido.notas = (
            f"{pedido.notas} [ENTREGADO]".strip() if pedido.notas else "[ENTREGADO]"
        )
    pedido.save(update_fields=["estado", "notas"])

    messages.success(request, f"Pedido #{pedido.id} marcado como entregado.")
    return _redirigir_a_origen(request, fallback="carrito:mis_pedidos")


@login_required
def mis_pedidos(request):
    if request.user.is_staff:
        pedidos = (
            Pedido.objects.select_related("usuario")
            .prefetch_related("detalles")
            .order_by("-creado_en")
        )
    else:
        pedidos = (
            Pedido.objects.filter(usuario=request.user)
            .prefetch_related("detalles")
            .order_by("-creado_en")
        )
    return render(
        request,
        "carrito/mis_pedidos.html",
        {"pedidos": pedidos},
    )