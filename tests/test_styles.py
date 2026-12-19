from django.test import TestCase, Client, override_settings
from apps.public_site.editor import DEFAULT
from apps.portfolio.models import PageVersion, WebDraft
from apps.accounts.models import User


@override_settings(SECURE_SSL_REDIRECT=False)
class StylesTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("mario"))
        self.path="/panel/web/"
        self.data={k:v for k,v in DEFAULT.items() if k!="faq"}
        self.data.update({"faq-TOTAL_FORMS":0,"faq-INITIAL_FORMS":0,"revision":0,
                          "palette":"pine","display":"serif","scale":"compact","action":"publish"})

    def test_styles_and_restore(self):
        self.assertRedirects(self.client.post(self.path,self.data),self.path)
        with self.assertNumQueries(4):
            page=Client().get("/")
        self.assertContains(page,'data-palette="pine" data-display="serif" data-scale="compact"')
        version=PageVersion.objects.get()
        self.assertEqual(version.archived_by,"mario")
        self.assertContains(self.client.get(f"{self.path}version/{version.pk}/"),'data-palette="nexus"')
        self.client.post(self.path,dict(action="restore",version=version.pk,revision=1))
        self.assertContains(self.client.get(self.path+"vista/"),'data-palette="nexus"')
        self.assertContains(Client().get("/"),'data-palette="pine"')

    def test_draft_protection(self):
        self.client.post(self.path,self.data)
        pk=PageVersion.objects.get().pk
        self.client.post(self.path,dict(action="restore",version=pk,revision=0))
        self.assertFalse(WebDraft.objects.get().data)
        self.client.post(self.path,dict(self.data,revision=1,action="save",palette="mono"))
        self.client.post(self.path,dict(action="restore",version=pk,revision=2))
        self.assertEqual(WebDraft.objects.get().data["palette"],"mono")

    def test_validation(self):
        self.client.post(self.path,dict(self.data,display="external",palette="unknown"))
        self.assertFalse(WebDraft.objects.exists())

    def test_duplicates(self):
        self.client.post(self.path,self.data)
        self.client.post(self.path,dict(self.data,revision=1))
        self.assertEqual(PageVersion.objects.count(),1)

    def test_access(self):
        self.client.post(self.path,self.data)
        pk=PageVersion.objects.get().pk
        self.client.force_login(User.objects.create_user("admin",role="admin"))
        self.assertEqual(self.client.get(f"{self.path}version/{pk}/").status_code,403)
        self.assertEqual(self.client.post(self.path,dict(action="restore",version=pk,revision=1)).status_code,403)
