from django.core.cache import cache
from django.test import TestCase, override_settings
from apps.public_site.models import Inquiry
from apps.services.models import Package, Service
from apps.portfolio.models import Brand


@override_settings(SECURE_SSL_REDIRECT=False)
class CinemaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.service=Service.objects.create(name="Retrato editorial",summary="Prueba")
        self.plan=Package.objects.create(name="Luz de ventana",service=self.service,details="Foto",visible=True)
        self.data=dict(name="Ana",email="ana@example.com",service=self.service.pk,
                       package=self.plan.pk,message="Santa Rosa")

    def test_public_plan(self):
        page=self.client.get("/")
        self.assertContains(page,f'data-plan="{self.plan.pk}"')
        self.assertRedirects(self.client.post("/cotizar/",self.data),"/#contacto")
        self.assertEqual(Inquiry.objects.get().message,"Paquete solicitado • Luz de ventana\nSanta Rosa")

    def test_other_service_rejected(self):
        other=Service.objects.create(name="Alternativo",summary="Consulta")
        page=self.client.post("/cotizar/",dict(self.data,service=other.pk))
        self.assertIn("package",page.context["form"].errors)
        self.assertFalse(Inquiry.objects.exists())

    def test_unpublished_plan(self):
        self.plan.visible=False
        self.plan.save()
        page=self.client.post("/cotizar/",self.data)
        self.assertNotContains(page,"Luz de ventana")
        self.assertIn("package",page.context["form"].errors)
        self.assertFalse(Inquiry.objects.exists())

    def test_long_message_preserved(self):
        page=self.client.post("/cotizar/",dict(self.data,message="m"*1400))
        self.assertIn("message",page.context["form"].errors)
        self.assertFalse(Inquiry.objects.exists())

    def test_no_sample(self):
        Brand.objects.create(samples=False)
        page=self.client.get("/")
        self.assertNotContains(page,'id="spot"')
        self.assertNotContains(page,'href="#obra"')

    def test_social(self):
        page=self.client.get("/?utm_source=demo")
        self.assertContains(page,'rel="canonical" href="http://testserver/"')
        self.assertContains(page,'property="og:image" content="http://testserver/static/cine/poster.webp"')

    def test_budget(self):
        with self.assertNumQueries(4):
            self.client.get("/")
