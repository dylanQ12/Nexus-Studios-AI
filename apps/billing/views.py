from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import render,redirect,get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from .models import Quote,Entry
from .forms import NewQuote,Confirm,Movement
from . import exports

ACTIONS={"nueva":"Nueva proforma","sale":"Confirmar venta interna","void":"Anular proforma",
         "pay":"Registrar pago","credit":"Aplicar crédito interno","expense":"Registrar gasto","income":"Registrar otro ingreso"}

def visible(user):
    qs=Quote.objects.prefetch_related("entries").select_related("client")
    if user.manager:
        return qs
    if user.internal:
        raise PermissionDenied
    return qs.filter(client=user)

def totals(docs,entries):
    def sum_kind(*kinds):
        return sum((m.amount for m in entries if m.kind in kinds),Decimal("0.00"))
    income=sum_kind("pay","income")
    expenses=sum_kind("expense")
    return {"income":income,"expenses":expenses,"net":income-expenses,
            "due":sum((d.balance for d in docs),Decimal("0.00"))}

def save(request,action,doc,form):
    data=dict(form.cleaned_data)
    data.pop("confirm")
    user=request.user
    if action=="nueva":
        q,_=Quote.objects.get_or_create(token=data.pop("token"),defaults=dict(data,actor=user))
        return redirect("bill",pk=q.pk)
    if action in ("sale","void"):
        if doc.state!="open" or (action=="sale" and doc.valid<timezone.localdate()):
            form.add_error(None,"La proforma ya cambió de estado o venció.")
            return
        doc.state=action
        doc.decided=timezone.now()
        doc.decided_by=user
        doc.save(update_fields=["state","decided","decided_by"])
    else:
        if not Entry.objects.filter(token=data["token"]).exists():
            if doc and (doc.state!="sale" or data["amount"]>doc.balance):
                form.add_error("amount","Solo se admite un importe hasta el saldo de una venta confirmada.")
                return
            Entry.objects.get_or_create(token=data.pop("token"),defaults=dict(data,actor=user,quote=doc,kind=action))
    return redirect("bill",pk=doc.pk) if doc else redirect("finance")

@never_cache
@login_required
@require_http_methods(["GET","POST"])
@transaction.atomic
def page(request,pk=None,action=None):
    user=request.user
    docs=visible(user)
    post=request.method=="POST"
    if action and not user.manager:
        raise PermissionDenied
    if action and (action not in ACTIONS or bool(pk)!=(action in ("sale","void","pay","credit"))):
        raise Http404
    if post and not action:
        raise Http404
    doc=get_object_or_404(docs.select_for_update(of=("self",)) if post else docs,pk=pk) if pk else None
    ctx={"doc":doc,"action":action,"title":ACTIONS.get(action)}
    if action:
        cls=NewQuote if action=="nueva" else Confirm if action in ("sale","void") else Movement
        form=cls(request.POST if post else None,initial={"client":request.GET.get("cliente")} if action=="nueva" else None)
        if post and form.is_valid():
            result=save(request,action,doc,form)
            if result:
                return result
        ctx["form"]=form
    elif not doc:
        entries=Entry.objects.select_related("quote") if user.manager else Entry.objects.filter(quote__client=user)
        ctx.update(totals(docs,entries))
        term=request.GET.get("q","").strip()[:100]
        if term:
            docs=docs.filter(Q(service__icontains=term)|Q(name__icontains=term))
        ctx.update(formats=["pdf","csv","xlsx"],docs=docs,term=term,entries=entries[:20])
    return render(request,"billing.html",ctx)

@never_cache
@login_required
def pdf(request,pk):
    return exports.document(get_object_or_404(visible(request.user),pk=pk))

@never_cache
@login_required
def report(request,fmt):
    if not request.user.manager:
        raise PermissionDenied
    if fmt not in ("csv","xlsx","pdf"):
        raise Http404
    docs=visible(request.user)
    entries=Entry.objects.select_related("quote","actor")
    return exports.report(docs,entries,totals(docs,entries),fmt)
