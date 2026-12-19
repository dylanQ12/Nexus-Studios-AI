from datetime import timedelta
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from apps.accounts.models import User
from apps.dashboard.models import Production, Contact
from apps.portal.models import Gallery
from apps.public_site.models import Inquiry
from apps.services.models import Service


@override_settings(SECURE_SSL_REDIRECT=False, PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class DeskTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("director", password="Testing!9192")
        self.person = User.objects.create_user("cliente")
        self.today = timezone.localdate()
        self.job = Gallery.objects.create(client=self.person, title="Boda", date=self.today,
                                          due=self.today, visible=True, stage="edit")
        self.plan = reverse("desk_plan", args=[self.job.pk])
        self.detail = reverse("desk_client", args=[self.person.pk])
        self.client.force_login(self.admin)

    def test_access(self):
        for user in [self.person, User.objects.create_user("editor", role="employee")]:
            self.client.force_login(user)
            for path in [self.detail, self.plan, "/panel/solicitudes/", "/panel/clientes/"]:
                self.assertEqual(self.client.get(path).status_code, 403)
            self.assertEqual(self.client.post(self.plan, {}).status_code, 403)
        self.client.force_login(User.objects.create_user("jefe", role="admin"))
        self.assertEqual(self.client.get(self.detail).status_code, 200)
        self.assertEqual(self.client.get("/panel/clientes/nuevo/").status_code, 403)

    def test_create(self):
        data = dict(username="nuevo", email="nuevo@example.org", role="admin", is_staff="on",
                    is_superuser="on", password1="Testing!9192", password2="Testing!9192")
        self.assertEqual(self.client.get(reverse("desk_new")).status_code, 200)
        self.assertEqual(self.client.post(reverse("desk_new"), data).status_code, 302)
        user = User.objects.get(username="nuevo")
        self.assertFalse(user.internal or user.is_staff)
        self.assertTrue(user.check_password(data["password1"]))

    def test_calendar(self):
        for stage in ("edit", "done"):
            Gallery.objects.create(client=self.person, title=stage, due=self.today-timedelta(days=1), stage=stage)
        ctx = self.client.get("/panel/?mes=oops").context
        self.assertEqual((ctx["active"], ctx["late"], ctx["soon"]), (2, 1, 1))
        self.assertEqual(len(dict(ctx["cells"])[self.today]), 2)
        self.assertEqual(self.client.get("/panel/entregas/?estado=late").context["page"][0].title, "edit")

    def test_notes(self):
        self.client.post(self.detail, dict(phone="123456", city="Machala", notes="Privado"))
        self.assertEqual(Contact.objects.get().notes, "Privado")
        self.assertContains(self.client.get("/panel/clientes/?q=12345"), "@cliente")
        self.client.force_login(self.person)
        self.assertNotContains(self.client.get(self.job.get_absolute_url()), "Privado")

    def test_progress(self):
        data = dict(photos=10, photos_done=11, videos=0, videos_done=0)
        self.assertContains(self.client.post(self.plan, data), "supera")
        self.assertFalse(Production.objects.exists())
        data["photos_done"] = 8
        self.assertEqual(self.client.post(self.plan, data).status_code, 302)
        self.client.force_login(self.person)
        self.assertNotContains(self.client.get(self.job.get_absolute_url()), "Fotos completadas")
        self.client.force_login(self.admin)
        self.client.post(self.plan, dict(data, published="on"))
        self.client.force_login(self.person)
        self.assertContains(self.client.get(self.job.get_absolute_url()), "8 de 10")
        self.client.force_login(User.objects.create_user("otro"))
        self.assertEqual(self.client.get(self.job.get_absolute_url()).status_code, 404)

    def test_dates(self):
        r = self.client.post("/panel/galerias/nueva/", dict(client=self.person.pk, title="Otro",
                            stage="shoot", date="2026-01-20", due="2026-01-19"))
        self.assertContains(r, "La entrega debe")
        self.assertEqual(Gallery.objects.count(), 1)

    def test_requests(self):
        inquiry = Inquiry.objects.create(service=Service.objects.create(name="Prueba9", summary="Demo"),
                                         name="Ana", email="ana@example.org", message="Consulta")
        url = reverse("desk_handle", args=[inquiry.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        for action in ["close", "close", "open"]:
            self.client.post(url, {"action": action})
            inquiry.refresh_from_db()
            self.assertEqual(inquiry.handled, action == "close")
