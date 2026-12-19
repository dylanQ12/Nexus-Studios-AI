from django.views.decorators.cache import never_cache
from .desk import home
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from apps.accounts.models import User


@never_cache
@login_required
def dashboard(request):
    if not request.user.internal:
        raise PermissionDenied
    return home(request)


@never_cache
@login_required
def team(request):
    if not request.user.manager:
        raise PermissionDenied
    members = User.objects.filter(is_active=True).exclude(role="client", is_superuser=False).order_by("username")
    return render(request, "space.html", {"area": "Equipo activo", "members": members})
