import tempfile
from pathlib import Path
from django.test import Client,TestCase,override_settings
from django.urls import reverse
from apps.accounts.models import User
from apps.portal.models import Gallery,Asset,Cut
from tests.test_portfolio import upload


@override_settings(SECURE_SSL_REDIRECT=False)
class CinemaTests(TestCase):
    def setUp(self):
        self.enterContext(override_settings(MEDIA_ROOT=Path(self.enterContext(tempfile.TemporaryDirectory()))))
        self.u=User.objects.create_user("cine")
        self.client.force_login(self.u)
        self.studio=Client()
        self.studio.force_login(User.objects.create_superuser("montaje"))
        self.g=Gallery.objects.create(title="Festival",client=self.u,visible=True)
        self.v=Asset.objects.create(gallery=self.g,video=True,name="a.mp4",preview=upload("boda.mp4"),original=upload("boda.mp4"))
        self.url=reverse("cinema",args=[self.v.pk])
        self.cut=self.client.get(self.url).context["cut"]
        self.media=reverse("cinema_media",args=[self.v.pk,1,"main"])

    def post(self,action,**kwargs):
        return self.client.post(self.url,dict(action=action,cut=self.cut.pk,**kwargs))

    def test_range(self):
        data=Path(self.v.preview.path).read_bytes()
        for url in [self.media,reverse("preview",args=[self.v.pk])]:
            for value,expected in [("0-9",data[:10]),("-6",data[-6:]),("3-",data[3:])]:
                result=self.client.get(url,HTTP_RANGE="bytes="+value)
                self.assertEqual(result.status_code,206)
                self.assertEqual(b"".join(result.streaming_content),expected)
            self.assertEqual(self.client.get(url,HTTP_RANGE="bytes=80-2").status_code,416)
            self.assertEqual(self.client.head(url)["Accept-Ranges"],"bytes")

    def test_isolation(self):
        self.assertEqual(self.client.get(reverse("cinema_board")).status_code,403)
        self.assertEqual(self.post("replace").status_code,403)
        self.client.force_login(User.objects.create_user("otro"))
        self.assertEqual(self.client.get(self.media).status_code,404)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.client.force_login(self.u)
        self.g.visible=False
        self.g.save()
        self.assertEqual(self.client.get(self.media).status_code,404)
        self.assertEqual(self.post("approved").status_code,404)

    def test_decisions(self):
        self.assertEqual(self.post("changes").status_code,400)
        self.assertEqual(self.post("note",second=-1,text="x").status_code,400)
        self.assertEqual(self.post("note",second=2,text="Cortar aquí").status_code,302)
        self.assertEqual(self.post("changes").status_code,302)
        self.assertContains(self.studio.get(self.url),"Cortar aquí")
        self.assertContains(self.studio.get(reverse("cinema_board")),"Correcciones solicitadas")
        self.assertEqual(self.post("approved").status_code,409)

    def test_version(self):
        self.assertEqual(self.post("approved").status_code,302)
        self.assertEqual(self.studio.post(self.url,dict(action="replace",file=upload("evento.mp4"),cut=self.cut.pk)).status_code,302)
        self.assertEqual(self.post("changes").status_code,409)
        self.assertEqual(self.client.get(self.url).context["cut"].number,2)
        self.assertContains(self.client.get(self.url+"?v=1"),"Aprobado")
        self.assertEqual(self.client.get(self.url+"?v=99").status_code,404)

    def test_poster(self):
        self.assertEqual(self.studio.post(self.url,dict(action="poster",file=upload("151974.webp"),cut=self.cut.pk)).status_code,302)
        self.assertEqual(self.client.get(reverse("cinema_media",args=[self.v.pk,1,"poster"]))["Content-Type"],"image/webp")

    def test_counts(self):
        self.assertEqual(self.post("play").status_code,204)
        url=reverse("download",args=[self.v.pk])
        self.assertEqual(self.client.get(url).status_code,403)
        self.g.download=True
        self.g.save()
        self.assertEqual(self.client.get(url).status_code,200)
        self.cut.refresh_from_db()
        self.assertEqual((self.cut.plays,self.cut.downloads),(1,1))

    def test_prepare(self):
        from preparar_cine import prepare
        prepare(self.cut)
        self.assertEqual(self.cut.quality,"1280 × 720")
        self.assertTrue(self.cut.poster)
        self.assertGreater(self.cut.duration,0)
