from django.contrib import admin
from .models import Usage


@admin.register(Usage)
class Metrics(admin.ModelAdmin):
    list_display=("created","user","provider","model","status","input_tokens","output_tokens",
                  "estimated","cost","cost_source","latency_ms")
    list_filter=("provider","status","estimated","cost_source")
    date_hierarchy="created"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
