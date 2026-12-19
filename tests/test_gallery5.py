from io import BytesIO
from zipfile import ZipFile
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import timedelta
from django.core.files.base import ContentFile
from django.test import TestCase,override_settings
from django.urls import reverse
from django.utils import timezone
from apps.accounts.models import User
from apps.portal.models import Gallery,Asset
from tests.test_portfolio import upload


@override_settings(SECURE_SSL_REDIRECT=False)
class GalleryTests(TestCase):
    def setUp(self):
        self.enterContext(override_settings(MEDIA_ROOT=Path(self.enterContext(TemporaryDirectory()))))
        self.root=User.objects.create_superuser("root")
        self.owner=User.objects.create_user("owner")
        self.gallery=Gallery.objects.create(title="Sol",client=self.owner,visible=True,download=True)
        self.assets=[Asset.objects.create(gallery=self.gallery,album=album,name="foto.webp",favorite=n<2,
                original=ContentFile(bytes([n]),name="foto.webp"),preview=upload("151974.webp"))
                for n,album in enumerate(["Fiesta","Retrato","Fiesta"])]
        self.pk=self.assets[0].pk
        self.view=reverse("studio_view",args=[self.gallery.pk])
        self.media=reverse("studio_media",args=[self.pk])
        self.assign=reverse("assign_album",args=[self.gallery.pk])
        self.client.force_login(self.root)

    def test_review(self):
        self.gallery.visible=False
        self.gallery.save()
        self.assertRedirects(self.client.get(self.gallery.get_absolute_url()),self.view)
        page=self.client.get(self.view)
        self.assertContains(page,"Solo lectura · Oculta")
        self.assertContains(page,self.media)
        self.assertNotContains(page,"/portal/favorito/")
        self.assertNotContains(page,"Descargar todo")
        self.assertIn("no-store",self.client.get(self.media)["Cache-Control"])
        self.assertEqual(self.client.post(reverse("favorite",args=[self.pk]),{"set":"0"}).status_code,403)
        self.assertTrue(Asset.objects.get(pk=self.pk).favorite)

    def test_expired(self):
        self.gallery.expires=timezone.now()-timedelta(minutes=5)
        self.gallery.save()
        self.assertContains(self.client.get(self.view),"Vencida")
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.gallery.get_absolute_url()).status_code,404)

    def test_roles(self):
        for role in ("employee","admin","client"):
            self.client.force_login(User.objects.create_user(role,role=role))
            for path in [self.view,self.media,reverse("studio_thumb",args=[self.pk])]:
                self.assertEqual(self.client.get(path).status_code,403)
            self.assertEqual(self.client.post(self.assign,{"assets":[self.pk],"album":"Otro"}).status_code,403)
            self.assertIn(self.client.get(self.gallery.get_absolute_url()).status_code,[403,404])

    def test_album(self):
        other=Gallery.objects.create(title="Otra",client=self.owner)
        item=Asset.objects.create(gallery=other)
        self.client.post(self.assign,dict(assets=[self.pk,item.pk],album="Otro"))
        self.assertEqual(Asset.objects.get(pk=self.pk).album,"Fiesta")
        self.client.post(self.assign,dict(assets=[self.pk],album="Otro"))
        self.assertEqual(Asset.objects.get(pk=self.pk).album,"Otro")
        self.client.post(self.assign,dict(assets=[self.pk],album=""))
        self.assertEqual(Asset.objects.get(pk=self.pk).album,"")

    def test_archive(self):
        self.client.force_login(self.owner)
        path=reverse("archive",args=[self.gallery.pk])
        for suffix,count in [("?album=Fiesta",2),("?album=Fiesta&favoritas=1",1)]:
            response=self.client.get(path+suffix)
            with ZipFile(BytesIO(b"".join(response.streaming_content))) as z:
                self.assertEqual(len(z.namelist()),count)
                self.assertNotIn(bytes([1]),[z.read(name) for name in z.namelist()])
        self.assertEqual(self.client.get(path+"?album=Nada").status_code,404)

    def test_invalid_favorite_and_missing_file(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(reverse("favorite",args=[self.pk]),{}).status_code,400)
        self.assets[0].original.delete(save=False)
        self.assertEqual(self.client.get(reverse("archive",args=[self.gallery.pk])).status_code,404)

    def test_batch(self):
        self.client.post(reverse("studio_edit",args=[self.gallery.pk]),dict(title="Sol",stage="edit",
            batch_album="Baile",batch=upload("151974.webp")))
        self.assertEqual(self.gallery.assets.filter(album="Baile").count(),1)

    def test_video(self):
        Asset.objects.filter(pk=self.pk).update(video=True)
        self.assertEqual(self.client.get(self.media)["Content-Type"],"video/mp4")

    def test_editor_initial_values(self):
        self.gallery.date=timezone.localdate()
        self.gallery.stage="review"
        self.gallery.save()
        page=self.client.get(reverse("studio_edit",args=[self.gallery.pk]))
        self.assertFalse(page.context["form"].is_bound)
        self.assertContains(page,'value="Sol"')
        self.assertContains(page,'value="review" selected')
        self.assertContains(page,self.gallery.date.isoformat())
        self.assertNotContains(page,"Este campo es obligatorio")
