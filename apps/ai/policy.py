import os
import re
import unicodedata
from django.db.models import Case, When
from apps.knowledge.models import Article
from apps.knowledge.search import answer, business, match
from .models import Engine

CLIENT_PROMPT = ("Eres Chaty de Nexus Studios, El Oro, Ecuador. Responde en español breve y amable. "
                 "Ayuda con ideas y preparación de sesiones. No inventes tarifas, proyectos, disponibilidad "
                 "ni políticas. Para confirmar, remite a Contacto. No pidas datos sensibles.")

def assigned(user):
    engines = Engine.objects.filter(enabled=True)
    if not user.is_authenticated:
        return engines.none()
    if not os.getenv("OPENROUTER_API_KEY"):
        engines = engines.exclude(provider="router")
    if user.is_superuser or (user.manager and os.getenv("NEXUS_AI_ADMIN") == "1"):
        pool = engines.filter(provider="router", premium=True).order_by("-pk")
    elif user.role == "client":
        pool = engines.filter(premium=False, customers=True).order_by(
            Case(When(provider="router", model="openai/gpt-4o-mini", then=0), default=1), "-pk")
    else:
        return engines.none()
    return engines.filter(pk=pool.values("pk")[:1])

def normalized(s):
    plain = unicodedata.normalize("NFD", s.casefold())
    return " ".join(re.findall(r"\w+", "".join(c for c in plain if not unicodedata.combining(c))))

def local_reply(user, q, premium=False, preview=False):
    key = normalized(q)
    if key in {"hola", "buenas", "buenos dias", "buenas tardes", "buenas noches", "hola nexus", "hola chaty", "hola chati", "hola como estas", "hola buenos dias", "hola buenas tardes", "hola buenas noches"}:
        return "¡Hola! ¿En qué puedo ayudarte hoy?"
    if key in {"gracias", "muchas gracias", "ok gracias"}:
        return "¡Con gusto!"
    creative = premium and match(q, "guion guiones idea plano rodaje montaje storyboard reel")
    private = match(q, "saldo pago factura deuda proforma abono")
    projects = any(x in key for x in ("mis fotos", "mis videos", "entregan", "mi galeria"))
    entries = Article.objects.filter(active=True)
    if not (user.is_authenticated and user.internal):
        entries = entries.filter(public=True)
    if key:
        for item in entries.order_by("-pk").only("title", "keywords"):
            if any(key == normalized(x) for x in [item.title, *item.keywords.split(";")]):
                return "" if preview else item.body
    if private or (not creative and (projects or match(q, "proyecto entrega galería"))):
        return "" if preview else answer(user, q if private or not projects else "mis proyectos")
    if not creative and (business(q) or match(q, "pendientes reservar agendar contacto horarios")):
        return "" if preview else answer(user, q)
    return None

def tune(engine, quality):
    if not engine.premium:
        engine.max_tokens = min(engine.max_tokens, 384)
        return 1, 1200
    deep = quality == "deep"
    engine.effort = "high" if deep else "low"
    engine.max_tokens = 8192 if deep else 2048
    return (4, 12000) if deep else (2, 3500)
