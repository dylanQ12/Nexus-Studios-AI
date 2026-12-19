from datetime import date
from django.test import TestCase, override_settings
from django.urls import reverse
from apps.accounts.models import User
from apps.portal.models import Gallery
from apps.public_site.models import Inquiry
from apps.services.models import Service


@override_settings(SECURE_SSL_REDIRECT=False)
class NavigationTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user("root91", is_staff=True, is_superuser=True))
        self.person = User.objects.create_user("sample91", first_name="Ana", last_name="Luna")
        self.g = Gallery.objects.create(client=self.person, title="Boda", due=date(2026,12,20))
        self.plan = reverse("desk_plan", args=[self.g.pk])

    def test_logos(self):
        for path in ("/panel/", "/panel/clientes/", "/panel/entregas/", "/panel/solicitudes/",
                     "/panel/equipo/", "/panel/analitica/", "/panel/galerias/", "/finanzas/",
                     "/google/", "/seguridad/"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, 'class="nx-mark"')
                self.assertNotContains(response, 'href="/"')

    def test_calendar_state(self):
        r = self.client.get("/panel/?mes=2026-12&dia=2026-12-20&q=Ana+Luna")
        self.assertEqual(r.context["selection"], self.g.due)
        self.assertEqual(r.context["page"][0], self.g)
        self.assertContains(r, "mes=2027-01&amp;q=Ana+Luna")
        self.assertEqual(self.client.get("/panel/?mes=2026-12&dia=2027-03-09").context["selection"].month, 12)
        self.assertContains(self.client.get("/panel/clientes/?q=Ana+Luna"), "@sample91")

    def test_back(self):
        url = self.plan + "?origen=home&mes=2026-12&dia=2026-12-20&agenda=1"
        r = self.client.post(url, dict(photos=2, photos_done=1, videos=0, videos_done=0), follow=True)
        self.assertEqual(r.context["back"], "/panel/?mes=2026-12&dia=2026-12-20#agenda")
        self.assertEqual(self.client.get(self.plan+"?origen=//invalid.example").context["back"], "/panel/entregas/")
        self.assertEqual(self.client.get(self.plan+"?origen=client").context["back"],
                         reverse("desk_client", args=[self.person.pk]))

    def test_inbox(self):
        item = Inquiry.objects.create(name="Ana", email="a@example.org", message="Hola", handled=True,
                                      service=Service.objects.create(name="Demo91", summary="demo"))
        r = self.client.post(reverse("desk_handle", args=[item.pk])+"?estado=done&q=Ana", {"action":"open"})
        self.assertEqual(r.url, "/panel/solicitudes/?q=Ana&estado=done")
