import hashlib
import tempfile
from pathlib import Path
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase,override_settings
from django.urls import reverse
from apps.portal.models import Gallery,Selection,Asset,Transfer
from apps.portal.transfers import BLOCK,fingerprint
from apps.accounts.models import User
from procesar_cargas import process


@override_settings(SECURE_SSL_REDIRECT=False)
class Transfers(TestCase):
    def setUp(self):
        self.enterContext(override_settings(MEDIA_ROOT=Path(self.enterContext(tempfile.TemporaryDirectory()))))
        self.owner=User.objects.create_user("lucia")
        self.client.force_login(User.objects.create_superuser("editor"))
        self.viewer=Client()
        self.viewer.force_login(self.owner)
        self.g=Gallery.objects.create(client=self.owner,title="Boda",visible=True)
        self.url=reverse("uploads",args=[self.g.pk])
        self.src=Path("static/cine/boda.mp4")

    def begin(self,size=None):
        reply=self.client.post(self.url,dict(action="begin",name="Boda.mp4",size=size or self.src.stat().st_size,
            fingerprint=fingerprint(self.src),album="Highlights"))
        return reply.json()["id"]

    def send(self,key,data,offset=0):
        return self.client.post(self.url,dict(action="chunk",id=key,offset=offset,part=SimpleUploadedFile("part",data)))

    def test_resume(self):
        key=self.begin(BLOCK+1)
        self.assertEqual(self.send(key,b'a'*BLOCK).json()['received'],BLOCK)
        self.assertEqual(self.begin(BLOCK+1),key)
        self.assertEqual(self.send(key,b'a').status_code,409)
        self.send(key,b'b',BLOCK)
        process()
        self.assertEqual(Transfer.objects.get().state,"failed")
        self.client.post(self.url,dict(action="discard",id=key))
        self.assertFalse(Transfer.objects.exists())

    def test_publish(self):
        key=self.begin()
        self.send(key,self.src.read_bytes())
        process()
        self.assertEqual(Transfer.objects.get().state,"ready")
        self.assertFalse(Asset.objects.exists())
        self.assertEqual(self.client.post(self.url,dict(action="publish",id=key)).status_code,302)
        self.assertEqual(self.client.post(self.url,dict(action="publish",id=key)).status_code,409)
        video=Asset.objects.get()
        self.assertTrue(video.cuts.get().poster)
        self.assertContains(self.viewer.get('/portal/'),reverse('cinema',args=[video.pk]))
        video.removed=True
        video.save()
        self.assertNotContains(self.viewer.get('/portal/'),reverse('cinema',args=[video.pk]))

    def test_permissions(self):
        self.assertEqual(self.viewer.get(self.url).status_code,403)
        self.assertContains(self.client.get(reverse("studio_edit",args=[self.g.pk])),self.url)
        self.assertContains(self.client.get("/panel/"),reverse("cinema_board"))
        self.assertEqual(self.viewer.post(self.url,dict(action="begin")).status_code,403)
        key=self.begin(6*1024**3)
        self.assertEqual(Transfer.objects.get(pk=key).size,6*1024**3)
        self.assertEqual(self.client.post(self.url,dict(action="publish",id=key)).status_code,409)

    def test_account(self):
        Selection.objects.create(gallery=self.g,limit=3)
        self.assertContains(self.viewer.get("/portal/"),reverse("choose",args=[self.g.pk]))
        self.g.visible=False
        self.g.save()
        self.assertNotContains(self.viewer.get("/portal/"),reverse("choose",args=[self.g.pk]))
