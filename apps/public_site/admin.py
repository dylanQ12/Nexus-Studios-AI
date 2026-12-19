from django.contrib import admin
from .models import Inquiry


@admin.register(Inquiry)
class Requests(admin.ModelAdmin):
    list_display = ("name", "service", "created", "handled")
    list_filter = ("handled", "service")
    readonly_fields = ("name", "email", "service", "message", "created")

    def has_add_permission(self, request):
        return False
