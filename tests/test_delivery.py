import tempfile
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from apps.accounts.models import User
from apps.portal.models import Gallery, Asset


@override_settings(SECURE_SSL_REDIRECT=False, PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class Deliveries(TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patch = override_settings(MEDIA_ROOT=Path(directory.name))
        patch.enable()
        self.addCleanup(patch.disable)
        self.owner = User.objects.create_user("uno")
        self.other = User.objects.create_user("dos")
        self.root = User.objects.create_superuser("manager", password="test-pass")
        self.client.force_login(self.root)
        self.data = (settings.BASE_DIR/"static/cine/poster.jpg").read_bytes()
        uploads = [SimpleUploadedFile("foto.jpg", self.data) for i in range(2)]
        response = self.client.post("/admin/portal/gallery/add/", dict(
            title="Entrega reservada", client=self.owner.pk, stage="review", visible="on",
            download="on", batch=uploads, **{"assets-TOTAL_FORMS":"0","assets-INITIAL_FORMS":"0"}))
        self.assertEqual(response.status_code,302)
        self.g = Gallery.objects.get()
        self.item = self.g.assets.first()
        self.assertEqual(self.g.assets.count(),2)
        self.client.force_login(self.owner)

    def test_detail(self):
        self.assertContains(self.client.get("/portal/"),self.g.title)
        self.assertContains(self.client.get(self.g.get_absolute_url()),"foto.jpg")
        self.assertEqual(self.client.get(reverse("preview",args=[self.item.pk]))["Content-Type"],"image/webp")

    def test_isolation(self):
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get("/portal/"), self.g.title)
        for view,key in [("preview",self.item.pk),("download",self.item.pk),("archive",self.g.pk),("gallery",self.g.pk)]:
            self.assertEqual(self.client.get(reverse(view,args=[key])).status_code,404)
        self.assertEqual(self.client.post(reverse("favorite",args=[self.item.pk]),{"set":1}).status_code,404)

    def test_expired(self):
        self.g.expires=timezone.now()-timedelta(minutes=1)
        self.g.save()
        self.assertEqual(self.client.get(self.g.get_absolute_url()).status_code,404)
        self.assertEqual(self.client.get(reverse("preview",args=[self.item.pk])).status_code,404)

    def test_download_off(self):
        self.g.download=False
        self.g.save()
        self.assertEqual(self.client.get(reverse("archive",args=[self.g.pk])).status_code,403)
        self.assertEqual(self.client.get(reverse("download",args=[self.item.pk])).status_code,403)

    def test_favorites(self):
        self.client.post(reverse("favorite",args=[self.item.pk]),{"set":"1"})
        self.item.refresh_from_db()
        self.assertTrue(self.item.favorite)
        for query,count in [("",2),("?favoritas=1",1)]:
            response=self.client.get(reverse("archive",args=[self.g.pk])+query)
            with ZipFile(BytesIO(b"".join(response.streaming_content))) as z:
                self.assertEqual(len(z.namelist()),count)
                self.assertEqual(z.read(z.namelist()[0]),self.data)

    def test_hidden(self):
        self.g.visible=False
        self.g.save()
        self.assertEqual(self.client.get(reverse("archive",args=[self.g.pk])).status_code,404)
        self.client.logout()
        self.assertEqual(self.client.get(self.g.get_absolute_url()).status_code,302)
