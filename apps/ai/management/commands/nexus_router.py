import os
import re
from getpass import getpass
from tempfile import NamedTemporaryFile

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from apps.ai.models import Engine
from apps.ai.providers import BASE


class Command(BaseCommand):
    help = "Valida OpenRouter y activa un modelo de alta calidad para superadministradores."

    def add_arguments(self, parser):
        parser.add_argument("--modelo", default="anthropic/claude-opus-4.8")

    def handle(self, *args, **options):
        model = options["modelo"].strip()
        key = os.environ.get("OPENROUTER_API_KEY", "").strip()
        save = not key
        if save:
            key = getpass("Clave de OpenRouter (oculta): ").strip()
        if not re.fullmatch(r"[a-zA-Z0-9._-]{12,512}", key):
            raise CommandError("Formato de clave no válido.")
        try:
            with httpx.Client(base_url=BASE["router"]+"/", trust_env=False, timeout=18,
                              headers={"Authorization":"Bearer "+key}) as client:
                account = client.get("key").raise_for_status().json()["data"]
                models = client.get("models").raise_for_status().json()["data"]
        except httpx.HTTPStatusError as exc:
            raise CommandError(f"OpenRouter devolvió HTTP {exc.response.status_code}. Revisa la clave y el acceso.") from None
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            raise CommandError("No se pudo verificar OpenRouter. Comprueba la conexión y vuelve a intentar.") from None
        item = next((m for m in models if m.get("id") == model), None)
        if not item or "reasoning" not in item.get("supported_parameters", []):
            raise CommandError("Modelo ausente o sin razonamiento. Indica otro ID con --modelo.")
        if account.get("limit_remaining") == 0:
            raise CommandError("El límite de gasto de la clave está agotado.")
        with transaction.atomic():
            engine, created = Engine.objects.get_or_create(provider="router", model=model)
            if not created and not engine.premium:
                raise CommandError("El modelo ya existe como modelo estándar. Se conservó su configuración. Elige otro ID.")
            engine.label = item.get("name", model).split(": ")[-1][:64]
            engine.premium = engine.enabled = True
            engine.customers = False
            engine.save()
            Engine.objects.filter(premium=True).exclude(pk=engine.pk).update(enabled=False)
            if save:
                path = settings.NEXUS_ROUTER_FILE
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
                    tmp.write("OPENROUTER_API_KEY="+key+"\n")
                try:
                    os.replace(tmp.name, path)
                finally:
                    if os.path.exists(tmp.name):
                        os.unlink(tmp.name)
                self.stdout.write(f"Clave guardada en {path}")
        self.stdout.write(self.style.SUCCESS(f"OpenRouter verificado · {model}. Reinicia Django y abre /ia/."))
        self.stdout.write("Solo se consultaron la clave y el catálogo. La generación requiere crédito y un proveedor disponible.")
