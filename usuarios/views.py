from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import Perfil


@login_required
def perfil_usuario(request):
    perfil, _ = Perfil.objects.get_or_create(usuario=request.user)
    return render(request, "usuarios/perfil.html", {"perfil": perfil})