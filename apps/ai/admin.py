from django.contrib import admin
from .models import Engine


@admin.register(Engine)
class Engines(admin.ModelAdmin):
    list_display = ("label","provider","model","enabled","premium","customers")
    list_filter = ("provider","enabled")

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.premium:
            return ("provider", "model", "customers", "premium")
        return ()

    def get_exclude(self, request, obj=None):
        if obj and obj.premium:
            return ("temperature", "top_p", "max_tokens")
        return super().get_exclude(request, obj)
