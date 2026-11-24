from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render

from carrito.models import Carrito
from .models import Perfil


@login_required
def perfil_usuario(request):
    perfil, _ = Perfil.objects.get_or_create(usuario=request.user)
    return render(request, "usuarios/perfil.html", {"perfil": perfil})


def registro(request):
    if request.user.is_authenticated:
        return redirect("catalogo:lista_juegos")

    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            Carrito.objects.get_or_create(usuario=usuario)
            login(request, usuario)
            messages.success(request, f"¡Bienvenido/a, {usuario.username}! Tu cuenta fue creada.")
            return redirect("catalogo:lista_juegos")
        messages.warning(request, "Revisa los datos ingresados para crear tu cuenta.")
    else:
        form = UserCreationForm()

    return render(request, "usuarios/registro.html", {"form": form})