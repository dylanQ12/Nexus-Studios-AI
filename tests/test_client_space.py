from datetime import timedelta
from io import BytesIO
from PIL import Image
from django.test import TestCase,override_settings
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from apps.accounts.models import User
from apps.portal.models import Gallery,Asset,ClientSpace
from apps.dashboard.models import Production
from apps.billing.models import Quote,Entry
from apps.portal.client import overview
from tests.test_portfolio import upload


@override_settings(SECURE_SSL_REDIRECT=False)
class SpaceTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user("persona")
        self.other=User.objects.create_user("otra")
        self.client.force_login(self.user)
        self.today=timezone.localdate()
        self.g=Gallery.objects.create(title="Atardecer",client=self.user,visible=True,
            download=True,date=self.today,due=self.today)
        self.file=Asset.objects.create(gallery=self.g,name="imagen")
        self.path="/portal/"

    def test_calendar(self):
        page=self.client.get(self.path+"?mes=invalido")
        self.assertEqual(len(page.context["listing"]),2)
        self.assertContains(page,'id="date-'+str(self.today.day)+'"',count=1)
        self.g.stage="done"
        self.g.save()
        page=self.client.get(self.path)
        self.assertEqual(len(page.context["listing"]),1)
        self.assertEqual(page.context["pending"],0)

    def test_restricted(self):
        self.g.expires=timezone.now()-timedelta(seconds=3)
        self.g.save()
        Gallery.objects.create(client=self.other,title="Externo",visible=True)
        page=self.client.get(self.path)
        self.assertNotContains(page,"Atardecer")
        self.assertNotContains(page,"Externo")
        for key in ("alerts","projects","ready","listing"):
            self.assertFalse(page.context[key])

    def test_visibility(self):
        production=Production.objects.create(project=self.g,photos=50,photos_done=15)
        self.assertNotContains(self.client.get(self.path),"15 de 50")
        production.published=True
        production.save()
        self.assertContains(self.client.get(self.path),"15 de 50")
        self.file.removed=True
        self.file.save()
        self.assertFalse(self.client.get(self.path).context["ready"])

    def test_profile(self):
        self.client.post(self.path,dict(nickname="Ana",photo=upload("151974.webp"),role="admin"))
        self.assertContains(self.client.get(self.path),"Ana")
        self.user.refresh_from_db()
        self.assertFalse(self.user.internal)
        photo=self.client.get("/portal/perfil/foto/")
        self.assertEqual(Image.open(BytesIO(photo.content)).size,(240,240))
        self.assertIn("no-store",photo["Cache-Control"])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get("/portal/perfil/foto/").status_code,404)
        self.client.force_login(self.user)
        self.client.post(self.path,dict(remove="on"))
        self.assertEqual(self.client.get("/portal/perfil/foto/").status_code,404)

    def test_invalid_image(self):
        page=self.client.post(self.path,dict(photo=SimpleUploadedFile("a.png",b"broken")))
        self.assertTrue(page.context["form"].errors)
        self.assertFalse(ClientSpace.objects.exists())

    def test_read(self):
        data=self.client.get(self.path).context
        self.client.post("/portal/avisos/leidos/",{"seen":data["keys"]})
        self.assertFalse(self.client.get(self.path).context["unread"])
        self.g.stage="edit"
        self.g.save()
        self.assertEqual(len(self.client.get(self.path).context["unread"]),1)

    def test_money(self):
        def quote(client,state,service):
            return Quote.objects.create(client=client,actor=self.other,name="Persona",identity="cf",service=service,
                details="x",price=110,discount=10,rate=15,valid=self.today,state=state)
        sale=quote(self.user,"sale","Boda")
        quote(self.user,"open","Plan")
        quote(self.user,"void","Anulada")
        quote(self.other,"sale","Confidencial")
        for kind,amount in [("pay",30),("credit",5)]:
            Entry.objects.create(quote=sale,kind=kind,amount=amount,actor=self.other,note="x")
        page=self.client.get(self.path)
        self.assertNotContains(page,"Confidencial")
        self.assertEqual(page.context["paid"],30)
        self.assertEqual(page.context["balance"],80)
        self.assertEqual(len(page.context["docs"]),2)

    def test_budget(self):
        for i in range(9):
            Gallery.objects.create(client=self.user,visible=True,title=str(i))
        with self.assertNumQueries(3):
            overview(self.user)

    def test_client_cover(self):
        self.assertNotContains(self.client.get(self.path),"↗")
        self.assertNotContains(self.client.get(self.path),'/portal/miniatura/')
        self.file.preview="private/test.webp"
        self.file.save()
        page=self.client.get(self.path)
        self.assertContains(page,f"/portal/vista/{self.file.pk}/")
        self.assertContains(page,f"/portal/miniatura/{self.file.pk}/")
        self.assertNotContains(page,"private/test.webp")

    def test_favorites_shortcut(self):
        self.file.favorite=True
        self.file.save()
        self.assertContains(self.client.get(self.path),"?favoritas=1")
        self.g.download=False
        self.g.save()
        self.assertNotContains(self.client.get(self.path),"?favoritas=1")

    def test_day_and_bounds(self):
        self.assertContains(self.client.get(self.path),'aria-current="date"',count=1)
        self.assertNotContains(self.client.get(self.path+"?mes=1900-01"),"Mes anterior")
        self.assertNotContains(self.client.get(self.path+"?mes=2100-12"),"Mes siguiente")

    def test_keep_month(self):
        page=self.client.get(self.path)
        reply=self.client.post("/portal/avisos/leidos/?mes=2027-02",{"seen":page.context["keys"]})
        self.assertEqual(reply.url,"/portal/?mes=2027-02#news")
        reply=self.client.post(self.path+"?mes=2027-02",{"nickname":"Isa"})
        self.assertEqual(reply.url,"/portal/?mes=2027-02#profile")
        self.assertEqual(self.client.delete(self.path).status_code,405)

    def test_priority(self):
        read=self.client.get(self.path).context["keys"]
        self.client.post("/portal/avisos/leidos/",{"seen":read})
        Gallery.objects.create(title="Final",client=self.user,visible=True,stage="done")
        page=self.client.get(self.path)
        self.assertEqual(page.context["projects"][0],self.g)
        self.assertEqual(page.context["alerts"][0]["label"],"Final")
