from django.contrib import admin
from .models import Article


@admin.register(Article)
class Articles(admin.ModelAdmin):
    list_display = ("title","public","active")
    list_filter = ("active","public")
    search_fields = ("title","keywords","body")
