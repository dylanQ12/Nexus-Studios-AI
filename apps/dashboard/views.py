from django.views.decorators.cache import never_cache
from .desk import home
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


@never_cache
@login_required
def dashboard(request):
    if not request.user.internal:
        raise PermissionDenied
    return home(request)
