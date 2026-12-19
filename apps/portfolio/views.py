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


def public_video(filename):
    path = static("cine/" + filename)
    return settings.MEDIA_CDN_URL + "/" + path.removeprefix(settings.STATIC_URL) if settings.MEDIA_CDN_URL else path


def showcase(preview_data=None):
    brand = Brand.objects.first() or Brand()
    visible = (preview_data or brand.page).get("obra_show",True)
    works = list(Project.objects.filter(published=True, category__visible=True).select_related("category")
                 .order_by("category__position", "category_id", "position", "pk")) if visible else []
    sample = visible and not works and brand.samples
    if sample:
        works = [dict(title=name, category=name, alt=alt, photo=static(f"cine/{key}.webp"),
                      small=static(f"cine/{key}-800.webp"), height={"153452":2000,"148584":1081}.get(key,1067),
                      video=public_video(f"{clip}-lite.mp4") if clip else "",
                      local=static(f"cine/{clip}-lite.mp4") if clip else "") for key,name,alt,clip in SAMPLES]
        categories = [item["category"] for item in works]
    else:
        categories = list(dict.fromkeys(p.category.name for p in works))
    videos = {k: public_video(v) for k,v in {
        "hd":"portada-hd.webm", "webm":"portada-lite.webm", "mp4":"portada-lite.mp4", "full":"reel-lite.mp4",
        "fallback":"reel.webm"}.items()} if not brand.reel else {}
    return dict(videos=videos,brand=brand, gallery=works, categories=categories, sample=sample)


@require_safe
def public_asset(request, key):
    if not re.fullmatch(r"[0-9a-f]{32}\.(webp|mp4)", key):
        raise Http404
    path = "portfolio/" + key
    public = Project.objects.filter(published=True, category__visible=True)
    if not (public.filter(Q(cover=path) | Q(clip=path)).exists() or
            Brand.objects.filter(Q(logo=path) | Q(poster=path) | Q(reel=path) | Q(portrait=path) | Q(social=path)).exists()):
        raise Http404
    try:
        response = FileResponse((settings.MEDIA_ROOT / path).open("rb"))
    except FileNotFoundError:
        raise Http404
    response["Cache-Control"] = "private, no-store"
    return response
