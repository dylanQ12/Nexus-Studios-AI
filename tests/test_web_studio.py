from pathlib import Path
from tempfile import TemporaryDirectory
from django.test import TestCase, override_settings, Client
from django.urls import reverse
from apps.accounts.models import User
from apps.public_site.editor import DEFAULT
from apps.portfolio.models import Brand, WebDraft
from apps.public_site.models import Inquiry
from apps.services.models import Service, Package
from tests.test_portfolio import upload


@override_settings(SECURE_SSL_REDIRECT=False)
class WebStudioTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("editor"))
        self.edit=reverse("web_editor")
        self.preview=reverse("web_preview")
        self.form={k:v for k,v in DEFAULT.items() if k!="faq"}
        self.form.update({"faq-TOTAL_FORMS":"2","faq-INITIAL_FORMS":"0",
                          "faq-0-question":"¿Cuándo?", "faq-0-answer":"Hoy",
                          "faq-0-ORDER":"2","faq-1-question":"¿Cómo?",
                          "faq-1-answer":"En línea","faq-1-ORDER":"1",
                          "revision":0,"action":"publish","line1":"Mi portada"})

    def test_private(self):
        for role in ("client","employee","admin"):
            self.client.force_login(User.objects.create_user(role,role=role))
            self.assertEqual(self.client.post(self.edit,self.form).status_code,403)
            self.assertEqual(self.client.get(self.preview).status_code,403)
        self.assertFalse(WebDraft.objects.exists())

    def test_preview_and_publish(self):
        self.assertContains(self.client.get(self.edit),"Guardar borrador")
        self.assertRedirects(self.client.post(self.edit,dict(self.form,action="preview")),self.preview)
        draft=self.client.get(self.preview)
        self.assertContains(draft,"Mi portada")
        self.assertContains(draft,"noindex")
        self.assertIn("no-store",draft["Cache-Control"])
        self.assertNotContains(Client().get("/"),"Mi portada")
        self.assertRedirects(self.client.post(self.edit,dict(self.form,revision=1)),self.edit)
        page=Client().get("/")
        self.assertContains(page,"Mi portada")
        self.assertLess(page.content.index("¿Cómo?".encode()),page.content.index("¿Cuándo?".encode()))
        self.assertFalse(WebDraft.objects.get().data)

    def test_concurrent(self):
        self.client.post(self.edit,dict(self.form,action="save"))
        self.assertContains(self.client.post(self.edit,dict(self.form,line1="Otro")),"Otra pestaña")
        self.assertFalse(Brand.objects.exists())
        self.assertEqual(WebDraft.objects.get().data["line1"],"Mi portada")

    def test_validation(self):
        page=self.client.post(self.edit,dict(self.form,instagram="http://example.org",phone="abc"))
        self.assertContains(page,"Usa un enlace HTTPS")
        self.assertContains(page,"15 dígitos")
        self.assertFalse(Brand.objects.exists())

    def test_hidden_contact(self):
        service=Service.objects.create(name="Pruebas",summary="Demo")
        self.client.post(self.edit,dict(self.form,contacto_show=False))
        page=Client().get("/")
        self.assertNotContains(page,'href="#contacto"')
        self.assertNotContains(page,'id="contacto"')
        self.assertRedirects(Client().post("/cotizar/",dict(name="Ana",email="ana@example.com",
            service=service.pk,message="Pedido")),"/")
        self.assertFalse(Inquiry.objects.exists())

    def test_menu_and_plans(self):
        service=Service.objects.create(name="Serie",summary="Demo")
        package=Package.objects.create(name="Prueba",service=service,visible=True)
        self.client.post(self.edit,dict(self.form,servicios_show=False,obra_show=False,
            preguntas_nav=True,preguntas_order=1,ai=False,estudio_nav=False))
        with self.assertNumQueries(3):
            page=Client().get("/")
        self.assertNotContains(page,'href="#obra"')
        self.assertNotContains(page,'href="#estudio"')
        self.assertNotContains(page,'href="#servicios"')
        self.assertContains(page,'href="#preguntas"')
        self.assertEqual(page.context["blocks"][0]["key"],"preguntas")
        self.assertEqual(page.context["plan_map"][str(package.pk)],str(service.pk))

    def test_social(self):
        self.client.post(self.edit,dict(self.form,phone="593990000000",title="<b>Título</b>",
            instagram="https://example.org/nexus"))
        page=Client().get("/")
        self.assertContains(page,"https://wa.me/593990000000")
        self.assertContains(page,"https://example.org/nexus")
        self.assertContains(page,"&lt;b&gt;Título&lt;/b&gt;")

    def test_images_preserved(self):
        with TemporaryDirectory() as root,override_settings(MEDIA_ROOT=Path(root)):
            self.client.post(reverse("admin:portfolio_brand_add"),
                dict(portrait=upload("151974.webp"),social=upload("poster.jpg"),_save="Guardar"))
            brand=Brand.objects.get()
            self.client.post(self.edit,self.form)
            page=Client().get("/")
            for url in (brand.studio_image,brand.share_image):
                self.assertTrue(url)
                self.assertContains(page,url)
                self.assertEqual(Client().get(url).status_code,200)
            self.client.post(reverse("admin:portfolio_brand_change",args=[1]),
                             {"social-clear":"on","_save":"Guardar"})
            self.assertEqual(Client().get(brand.share_image).status_code,404)
            self.assertContains(Client().get("/"),"Mi portada")

    def test_discard(self):
        self.client.post(self.edit,self.form)
        self.client.post(self.edit,dict(self.form,action="save",revision=1,line1="Prueba"))
        self.client.post(self.edit,dict(action="discard",revision=1))
        self.assertTrue(WebDraft.objects.get().data)
        self.client.post(self.edit,dict(action="discard",revision=2))
        self.assertFalse(WebDraft.objects.get().data)
        self.assertContains(self.client.get(self.preview),"Mi portada")

    def test_delete_faq(self):
        self.client.post(self.edit,{**self.form,"faq-0-DELETE":"on","faq-1-DELETE":"on","preguntas_nav":True})
        self.assertEqual(Brand.objects.get().page["faq"],[])
        self.assertNotContains(Client().get("/"),'href="#preguntas"')
