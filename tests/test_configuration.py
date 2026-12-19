from pathlib import Path
from tempfile import TemporaryDirectory
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from apps.accounts.models import User
from apps.portfolio.models import Brand, Project, Category
from tests.test_portfolio import upload


@override_settings(SECURE_SSL_REDIRECT=False)
class SettingsTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=Path(directory.name)))
        self.client.force_login(User.objects.create_superuser("owner"))
        self.settings_url = reverse("desk_settings")
        self.add = reverse("admin:portfolio_brand_add")
        self.edit = reverse("admin:portfolio_brand_change", args=[1])

    def test_forms(self):
        self.assertContains(self.client.get(self.add), 'name="logo"')
        self.assertContains(self.client.get(reverse("admin:portfolio_project_add")), 'name="cover"')

    def test_links(self):
        page = self.client.get(self.settings_url)
        for name in ("admin:portfolio_brand_add", "admin:portfolio_project_changelist",
                     "admin:portfolio_category_changelist", "admin:services_service_changelist",
                     "admin:accounts_user_changelist", "security", "google", "admin:index"):
            with self.subTest(name=name):
                url = reverse(name)
                self.assertContains(page, 'href="'+url+'"')
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_identity(self):
        result = self.client.post(self.add, {"logo":upload("151974.webp"),
            "poster":upload("poster.jpg"),"reel":upload("boda.mp4"),"_save":"Guardar"})
        self.assertEqual(result.status_code,302)
        brand = Brand.objects.get()
        self.assertContains(self.client.get(self.settings_url), self.edit)
        self.assertContains(self.client.get(self.edit), 'name="logo-clear"')
        self.assertEqual(self.client.get(self.add).status_code,403)
        page = self.client.get("/")
        for url in (brand.mark, brand.still, brand.film):
            self.assertContains(page, url)
            self.assertEqual(self.client.get(url).status_code,200)
        self.assertEqual(self.client.post(self.edit, {"logo-clear":"on","_save":"Guardar"}).status_code,302)
        self.assertEqual(self.client.get(brand.mark).status_code,404)
        self.assertContains(self.client.get("/"),brand.still)
        self.assertEqual(Brand.objects.count(),1)

    def test_invalid(self):
        bad = SimpleUploadedFile("logo.png",b"broken")
        self.assertContains(self.client.post(self.add,{"logo":bad}),"Imagen no válida")
        self.assertFalse(Brand.objects.exists())

    def test_project(self):
        project = Project.objects.create(title="Prueba",category=Category.objects.create(name="Test"),
                                         cover=upload("151974.webp"))
        page = self.client.get(reverse("admin:portfolio_project_change",args=[project.pk]))
        self.assertContains(page, "Archivo guardado")
        self.assertNotContains(page,project.cover.name)
        self.assertNotContains(page,'name="cover-clear"')
