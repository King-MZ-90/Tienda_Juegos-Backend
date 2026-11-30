from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from carrito.models import DetallePedido, Pedido

from .models import Categoria, Juego, Plataforma, Resena


def _anotar_resenas(queryset):
    return queryset.annotate(
        rating_promedio=Avg("resenas__calificacion"),
        rating_total=Count("resenas", distinct=True),
    )


def _preparar_items(queryset):
    items = list(_anotar_resenas(queryset))
    for item in items:
        item.precio_con_descuento = item.precio_final
        item.rating_redondeado = (
            round(float(item.rating_promedio), 1) if item.rating_promedio else 0.0
        )
        item.rating_entero = int(round(item.rating_redondeado))
    return items


def _construir_catalogo(request, tipo_fijo=None):
    base_qs = (
        Juego.objects.filter(activo=True)
        .prefetch_related("plataformas")
        .select_related("categoria")
    )

    if tipo_fijo:
        base_qs = base_qs.filter(tipo_producto=tipo_fijo)

    buscar = (request.GET.get("q") or "").strip()
    categoria_slug = (request.GET.get("categoria") or "").strip()
    plataforma_slug = (request.GET.get("plataforma") or "").strip()
    marca_filtro = (request.GET.get("marca") or "").strip()
    tipo_filtro = (request.GET.get("tipo") or "").strip()

    qs = base_qs
    if buscar:
        qs = qs.filter(
            Q(titulo__icontains=buscar)
            | Q(descripcion__icontains=buscar)
            | Q(marca__icontains=buscar)
        )

    if categoria_slug:
        qs = qs.filter(categoria__slug=categoria_slug)

    if plataforma_slug:
        qs = qs.filter(plataformas__slug=plataforma_slug)

    if marca_filtro:
        qs = qs.filter(marca__iexact=marca_filtro)

    if not tipo_fijo and tipo_filtro in {
        Juego.TipoProducto.DIGITAL,
        Juego.TipoProducto.FISICO,
    }:
        qs = qs.filter(tipo_producto=tipo_filtro)

    juegos = _preparar_items(qs.order_by("-creado_en"))

    hay_filtros = bool(
        buscar
        or categoria_slug
        or plataforma_slug
        or marca_filtro
        or (not tipo_fijo and tipo_filtro)
    )
    mejor_valorados = []
    con_ofertas = []

    if not hay_filtros:
        mejor_valorados = _preparar_items(
            base_qs.filter(resenas__isnull=False)
            .annotate(
                prom_tmp=Avg("resenas__calificacion"),
                cnt_tmp=Count("resenas", distinct=True),
            )
            .order_by("-prom_tmp", "-cnt_tmp", "-creado_en")[:5]
        )
        con_ofertas = _preparar_items(
            base_qs.filter(descuento_porcentaje__gt=0).order_by(
                "-descuento_porcentaje", "-creado_en"
            )[:5]
        )

    juegos_comprados_ids = set()
    if request.user.is_authenticated:
        juegos_comprados_ids = set(
            DetallePedido.objects.filter(
                pedido__usuario=request.user,
                pedido__estado=Pedido.EstadoPedido.COMPLETADO,
                tipo_producto=Juego.TipoProducto.DIGITAL,
                juego_id__isnull=False,
            ).values_list("juego_id", flat=True)
        )

    marcas_disponibles = list(
        Juego.objects.filter(
            activo=True,
            tipo_producto=Juego.TipoProducto.FISICO,
        )
        .exclude(marca="")
        .values_list("marca", flat=True)
        .distinct()
        .order_by("marca")
    )

    categorias = Categoria.objects.order_by("nombre")
    plataformas = Plataforma.objects.order_by("nombre")

    return {
        "juegos": juegos,
        "mejor_valorados": mejor_valorados,
        "con_ofertas": con_ofertas,
        "hay_filtros": hay_filtros,
        "juegos_comprados_ids": juegos_comprados_ids,
        "categorias": categorias,
        "plataformas": plataformas,
        "marcas_disponibles": marcas_disponibles,
        "buscar": buscar,
        "categoria_seleccionada": categoria_slug,
        "plataforma_seleccionada": plataforma_slug,
        "marca_seleccionada": marca_filtro,
        "tipo_seleccionado": tipo_fijo or tipo_filtro,
        "tipo_fijo": tipo_fijo,
    }


