"""PostgreSQL numeric round matches Quote.tax (half up)."""
from django.db.models import Case, DecimalField, F, Sum, Value, When
from django.db.models.functions import Round
from .models import Quote


def balances():
    base = F("price") - F("discount")
    tax = Round(base * F("rate") / 100, 2)
    return Quote.objects.annotate(net_due=Case(
        When(state="sale", then=base + tax - Sum("entries__amount", default=0)),
        default=Value(0), output_field=DecimalField(max_digits=20,decimal_places=2),
    ))


def outstanding():
    return balances().filter(state="sale").order_by().aggregate(
        due=Sum("net_due", default=0))["due"]
