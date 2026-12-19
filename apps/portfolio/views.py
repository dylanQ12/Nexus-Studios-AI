import re
from django.conf import settings
from django.db.models import Q
from django.http import FileResponse, Http404
from django.templatetags.static import static
from django.views.decorators.http import require_safe
from .models import Project, Brand

SAMPLES = [
    ("151974", "Bodas", "Pareja al atardecer", "boda"),
    ("147022", "Eventos", "Escenario frente al público", "evento"),
    ("153452", "Retratos", "Retrato con iluminación bicolor", ""),
    ("148584", "Producción", "Claqueta en la playa", ""),
]


def showcase():
    brand = Brand.objects.first() or Brand()
    works = list(Project.objects.filter(published=True, category__visible=True).select_related("category")
                 .order_by("category__position", "category_id", "position", "pk"))
    sample = not works and brand.samples
    if sample:
        works = [dict(title=name, category=name, alt=alt, photo=static(f"cine/{key}.webp"),
                      video=static(f"cine/{clip}.mp4") if clip else "") for key,name,alt,clip in SAMPLES]
        categories = [item["category"] for item in works]
    else:
        categories = list(dict.fromkeys(p.category.name for p in works))
    return dict(brand=brand, gallery=works, categories=categories, sample=sample)


@require_safe
def public_asset(request, key):
    if not re.fullmatch(r"[0-9a-f]{32}\.(webp|mp4)", key):
        raise Http404
    path = "portfolio/" + key
    public = Project.objects.filter(published=True, category__visible=True)
    if not (public.filter(Q(cover=path) | Q(clip=path)).exists() or
            Brand.objects.filter(Q(logo=path) | Q(poster=path) | Q(reel=path)).exists()):
        raise Http404
    try:
        response = FileResponse((settings.MEDIA_ROOT / path).open("rb"))
    except FileNotFoundError:
        raise Http404
    response["Cache-Control"] = "private, no-store"
    return response
