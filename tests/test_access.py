from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from apps.accounts.models import User


@override_settings(SECURE_SSL_REDIRECT=False, PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.client_user = User.objects.create_user("cliente", password="solo_para_test")
        cls.employee = User.objects.create_user("empleado", role="employee")
        cls.admin = User.objects.create_user("administrador", role="admin")
        cls.root = User.objects.create_superuser("root", password="solo_para_test")

    def setUp(self):
        cache.clear()

    def test_health(self):
        self.assertEqual(self.client.get("/health/").json(), {"status": "ok"})

    def test_anonymous(self):
        for url in ["/portal/", "/panel/", "/panel/equipo/", "/clave/"]:
            self.assertRedirects(self.client.get(url), "/acceso/?next=" + url)

    def test_access_matrix(self):
        for user, expected in [(self.client_user, [200,403,403,302]),
                               (self.employee, [403,200,403,302]),
                               (self.admin, [403,200,200,302]),
                               (self.root, [403,200,200,200])]:
            self.client.force_login(user)
            for url, code in zip(["/portal/", "/panel/", "/panel/equipo/", "/admin/"], expected):
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, code)

    def test_admin_creates_user(self):
        self.client.force_login(self.root)
        url = "/admin/accounts/user/add/"
        self.assertEqual(self.client.get(url).status_code, 200)
        data = dict(username="nuevo", role="employee", password1="sample-Test!97473",
                    password2="sample-Test!97473", usable_password="true")
        self.assertEqual(self.client.post(url, data).status_code, 302)
        user = User.objects.get(username="nuevo")
        self.assertTrue(user.check_password(data["password1"]))
        self.assertEqual(self.client.get(f"/admin/accounts/user/{user.pk}/change/").status_code, 200)

    def test_team_excludes_clients(self):
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get("/panel/equipo/"), ">cliente ")

    def test_login_logout(self):
        response = self.client.post("/acceso/", dict(username="cliente",password="solo_para_test",
                                    next="https://example.com/"), follow=True)
        self.assertEqual(response.request["PATH_INFO"], "/portal/")
        self.assertEqual(self.client.get("/salir/").status_code, 405)
        self.assertRedirects(self.client.post("/salir/"), "/acceso/")
        self.assertEqual(self.client.get("/portal/").status_code, 302)

    def test_csrf(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post("/acceso/").status_code, 403)

    def test_bad_password(self):
        self.assertContains(self.client.post("/acceso/", dict(username="cliente", password="mal")), "Revisa tu usuario")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_throttle(self):
        for _ in range(15):
            self.client.post("/acceso/", {})
        self.assertEqual(self.client.post("/acceso/", {}).status_code, 429)

    def test_change_password(self):
        self.client.force_login(self.client_user)
        new = "Another-Test!18474"
        response = self.client.post("/clave/", dict(old_password="solo_para_test",
                                    new_password1=new, new_password2=new))
        self.assertRedirects(response, "/clave/lista/")
        self.client_user.refresh_from_db()
        self.assertTrue(self.client_user.check_password(new))
