from django.core.cache import cache
from django.test import TestCase, override_settings, Client
from apps.public_site.models import Inquiry
from apps.services.models import Package, Service
from apps.accounts.models import User


@override_settings(SECURE_SSL_REDIRECT=False, NEXUS_WHATSAPP="")
class SiteTests(TestCase):
    def setUp(self):
        cache.clear()
        self.service = Service.objects.first()
        self.data = dict(name="Test", email="example@example.org", service=self.service.pk, message="Test")

    def test_home(self):
        self.assertContains(self.client.get("/"), "Del concepto")
        self.assertNotContains(self.client.get("/"), "wa.me/")

    def test_optional_phone(self):
        with override_settings(NEXUS_WHATSAPP="593999999999"):
            self.assertContains(self.client.get("/"), "wa.me/593999999999")

    def test_draft(self):
        p = Package.objects.create(service=self.service, name="Privado", details="Test")
        self.assertNotContains(self.client.get("/"), "Privado")
        p.visible = True
        p.save()
        self.assertContains(self.client.get("/"), "Privado")

    def test_form(self):
        self.assertRedirects(self.client.post("/cotizar/", self.data), "/#contacto")
        self.assertEqual(Inquiry.objects.get().email, self.data["email"])
        self.assertNotContains(self.client.get("/"), self.data["email"])

    def test_invalid(self):
        self.service.visible = False
        self.service.save()
        self.client.post("/cotizar/", self.data)
        self.assertFalse(Inquiry.objects.exists())

    def test_csrf(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post("/cotizar/", self.data).status_code, 403)

    def test_login_landing(self):
        admin = User.objects.create_superuser("owner", password="Test-Only-938")
        self.client.force_login(admin)
        self.assertRedirects(self.client.get("/mi-cuenta/"), "/panel/")
        self.assertContains(self.client.get("/"), "Mi espacio")