def lista_juegos(request):
    contexto = _construir_catalogo(request, tipo_fijo=Juego.TipoProducto.DIGITAL)
    contexto["titulo_pagina"] = "Catálogo de Videojuegos (Entrega Digital)"
    return render(request, "catalogo/lista_juegos.html", contexto)


def lista_herramientas(request):
    contexto = _construir_catalogo(request, tipo_fijo=Juego.TipoProducto.FISICO)
    contexto["titulo_pagina"] = "Catálogo de Herramientas"
    return render(request, "catalogo/lista_juegos.html", contexto)


def detalle_juego(request, slug):
    juego = get_object_or_404(
        Juego.objects.prefetch_related("plataformas", "resenas__usuario").select_related(
            "categoria"
        ),
        slug=slug,
        activo=True,
    )
    juego.precio_con_descuento = juego.precio_final

    ya_comprado = False
    if request.user.is_authenticated and juego.tipo_producto == Juego.TipoProducto.DIGITAL:
        ya_comprado = DetallePedido.objects.filter(
            pedido__usuario=request.user,
            pedido__estado=Pedido.EstadoPedido.COMPLETADO,
            tipo_producto=Juego.TipoProducto.DIGITAL,
            juego=juego,
        ).exists()

    return render(
        request,
        "catalogo/detalle_juego.html",
        {
            "juego": juego,
            "ya_comprado": ya_comprado,
        },
    )


def comentarios_juego(request, slug):
    juego = get_object_or_404(
        Juego.objects.prefetch_related("resenas__usuario").select_related("categoria"),
        slug=slug,
        activo=True,
    )
    juego.precio_con_descuento = juego.precio_final

    resena_usuario = None
    if request.user.is_authenticated:
        resena_usuario = Resena.objects.filter(
            juego=juego, usuario=request.user
        ).first()

    resenas = list(juego.resenas.select_related("usuario").order_by("-actualizado_en"))

    return render(
        request,
        "catalogo/comentarios_juego.html",
        {
            "juego": juego,
            "resenas": resenas,
            "resena_usuario": resena_usuario,
            "estrellas_opciones": [5, 4, 3, 2, 1],
        },
    )


def _resolver_destino_resena(request, juego):
    siguiente = (request.POST.get("next") or "").strip()
    if siguiente and url_has_allowed_host_and_scheme(
        url=siguiente,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(siguiente)
    return redirect("catalogo:comentarios_juego", slug=juego.slug)


@login_required
@require_POST
def guardar_resena(request, slug):
    juego = get_object_or_404(Juego, slug=slug, activo=True)
    comentario = (request.POST.get("comentario") or "").strip()

    try:
        calificacion = int(request.POST.get("calificacion", 0))
    except (TypeError, ValueError):
        calificacion = 0

    if calificacion < 1 or calificacion > 5:
        messages.warning(
            request, "Debes seleccionar una calificación entre 1 y 5 estrellas."
        )
        return _resolver_destino_resena(request, juego)

    if not comentario:
        messages.warning(
            request, "Por favor escribe un comentario junto con tu valoración."
        )
        return _resolver_destino_resena(request, juego)

    _, creado = Resena.objects.update_or_create(
        juego=juego,
        usuario=request.user,
        defaults={
            "calificacion": calificacion,
            "comentario": comentario,
        },
    )

    if creado:
        messages.success(request, "¡Gracias! Tu valoración y comentario han sido publicados.")
    else:
        messages.success(request, "Tu valoración y comentario han sido actualizados.")

    return _resolver_destino_resena(request, juego)


@login_required
@require_POST
def eliminar_resena(request, resena_id):
    resena = get_object_or_404(Resena, id=resena_id, usuario=request.user)
    juego = resena.juego
    resena.delete()
    messages.info(request, "Tu reseña ha sido eliminada.")
    return redirect(reverse("catalogo:comentarios_juego", kwargs={"slug": juego.slug}))