import json
import os
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import httpx
from django.core.cache import cache
from django.core.management import call_command, CommandError
from django.test import TransactionTestCase, override_settings
from apps.accounts.models import User
from apps.ai.models import Engine
from apps.chats.models import Turn


@override_settings(SECURE_SSL_REDIRECT=False)
class RouterTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.root = User.objects.create_user("studio", is_staff=True, is_superuser=True)
        self.client.force_login(self.root)
        key = patch.dict(os.environ, OPENROUTER_API_KEY="fake-key-for-tests")
        key.start()
        self.addCleanup(key.stop)
        self.e = Engine.objects.create(provider="router", model="demo", enabled=True, premium=True, label="Test")
        self.data = dict(question="Guion para mi proyecto", engine=self.e.pk, profile="script", remote="yes")

    def test_access(self):
        self.assertNotContains(self.client.get("/ia/"), "fake-key-for-tests")
        self.assertEqual(self.client.post("/ia/enviar/", dict(self.data,remote="")).status_code,400)
        for role in ["admin","client","employee"]:
            self.client.force_login(User.objects.create_user(role, role=role))
            self.assertEqual(self.client.post("/ia/enviar/",self.data).status_code,404)

    def run_chat(self, response, **extra):
        real = httpx.AsyncClient
        def mock(req):
            self.payload = json.loads(req.content)
            return response
        with patch("apps.ai.providers.httpx.AsyncClient", side_effect=lambda **kw:real(transport=httpx.MockTransport(mock),**kw)):
            r=self.client.post("/ia/enviar/",dict(self.data,**extra))
            return [json.loads(s.decode()[6:]) for s in r.streaming_content]

    def test_payload(self):
        def ok():
            return httpx.Response(200,text='data: {"choices":[{"delta":{"content":"Escena 1"}}]}\n\ndata: [DONE]\n\n')
        events=self.run_chat(ok())
        self.assertEqual(events[-1]["status"],"done")
        self.assertIn("Sofía", self.payload["messages"][0]["content"])
        self.assertEqual(self.payload["provider"]["data_collection"],"deny")
        self.assertEqual(self.payload["reasoning"]["effort"],"high")
        self.assertNotIn("temperature",self.payload)
        self.assertEqual(Turn.objects.get().profile, "script")
        self.run_chat(ok(),thread=events[0]["id"])
        self.assertEqual(len(self.payload["messages"]),4)
        self.run_chat(ok(),thread=events[0]["id"],memory="off")
        self.assertEqual(len(self.payload["messages"]),2)

    def test_fallback_and_invalid_content(self):
        result=self.run_chat(httpx.Response(200,text='data: {"choices":[{"delta":{"content":"\\u0000"}}]}\n\ndata: [DONE]\n\n'))
        self.assertTrue(self.payload["provider"]["allow_fallbacks"])
        self.assertEqual(self.payload["provider"]["data_collection"],"deny")
        self.assertEqual(result[-1]["status"],"failed")
        self.assertEqual(Turn.objects.get().answer,"")

    def test_errors(self):
        result=self.run_chat(httpx.Response(402,text="private"))
        self.assertIn("Crédito",result[-1]["notice"])
        self.assertNotIn("private",str(result))
        result=self.run_chat(httpx.Response(200,text='data: {"choices":[{"delta":{"content":"Texto"},"finish_reason":"length"}]}\n\ndata: [DONE]\n\n'))
        self.assertEqual(result[-1]["status"],"failed")
        self.assertIn("límite",result[-1]["notice"])

    def test_setup(self):
        real=httpx.Client
        def respond(req):
            self.assertEqual(req.method,"GET")
            data = {"limit_remaining":5} if req.url.path.endswith("/key") else [
                {"id":"demo","name":"Opus","supported_parameters":["reasoning"]}]
            return httpx.Response(200,json={"data":data})
        output=StringIO()
        with TemporaryDirectory() as folder, self.settings(NEXUS_ROUTER_FILE=Path(folder)/"key.env"), patch.dict(os.environ,OPENROUTER_API_KEY=""),patch("apps.ai.management.commands.nexus_router.getpass",return_value="fake-key-for-tests"),patch("apps.ai.management.commands.nexus_router.httpx.Client",side_effect=lambda **kw:real(transport=httpx.MockTransport(respond),**kw)):
            with self.assertRaises(CommandError):
                call_command("nexus_router",modelo="unknown",stdout=output)
            self.assertFalse((Path(folder)/"key.env").exists())
            call_command("nexus_router",modelo="demo",stdout=output)
            self.assertTrue((Path(folder)/"key.env").exists())
            self.assertNotIn("fake-key",output.getvalue())
