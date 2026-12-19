"""Interfaz de integración, sin transporte activado ni credenciales."""
from typing import Protocol
from django.core.exceptions import PermissionDenied
from django.db import transaction
from .models import FiscalDraft, Quote, Entry

class Adapter(Protocol):
    environment: str
    def xml(self, draft: FiscalDraft) -> tuple[str,bytes]: ...
    def validate_xsd(self, xml: bytes) -> None: ...
    def validate_certificate(self) -> bool:
        """Local only. Raise on expired/untrusted certificate or mismatched key."""
        ...
    def verify_signature(self, xml: bytes, signed: bytes) -> bool:
        """Raise if signature or signed content does not match."""
        ...
    def sign_p12(self, xml: bytes) -> bytes: ...
    def receive(self, signed_xml: bytes) -> str: ...
    def authorization(self, access_key: str) -> bytes | None: ...
    def verify_authorized(self, response: bytes, draft: FiscalDraft) -> bytes: ...
    def ride(self, authorized_xml: bytes) -> bytes: ...

@transaction.atomic
def reserve(actor,quote_id,credit_id=None,environment="test"):
    if not actor.is_active or not actor.is_superuser or environment!="test":
        raise PermissionDenied
    quote=Quote.objects.select_for_update().get(pk=quote_id,state="sale")
    credit=None
    key=f"invoice:{quote.pk}"
    if credit_id is not None:
        credit=Entry.objects.get(pk=credit_id,quote=quote,kind="credit")
        key=f"credit:{credit.pk}"
    return FiscalDraft.objects.get_or_create(environment=environment,source=key,
        defaults=dict(actor=actor,quote=quote,credit=credit))[0]

@transaction.atomic
def prepare(actor,pk,adapter:Adapter):
    if not actor.is_active or not actor.is_superuser or adapter.environment!="test":
        raise PermissionDenied
    draft=FiscalDraft.objects.select_for_update().get(pk=pk,environment="test")
    if draft.phase!="draft":
        return draft
    key,xml=adapter.xml(draft)
    if not isinstance(key,str) or not key.isascii() or not key.isdigit() or len(key)!=49 or key[23]!="1":
        raise ValueError("Clave de pruebas no válida")
    if not isinstance(xml,bytes) or not xml:
        raise ValueError("XML vacío o inválido")
    adapter.validate_xsd(xml)
    if adapter.validate_certificate() is not True:
        raise ValueError("Certificado no validado")
    draft.signed_xml=adapter.sign_p12(xml)
    if not isinstance(draft.signed_xml,bytes) or not draft.signed_xml:
        raise ValueError("Sin firma")
    if adapter.verify_signature(xml,draft.signed_xml) is not True:
        raise ValueError("Firma no verificada")
    draft.access_key=key
    draft.phase="prepared"
    draft.save()
    return draft

def transmit(*args,**kwargs):
    raise PermissionDenied("Emisión desactivada hasta validar el proveedor y los ambientes del SRI.")
