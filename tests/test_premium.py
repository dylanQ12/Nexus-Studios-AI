from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase,override_settings,Client
from django.urls import reverse
from django.utils import timezone
from apps.accounts.models import User
from apps.portal.models import Gallery,Asset,Presentation
from tests.test_portfolio import upload


@override_settings(SECURE_SSL_REDIRECT=False,PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PremiumTests(TestCase):
    def setUp(self):
        self.enterContext(override_settings(MEDIA_ROOT=Path(self.enterContext(TemporaryDirectory()))))
        self.user=User.objects.create_user("demo")
        self.root=User.objects.create_superuser("editor")
        self.client.force_login(self.root)
        self.owner=Client()
        self.owner.force_login(self.user)
        self.g=Gallery.objects.create(title="Privada",client=self.user,visible=True,download=True,note="Nota interna")
        self.manage=reverse("premium",args=[self.g.pk])
        self.upload=reverse("upload_asset",args=[self.g.pk])
        self.item=Asset.objects.create(gallery=self.g,original=upload("151974.webp"),preview=upload("151974.webp"),
                                       favorite=True,name="foto-confidencial.webp")
        self.media=reverse("guest_media",args=[self.item.pk])
        self.password="demo largo 12345"

    def create(self):
        self.client.post(self.manage,{"action":"create","password":self.password})
        prefs=Presentation.objects.get()
        self.assertNotEqual(prefs.password,self.password)
        return reverse("guest",args=[prefs.token])

    def test_private(self):
        url=self.create()
        guest=Client()
        self.assertNotContains(guest.get(url),"Nota interna")
        self.assertEqual(guest.get(self.media).status_code,404)
        self.assertContains(guest.post(url,{"password":"error"}),"incorrecta")
        self.assertRedirects(guest.post(url,{"password":self.password}),url)
        page=guest.get(url)
        for text in ("foto-confidencial","Nota interna","/portal/original","/portal/favorito","/finanzas/"):
            self.assertNotContains(page,text)
        self.assertContains(page,self.media)
        self.assertEqual(guest.get(self.media).status_code,200)
        self.assertEqual(guest.get(reverse("guest_thumb",args=[self.item.pk])).status_code,200)
        self.client.post(self.manage,{"action":"revoke"})
        self.assertEqual(guest.get(self.media).status_code,404)
        self.assertEqual(guest.get(url).status_code,404)

    def test_scope(self):
        url=self.create()
        guest=Client()
        guest.post(url,{"password":self.password})
        other=Gallery.objects.create(client=self.user,title="Segunda",visible=True)
        Presentation.objects.create(gallery=other)
        item=Asset.objects.create(gallery=other)
        self.assertEqual(guest.get(reverse("guest_media",args=[item.pk])).status_code,404)
        self.g.expires=timezone.now()-timedelta(hours=1)
        self.g.save()
        self.assertEqual(guest.get(url).status_code,404)
        self.assertEqual(guest.get(self.media).status_code,404)

    def test_limit(self):
        url=self.create()
        guest=Client()
        for _ in range(6):
            guest.post(url,{"password":"wrong"})
        self.assertEqual(guest.post(url,{"password":"wrong"}).status_code,429)

    def test_trash(self):
        url=reverse("preview",args=[self.item.pk])
        self.client.post(self.manage,dict(action="trash",assets=[self.item.pk]))
        self.assertEqual(self.owner.get(url).status_code,404)
        self.assertEqual(self.owner.get(reverse("archive",args=[self.g.pk])).status_code,404)
        self.assertEqual(self.owner.get("/portal/").context["projects"][0].total,0)
        self.assertFalse(self.g.assets.exists())
        self.client.post(self.manage,dict(action="restore",assets=[self.item.pk]))
        self.assertTrue(self.g.assets.get().favorite)
        self.assertEqual(self.owner.get(url).status_code,200)

    def test_look(self):
        original=self.item.original.read()
        self.client.post(self.manage,dict(action="look",palette="amber",watermark="Nexus Studios"))
        self.assertContains(self.owner.get(self.g.get_absolute_url()),'data-palette="amber"')
        def read(name):
            return b"".join(self.owner.get(reverse(name,args=[self.item.pk])).streaming_content)
        marked=read("preview")
        self.assertNotEqual(original,marked)
        self.assertEqual(marked,read("preview"))
        self.assertEqual(original,read("download"))
        self.client.post(self.manage,dict(action="look",palette="mono",watermark=""))
        self.assertEqual(original,read("preview"))

    def test_counts(self):
        self.client.get(reverse("studio_view",args=[self.g.pk]))
        self.owner.get(self.g.get_absolute_url())
        self.owner.get(reverse("download",args=[self.item.pk]))
        self.owner.get(reverse("archive",args=[self.g.pk]))
        prefs=Presentation.objects.get()
        self.assertEqual((prefs.views,prefs.guests,prefs.downloads),(1,0,2))

    def test_upload_order(self):
        self.assertEqual(self.client.post(self.upload,dict(photo=SimpleUploadedFile("bad.png",b"abc"))).status_code,400)
        result=self.client.post(self.upload,dict(photo=upload("151974.webp"),album="Fiesta"))
        pk=result.json()["id"]
        self.assertEqual(Asset.objects.get(pk=pk).album,"Fiesta")
        self.assertEqual(self.client.post(self.manage,dict(action="order",assets=[pk])).status_code,400)
        self.client.post(self.manage,dict(action="order",assets=[pk,self.item.pk]))
        self.assertEqual(self.g.assets.first().pk,pk)

    def test_permissions(self):
        self.assertEqual(self.owner.post(self.manage,dict(action="create")).status_code,403)
        self.assertEqual(self.owner.post(self.upload,{}).status_code,403)
        other=Gallery.objects.create(client=self.user,title="Otra")
        file=Asset.objects.create(gallery=other)
        self.assertEqual(self.client.post(self.manage,dict(action="trash",assets=[file.pk])).status_code,400)
        self.assertTrue(other.assets.exists())

    def test_finished_collection(self):
        self.g.due=timezone.localdate()
        self.g.save()
        self.assertContains(self.owner.get(self.g.get_absolute_url()),"Entrega prevista")
        self.g.stage="done"
        self.g.save()
        page=self.owner.get(self.g.get_absolute_url())
        self.assertNotContains(page,"Entrega prevista")
        for control in ("grid","filter","heart","feedback"):
            self.assertContains(page,f'id="{control}"')

    def test_visitor_collection_controls(self):
        guest=Client()
        url=self.create()
        guest.post(url,{"password":self.password})
        page=guest.get(url)
        self.assertContains(page,'id="grid"')
        for control in ("filter","heart","count"):
            self.assertNotContains(page,f'id="{control}"')

    def test_studio_collection_controls(self):
        page=self.client.get(reverse("studio_view",args=[self.g.pk]))
        self.assertContains(page,'id="filter"')
        self.assertNotContains(page,'id="heart"')
        self.assertNotContains(page,'class="zip"')
