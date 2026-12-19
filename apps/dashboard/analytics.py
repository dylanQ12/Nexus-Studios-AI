from datetime import datetime, time, timedelta
from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from apps.billing.models import Entry, Quote
from apps.chats.models import Usage


def rank(payments, field):
    rows = list(payments.values(field).annotate(amount=Sum("amount")).order_by("-amount",field)[:5])
    return [(r[field], r["amount"], round(100*r["amount"]/rows[0]["amount"])) for r in rows]


def chart(entries, start, days):
    step = {7:1, 30:3, 90:9, 365:31}[days]
    data = []
    for i in range(0, days, step):
        first = start + timedelta(days=i)
        last = start + timedelta(days=min(i+step,days)-1)
        label = first.strftime("%d/%m")
        if last != first:
            label += " – " + last.strftime("%d/%m")
        data.append(dict(label=label,inc=Decimal("0"),out=Decimal("0")))
    daily = entries.exclude(kind="credit").annotate(day=TruncDate("created")).values("day","kind").annotate(value=Sum("amount")).order_by()
    for row in daily:
        bucket = data[(row["day"]-start).days//step]
        bucket["out" if row["kind"]=="expense" else "inc"] += row["value"]
    peak = max(max(r["inc"],r["out"]) for r in data) or 1
    for row in data:
        for k in ("inc","out"):
            row[k+"pct"] = max(1,round(100*row[k]/peak)) if row[k] else 0
    return data


def ai_stats(records, key):
    metrics = dict(calls=Count("id"),incoming=Sum("input_tokens",default=0),
        outgoing=Sum("output_tokens",default=0),total_cost=Sum("cost"),latency=Avg("latency_ms"),
        errors=Count("id",filter=Q(status="failed")),stops=Count("id",filter=Q(status="interrupted")),
        unknown=Count("id",filter=Q(cost__isnull=True,provider="router")),
        approx=Count("id",filter=Q(estimated=True)|Q(cost_source="Estimado")))
    fields={"modelo":["provider","model"],"proveedor":["provider"],"usuario":["user__username"]}
    groups=records.values(*fields[key]).annotate(**metrics).order_by("-calls",*fields[key])
    names={"studio":"LM Studio","router":"OpenRouter","ollama":"Ollama"}
    for r in groups:
        provider=names.get(r.get("provider"),r.get("provider"))
        r["label"]=(r.get("user__username") or "Cuenta eliminada") if key=="usuario" else (
            f'{provider} · {r["model"]}' if key=="modelo" else provider)
    return dict(stats=records.aggregate(**metrics),groups=groups,keys=list(fields),key=key)


@never_cache
@login_required
@require_GET
def insights(request):
    if not request.user.manager:
        raise PermissionDenied
    days = {"7":7,"30":30,"90":90,"365":365}.get(request.GET.get("dias"),30)
    today=timezone.localdate()
    start=today-timedelta(days=days-1)
    since=timezone.make_aware(datetime.combine(start,time.min))
    window=dict(created__gte=since,created__lte=timezone.now())
    ai=request.GET.get("vista")=="ia"
    context=dict(ai=ai,days=days,periods=[7,30,90,365],start=start,today=today)
    if ai:
        key=request.GET.get("grupo","modelo")
        context.update(ai_stats(Usage.objects.filter(**window),key if key in ("modelo","proveedor","usuario") else "modelo"))
    else:
        entries=Entry.objects.filter(**window)
        payments=entries.filter(kind="pay")
        bars=chart(entries,start,days)
        income=sum(r["inc"] for r in bars)
        expenses=sum(r["out"] for r in bars)
        sales=Quote.objects.filter(state="sale").prefetch_related("entries")
        due=sum((d.balance for d in sales),Decimal("0"))
        context.update(bars=bars,income=income,expenses=expenses,net=income-expenses,due=due,
            rankings=[("Servicios",rank(payments,"quote__service")),("Clientes",rank(payments,"quote__client__username"))])
    return render(request,"analytics.html",context)
