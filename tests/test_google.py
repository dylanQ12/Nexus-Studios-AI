from datetime import date
from unittest.mock import patch
from urllib.parse import urlparse,parse_qs
import os
import httpx
from cryptography.fernet import Fernet
from django.test import TestCase,override_settings,Client
from apps.accounts.models import User
from apps.portal.models import Gallery
from apps.integrations.models import Connection,Link
from apps.integrations import google


@override_settings(SECURE_SSL_REDIRECT=False)
class GoogleTests(TestCase):
    def setUp(self):
        self.a=User.objects.create_user("ana")
        self.b=User.objects.create_user("bea")
        self.su=User.objects.create_user("coord",role="admin")
        self.g=Gallery.objects.create(client=self.a,title="Demo",visible=True,date=date(2026,12,31))
        self.client.force_login(self.a)
        self.path=f"/google/proyecto/{self.g.pk}/"
        self.key=Fernet.generate_key()
        env=patch.dict(os.environ,NEXUS_GOOGLE_ID="demo",NEXUS_GOOGLE_SECRET="secret",NEXUS_GOOGLE_KEY=self.key.decode())
        env.start()
        self.addCleanup(env.stop)
        mock=patch("apps.integrations.google.httpx.request")
        self.request=mock.start()
        self.addCleanup(mock.stop)

    def linked(self,owner):
        return Connection.objects.create(owner=owner,secret=Fernet(self.key).encrypt(b"demo"),drive=owner.manager,agenda=True)

    def resp(self,status=200,**data):
        return httpx.Response(status,json=data,request=httpx.Request("POST",google.TOKEN))

    def test_consent(self):
        r=self.client.post("/google/conectar/",{"agenda":"on"})
        args=parse_qs(urlparse(r.url).query)
        self.assertEqual(args["scope"],[google.AGENDA])
        self.assertEqual(args["code_challenge_method"],["S256"])
        self.assertNotIn("client_secret",args)
        self.request.return_value=self.resp(refresh_token="credential",scope=google.AGENDA)
        query={"state":args["state"][0],"code":"foo"}
        self.assertEqual(self.client.get("/google/retorno/",query).status_code,302)
        c=Connection.objects.get()
        self.assertEqual(Fernet(self.key).decrypt(bytes(c.secret)),b"credential")
        self.assertFalse(c.drive)
        self.assertEqual(self.client.get("/google/retorno/",query).status_code,403)
        self.assertEqual(self.request.call_count,1)

    def test_bad_state(self):
        self.client.post("/google/conectar/",{"agenda":"on"})
        self.assertEqual(self.client.get("/google/retorno/?state=wrong&code=x").status_code,403)
        self.request.assert_not_called()

    def test_isolation(self):
        self.linked(self.b)
        self.client.force_login(self.b)
        self.assertNotContains(self.client.get("/google/"),"Demo")
        self.assertEqual(self.client.post(self.path+"event/").status_code,404)
        self.assertEqual(self.client.post("/google/conectar/",{"drive":"1"}).status_code,302)
        self.client.force_login(self.a)
        self.assertEqual(self.client.post("/google/conectar/",{"drive":"1"}).status_code,403)
        self.linked(self.a)
        self.assertEqual(self.client.post(self.path+"folder/").status_code,403)
        self.g.visible=False
        self.g.save()
        self.assertEqual(self.client.post(self.path+"event/").status_code,404)
        self.client.force_login(User.objects.create_user("team",role="employee"))
        self.assertEqual(self.client.get("/google/").status_code,403)
        self.request.assert_not_called()

    def test_dates(self):
        self.linked(self.a)
        token=self.resp(access_token="t")
        self.request.side_effect=[token,self.resp(id="calendar@example.com"),self.resp(),token,self.resp(409),self.resp()]
        self.client.post(self.path+"delivery/")
        self.request.assert_not_called()
        self.client.post(self.path+"event/")
        first=self.request.call_args.kwargs["json"]
        self.assertEqual(first["end"]["date"],"2027-01-01")
        self.assertNotIn("attendees",first)
        self.g.date=date(2027,2,3)
        self.g.save()
        self.client.post(self.path+"event/")
        self.assertEqual(self.request.call_args.args[0],"PATCH")
        self.assertTrue(self.request.call_args.args[1].endswith(first["id"]))
        self.assertEqual(Link.objects.get().event,self.g.date)

    def test_drive_retry(self):
        self.client.force_login(self.su)
        self.linked(self.su)
        token=self.resp(access_token="t")
        self.request.side_effect=[token,self.resp(ids=["file42"]),self.resp(503),token,self.resp(409),
                                  self.resp(mimeType="application/vnd.google-apps.folder",trashed=False)]
        self.client.post(self.path+"folder/")
        self.assertFalse(Link.objects.get().ready)
        self.client.post(self.path+"folder/")
        self.assertContains(self.client.get("/google/"),"drive/folders/file42")
        self.assertEqual(self.request.call_args_list[4].kwargs["json"]["id"],"file42")

    def test_disconnect(self):
        self.linked(self.a)
        self.request.return_value=self.resp(503)
        self.assertContains(self.client.post("/google/desconectar/",follow=True),"acceso local")
        self.assertFalse(Connection.objects.exists())

    def test_guard(self):
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.a)
        self.assertEqual(c.post("/google/conectar/",{"agenda":"1"}).status_code,403)
        self.assertEqual(self.client.get(self.path+"event/").status_code,405)
        with patch.dict(os.environ,NEXUS_GOOGLE_KEY=""):
            self.assertContains(self.client.get("/google/"),"Sin configurar")
            self.client.post("/google/conectar/",{"agenda":"1"})
        self.request.assert_not_called()
