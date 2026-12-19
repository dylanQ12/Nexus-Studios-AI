from django.test import Client,TestCase,override_settings
from django.core.cache import cache
from apps.accounts.models import User
from apps.safety.models import Factor,Device
import pyotp


@override_settings(SECURE_SSL_REDIRECT=False,PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SafetyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user=User.objects.create_superuser(username="root8",password="testonly")
        self.client.force_login(self.user)

    def enable(self):
        self.client.post("/seguridad/",{"action":"begin","password":"testonly"})
        page=self.client.get("/seguridad/")
        self.key=page.context["key"]
        self.otp=pyotp.TOTP(self.key).now()
        r=self.client.post("/seguridad/",{"action":"enable","code":self.otp})
        self.assertContains(r,"Guarda tus códigos")
        self.assertIn("no-store",r["Cache-Control"])
        self.codes=r.context["codes"]
        self.assertNotIn(self.key.encode(),bytes(Factor.objects.get().secret))
        self.assertNotIn(self.codes[0],Factor.objects.get().recovery)

    def test_otp_and_backup(self):
        self.enable()
        c=Client()
        c.post("/admin/login/",{"username":"root8","password":"testonly"})
        for path in ["/admin/","/finanzas/","/google/","/panel/","/ia/","/seguridad/"]:
            self.assertEqual(c.get(path).url,"/seguridad/verificar/")
        self.assertContains(c.post("/seguridad/verificar/",{"code":self.otp}),"ya utilizado")
        self.assertEqual(c.post("/seguridad/verificar/",{"code":self.codes[0]}).status_code,302)
        self.assertEqual(c.get("/admin/").status_code,200)
        c.logout()
        c.force_login(self.user)
        self.assertContains(c.post("/seguridad/verificar/",{"code":self.codes[0]}),"ya utilizado")
        self.assertEqual(c.post("/seguridad/verificar/",{"code":self.codes[1]}).status_code,302)
        self.assertEqual(c.get("/panel/").status_code,200)

    def test_remote(self):
        c=Client()
        c.force_login(self.user)
        c.get("/panel/")
        remote=Device.objects.get().pk
        self.client.post(f"/seguridad/cerrar/{remote}/")
        self.assertEqual(c.get("/panel/").url,"/acceso/")
        self.assertEqual(self.client.get("/panel/").status_code,200)

    def test_isolated(self):
        c=Client()
        c.force_login(User.objects.create_user("other"))
        c.get("/seguridad/")
        remote=Device.objects.get().pk
        self.assertEqual(self.client.post(f"/seguridad/cerrar/{remote}/").status_code,404)
        self.assertEqual(c.get("/seguridad/").status_code,200)

    def test_password_disable(self):
        self.enable()
        c=Client()
        c.force_login(self.user)
        self.client.post("/seguridad/",{"action":"disable","password":"bad","code":self.codes[0]})
        self.assertTrue(Factor.objects.exists())
        self.client.post("/seguridad/",{"action":"disable","password":"testonly","code":self.codes[0]})
        self.assertFalse(Factor.objects.exists())
        self.assertEqual(c.get("/admin/").url,"/acceso/")

    def test_access_limits(self):
        self.enable()
        c=Client()
        c.force_login(self.user)
        for i in range(8):
            c.post("/seguridad/verificar/",{"code":"xxx"})
        self.assertContains(c.post("/seguridad/verificar/",{"code":self.codes[0]}),"cinco minutos")
        self.assertEqual(c.get("/admin/").url,"/seguridad/verificar/")

    def test_headers(self):
        r=self.client.get("/seguridad/")
        self.assertIn("frame-ancestors 'none'",r["Content-Security-Policy"])
        self.assertIn("no-store",r["Cache-Control"])
        self.assertNotContains(r,"data:image/png")
