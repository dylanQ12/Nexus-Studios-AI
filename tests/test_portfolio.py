from pathlib import Path
from tempfile import TemporaryDirectory
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from apps.accounts.models import User
from apps.portfolio.models import Brand, Project, Category
from apps.portfolio.admin import BrandForm, ProjectForm

def upload(filename):
    return SimpleUploadedFile(filename, (settings.BASE_DIR / "static/cine" / filename).read_bytes())


@override_settings(SECURE_SSL_REDIRECT=False)
class PortfolioTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patch = override_settings(MEDIA_ROOT=Path(directory.name))
        patch.enable()
        self.addCleanup(patch.disable)
        self.category = Category.objects.create(name="Bodas")
        self.data = {"title":"Boda de prueba", "category":self.category.pk, "alt":"Foto", "position":1}

    def test_admin(self):
        user = User.objects.create_superuser("owner", password="local-test-123")
        self.client.force_login(user)
        self.data["cover"] = upload("151974.webp")
        self.data["clip"] = upload("boda.mp4")
        self.data["_save"] = "Guardar"
        result = self.client.post("/admin/portfolio/project/add/", self.data)
        self.assertEqual(result.status_code, 302)
        project = Project.objects.get()
        self.assertFalse(project.published)
        self.assertEqual(self.client.get(project.video).status_code,404)
        project.published=True
        project.save()
        self.client.logout()
        self.assertEqual(self.client.get(project.video).status_code,200)
        self.assertContains(self.client.get("/"), project.title)
        self.assertNotContains(self.client.get("/"), "Portafolio de muestra")
        self.category.visible=False
        self.category.save()
        self.assertEqual(self.client.get(project.photo).status_code,404)
        self.assertNotContains(self.client.get("/"), project.title)

    def test_draft(self):
        form = ProjectForm(self.data, {"cover":upload("poster.jpg")})
        self.assertTrue(form.is_valid(),form.errors)
        work=form.save()
        self.assertEqual(self.client.get(work.photo).status_code,404)
        work.published=True
        work.save()
        self.assertEqual(self.client.get(work.photo)["Content-Type"], "image/webp")
        work.published=False
        work.save()
        self.assertEqual(self.client.get(work.photo).status_code,404)

    def test_invalid_uploads(self):
        form = ProjectForm(self.data, {"cover":SimpleUploadedFile("photo.jpg", b"bad"),
                                      "clip":SimpleUploadedFile("clip.mp4", b"bad")})
        self.assertFalse(form.is_valid())
        self.assertIn("cover",form.errors)
        self.assertIn("clip",form.errors)

    def test_identity(self):
        form=BrandForm({}, {"logo":upload("151974.webp"),"reel":upload("evento.mp4")})
        self.assertTrue(form.is_valid(),form.errors)
        brand=form.save()
        page=self.client.get("/")
        self.assertContains(page,brand.mark)
        self.assertContains(page,brand.film)
        self.assertNotContains(page, "Ver reel de muestra")
        self.assertNotContains(page,'id="obra"')
        self.assertEqual(self.client.get(brand.mark).status_code,200)
        Brand.objects.all().delete()
        self.assertEqual(self.client.get(brand.mark).status_code,404)
