import re
import unicodedata
from django.utils import timezone
from django.db.models import Prefetch
from apps.services.models import Package, Service
from apps.portal.models import Gallery
from apps.public_site.models import Inquiry
from .models import Article


def words(text):
    plain=unicodedata.normalize("NFKD",text.lower()).encode("ascii","ignore").decode()
    return {w.rstrip("s") for w in re.findall("[a-z0-9]+",plain) if len(w)>2} - set(
        "que mis tus una la para con por como cuando puedo cual del donde nexus studios sobre tiene quiero son hay".split())


def match(text, options):
    return bool(words(text) & words(options))


def business(text):
    return match(text, "proyectos galerías entregas factura pago saldo reserva disponibilidad política precio tarifas "
                 "cotización cotizar paquetes promociones costo servicios planes cuesta presupuesto descuentos "
                 "abonos créditos cotizaciones deudas proformas solicitudes pedidos cobros horarios valores")


def answer(user, text):
    auth = user.is_authenticated
    internal = auth and user.internal
    if match(text, "factura pago saldo proforma cobro abono crédito deuda cotizaciones"):
        if not auth:
            return "Inicia sesión para consultar tus proformas y pagos."
        if internal:
            return "Revisa los documentos en Finanzas desde tu panel." if user.manager else "Consulta con administración."
        from apps.billing.models import Quote
        docs=Quote.objects.filter(client=user).prefetch_related("entries")
        lines=[f"{d.code} · {d.service} · {d.status} · Total USD {d.total:.2f}"+
               (f" · Pagado USD {d.paid:.2f} · Saldo USD {d.balance:.2f}" if d.state=="sale" else "") for d in docs[:15]]
        return ("\n".join(lines) or "No hay documentos en tu cuenta.")+"\nConsulta Proformas y pagos. Son registros internos sin validez tributaria."
    if internal and user.manager and match(text,"solicitudes pedidos resumen pendientes"):
        return (f"Solicitudes sin atender: {Inquiry.objects.filter(handled=False).count()}.\n"
                f"Proyectos sin entrega final: {Gallery.objects.exclude(stage='done').count()}.\n"
                f"Entregas previstas hoy: {Gallery.objects.filter(due=timezone.localdate()).exclude(stage='done').count()}.")
    if match(text,"proyectos galerías entregas"):
        if not auth:
            return "Inicia sesión con tu cuenta de cliente para ver el estado de tus proyectos."
        if internal:
            return "Consulta las galerías en el panel del equipo según tus permisos."
        projects = Gallery.available(user)
        rows = []
        for p in projects[:25]:
            date = p.due.strftime("%d/%m/%Y") if p.due else "sin fecha confirmada"
            rows.append(f"{p.title} · {p.get_stage_display()} · Entrega prevista: {date}")
        return "\n\n".join(rows) or "No tienes proyectos visibles actualmente."
    if match(text, "disponibilidad reservar agendar cita agenda fecha"):
        return "No puedo confirmar fechas libres. Envía la fecha y el lugar desde Contacto para que el equipo lo revise."
    terms = words(text)
    entries = Article.objects.filter(active=True)
    if not internal:
        entries = entries.filter(public=True)
    ranked = sorted(((len(terms & words(a.title+" "+a.keywords)),a) for a in entries.order_by("pk")),
                    key=lambda x:x[0],reverse=True)
    if ranked and ranked[0][0] and not match(text,"precio tarifa cuesta costo plan paquete"):
        return "\n\n".join(f"{a.title}\n{a.body}" for score,a in ranked[:2] if score)
    services = list(Service.objects.filter(visible=True).prefetch_related(
        Prefetch("packages", queryset=Package.objects.filter(visible=True))))
    matches = [s for s in services if terms & words(s.name) or any(terms & words(p.name) for p in s.packages.all())]
    if matches or match(text,"servicio precio tarifa plan paquete boda evento quinceañera cuesta costo"):
        lines = []
        for s in (matches or services):
            plans = [p.name + (f" · USD {p.price:.2f}" if p.price is not None else " · Precio por confirmar") +
                     "\n"+p.details for p in s.packages.all()]
            lines.append(s.name+"\n"+s.summary+"\n"+("\n".join(plans) or "Sin precios publicados. Solicita una cotización."))
        return "\n\n".join(lines) or "No hay servicios publicados en este momento."
    if match(text, "cotizar cotizacion contacto presupuesto"):
        return "En Contacto, indica servicio, fecha, lugar y lo que quieres grabar o fotografiar. Enviar la solicitud no reserva la fecha."
    return "No tengo información confirmada sobre eso. Prueba con «Servicios», «Precios de bodas» o «Cómo cotizar»."
