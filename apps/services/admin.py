from django.contrib import admin
from .models import Service, Package


class Plans(admin.StackedInline):
    model = Package
    extra = 0


@admin.register(Service)
class Catalog(admin.ModelAdmin):
    list_display = ("name", "visible", "position")
    inlines = [Plans]
