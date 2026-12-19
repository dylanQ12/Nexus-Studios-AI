from decimal import Decimal
import re
import uuid
from django import forms
from django.utils import timezone
from apps.accounts.models import User
from .models import Quote

class Confirm(forms.Form):
    token=forms.UUIDField(initial=uuid.uuid4,widget=forms.HiddenInput)
    confirm=forms.BooleanField(label="Confirmo los datos y autorizo este registro.")

class NewQuote(Confirm):
    client=forms.ModelChoiceField(label="Cuenta del cliente",queryset=User.objects.filter(is_active=True,is_superuser=False,role="client").order_by("username"))
    name=forms.CharField(label="Nombre o razón social",max_length=140)
    identity=forms.ChoiceField(label="Identificación",choices=Quote._meta.get_field("identity").choices)
    number=forms.CharField(label="Cédula o RUC",max_length=13,required=False)
    service=forms.CharField(label="Servicio o paquete",max_length=110)
    details=forms.CharField(label="Entregables y condiciones",max_length=1600,widget=forms.Textarea(attrs={"rows":4}))
    price=forms.DecimalField(label="Precio antes de impuestos (USD)",max_digits=12,decimal_places=2,min_value=Decimal(".01"))
    discount=forms.DecimalField(label="Descuento (USD)",max_digits=12,decimal_places=2,min_value=0,initial=0)
    rate=forms.DecimalField(label="Impuesto aplicable (%)",max_digits=5,decimal_places=2,min_value=0,max_value=100)
    valid=forms.DateField(label="Válida hasta",widget=forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d"),input_formats=["%Y-%m-%d"])

    def clean(self):
        d=super().clean()
        k=d.get("identity")
        n=d.get("number","")
        if k=="cf" and n:
            self.add_error("number","Para consumidor final deja el campo vacío.")
        if k in ("ci","ruc") and not re.fullmatch("[0-9]{10}" if k=="ci" else "[0-9]{13}",n):
            self.add_error("number","La cédula requiere 10 dígitos y el RUC 13.")
        if d.get("discount",0)>=d.get("price",1):
            self.add_error("discount","El descuento debe ser menor que el precio.")
        if d.get("valid") and d["valid"]<timezone.localdate():
            self.add_error("valid","Elige hoy o una fecha posterior.")
        return d

class Movement(Confirm):
    amount=forms.DecimalField(label="Importe (USD)",min_value=Decimal(".01"),max_digits=12,decimal_places=2)
    note=forms.CharField(label="Concepto o referencia",max_length=160)
