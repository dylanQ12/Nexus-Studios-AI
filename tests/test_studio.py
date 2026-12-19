from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.portal.models import Gallery


@override_settings(SECURE_SSL_REDIRECT=False, PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class StudioTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        media = override_settings(MEDIA_ROOT=Path(tmp.name))
        media.enable()
        self.addCleanup(media.disable)
        self.owner = User.objects.create_user("ana")
        self.other = User.objects.create_user("cliente")
        self.root = User.objects.create_superuser("director", password="test-only")
        self.client.force_login(self.root)
        self.data = {"title":"Noche", "client":self.owner.pk, "stage":"shoot", "visible":"on",
                     "due":"2027-02-01","expires":"2099-01-01T22:00"}
        files=[SimpleUploadedFile(f, (settings.BASE_DIR/"static/cine"/f).read_bytes())
               for f in ["151974.webp","153452.webp"]]
        response=self.client.post(reverse("studio_new"),{**self.data,"batch":files})
        self.assertEqual(response.status_code,302)
        self.gallery = Gallery.objects.get()
        self.first,self.second = self.gallery.assets.all()

    def test_edit(self):
        url=reverse("studio_edit",args=[self.gallery.pk])
        self.assertContains(self.client.get(url),"Noche")
        self.client.post(url,{**self.data,"title":"Cambio","client":self.other.pk})
        self.gallery.refresh_from_db()
        self.assertEqual(self.gallery.title,"Cambio")
        self.assertEqual(self.gallery.client,self.owner)

    def test_cover(self):
        self.client.post(reverse("set_cover",args=[self.gallery.pk,self.second.pk]))
        self.client.force_login(self.owner)
        page=self.client.get(self.gallery.get_absolute_url())
        self.assertEqual(page.context["cover"],self.second)
        self.assertEqual(page.context["current"],1)
        self.assertEqual(self.client.get(reverse("thumb",args=[self.second.pk])).status_code,200)

    def test_other(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("thumb",args=[self.first.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse("studio_thumb",args=[self.first.pk])).status_code,403)
        self.assertEqual(self.client.get(reverse("studio")).status_code,403)
        self.assertEqual(self.client.post(reverse("set_cover",args=[self.gallery.pk,self.first.pk])).status_code,403)

    def test_mismatch(self):
        other=Gallery.objects.create(client=self.other,title="Otra")
        self.assertEqual(self.client.post(reverse("set_cover",args=[other.pk,self.first.pk])).status_code,404)
        self.gallery.visible=False
        self.gallery.save()
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("thumb",args=[self.first.pk])).status_code,404)
