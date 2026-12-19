from django.contrib.auth.views import LoginView
from django.core.cache import cache
from django.http import HttpResponse
from django.utils.crypto import salted_hmac


class Access(LoginView):
    template_name = "login.html"
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        key = salted_hmac("login", request.META.get("REMOTE_ADDR", "")).hexdigest()
        cache.add(key, 0, timeout=300)
        if cache.incr(key) > 15:
            return HttpResponse("Demasiados intentos. Vuelve a intentarlo en cinco minutos.",
                                status=429, headers={"Retry-After": "300"})
        response = super().post(request, *args, **kwargs)
        if request.user.is_authenticated:
            cache.delete(key)
        return response
