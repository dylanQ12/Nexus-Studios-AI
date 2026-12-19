import uuid
from decimal import Decimal, ROUND_HALF_UP
from django.db import models
from django.conf import settings
from django.utils import timezone

def money(x):
    return Decimal(x).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)

def amount(**kwargs):
    return models.DecimalField(max_digits=14,decimal_places=2,**kwargs)

class Record(models.Model):
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name="+")
    created=models.DateTimeField(auto_now_add=True)
    token=models.UUIDField(default=uuid.uuid4,unique=True,editable=False)
    class Meta:
        abstract=True

class Quote(Record):
    client=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    name=models.CharField(max_length=140)
    identity=models.CharField(max_length=3,choices=[("cf","Consumidor final"),("ci","Cédula"),("ruc","RUC")])
    number=models.CharField(max_length=13,blank=True)
    service=models.CharField(max_length=110)
    details=models.TextField(max_length=1600)
    price=amount()
    discount=amount(default=0)
    rate=models.DecimalField(max_digits=5,decimal_places=2)
    valid=models.DateField()
    state=models.CharField(max_length=10,choices=[("open","Proforma"),("sale","Venta interna"),("void","Anulada")],default="open")
    decided=models.DateTimeField(null=True)
    decided_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,related_name="+")
    class Meta:
        ordering=["-pk"]
        constraints=[
            models.CheckConstraint(condition=models.Q(price__gt=models.F("discount"),discount__gte=0,rate__range=(0,100)),name="quote_amounts_valid"),
        ]

    @property
    def code(self):
        return f"PF-{self.pk:06d}"

    @property
    def base(self):
        return self.price-self.discount

    @property
    def tax(self):
        return money(self.base*self.rate/100)

    @property
    def total(self):
        return self.base+self.tax

    def subtotal(self,kind):
        return sum((m.amount for m in self.entries.all() if m.kind==kind),Decimal("0.00"))

    @property
    def paid(self):
        return self.subtotal("pay")

    @property
    def credit(self):
        return self.subtotal("credit")

    @property
    def balance(self):
        if hasattr(self,"net_due"):
            return self.net_due
        return self.total-self.paid-self.credit if self.state=="sale" else Decimal("0.00")

    @property
    def status(self):
        if self.state=="sale":
            return "Saldada" if not self.balance else "Por cobrar"
        if self.state=="open" and self.valid<timezone.localdate():
            return "Vencida"
        return self.get_state_display()

class Entry(Record):
    quote=models.ForeignKey(Quote,on_delete=models.PROTECT,null=True,related_name="entries")
    kind=models.CharField(max_length=8,choices=[("pay","Pago"),("credit","Crédito interno"),("expense","Gasto"),("income","Otro ingreso")])
    amount=amount()
    note=models.CharField(max_length=160)
    class Meta:
        ordering=["-pk"]
        indexes=[models.Index(fields=["created"],name="entry_created_idx")]
        constraints=[
            models.CheckConstraint(condition=models.Q(amount__gt=0),name="positive_entry"),
            models.CheckConstraint(condition=models.Q(kind__in=["pay","credit"],quote__isnull=False)|models.Q(kind__in=["expense","income"],quote__isnull=True),name="entry_relation"),
        ]

class FiscalDraft(Record):
    """Una intención por venta o ajuste y ambiente. Sin envío automático."""
    environment=models.CharField(max_length=12,choices=[("test","Pruebas"),("production","Producción")])
    source=models.CharField(max_length=48)
    quote=models.ForeignKey(Quote,on_delete=models.PROTECT)
    credit=models.ForeignKey(Entry,on_delete=models.PROTECT,null=True)
    access_key=models.CharField(max_length=49,blank=True)
    phase=models.CharField(max_length=16,default="draft")
    signed_xml=models.BinaryField(null=True)
    class Meta:
        constraints=[
            models.UniqueConstraint(fields=["environment","source"],name="unique_fiscal_source"),
            models.UniqueConstraint(fields=["environment","access_key"],condition=~models.Q(access_key=""),name="unique_sri_key"),
        ]
