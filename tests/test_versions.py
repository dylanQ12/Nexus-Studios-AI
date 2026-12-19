import json
from unittest.mock import patch

from django.core.cache import cache
from django.test import TransactionTestCase, override_settings
from apps.accounts.models import User
from apps.ai.models import Engine
from apps.chats.models import Thread, Turn, Usage


@override_settings(SECURE_SSL_REDIRECT=False)
class Versions(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.client.force_login(User.objects.create_user("editor"))
        self.model = Engine.objects.create(provider="studio", model="mock", label="Demo", enabled=True, customers=True)
        self.sent = []

        async def stream(engine, messages, meta):
            self.sent.append([m["content"] for m in messages[1:]])
            yield "Toma " + str(len(self.sent))

        mock = patch("apps.ai.providers.stream", new=stream)
        mock.start()
        self.addCleanup(mock.stop)
        self.a = self.ask("Inicio")
        self.thread = self.a["id"]
        self.url = f"/ia/hilo/{self.thread}/"
        self.b = self.ask("Medio")
        self.c = self.ask("Final")

    def ask(self, q, **options):
        r = self.client.post("/ia/enviar/", dict(question=q, thread=getattr(self, "thread", ""),
                                                 engine=self.model.pk, **options))
        self.assertEqual(r.status_code, 200)
        events = [json.loads(chunk.decode()[6:]) for chunk in r.streaming_content]
        self.assertEqual(events[-1]["status"], "done")
        return events[0]

    def test_edit_and_restore(self):
        edit = self.ask("Versión nueva", revise=self.b["pk"])
        self.assertEqual(self.sent[-1], ["Inicio", "Toma 1", "Versión nueva"])
        items = self.client.get(self.url).json()["items"]
        self.assertEqual(len(items), 2)
        self.assertEqual(items[-1]["versions"], [self.b["pk"], edit["pk"]])
        r = self.client.post(self.url, {"action":"version","turn":self.b["pk"]})
        self.assertEqual(r.json()["tip"], self.c["pk"])
        self.ask("Otra toma")
        self.assertNotIn("Versión nueva", self.sent[-1])
        self.assertIn("Final", self.sent[-1])

    def test_regenerate_and_delete(self):
        self.ask("Inicio", revise=self.a["pk"])
        self.assertEqual(self.sent[-1], ["Inicio"])
        self.assertEqual(len(self.client.get(self.url).json()["items"]), 1)
        self.client.post(self.url, {"action":"delete"})
        self.assertFalse(Thread.objects.exists())
        self.assertFalse(Turn.objects.exists())
        self.assertEqual(Usage.objects.count(),4)

    def test_invalid_branch(self):
        data = {"thread":self.thread, "question":"Otro"}
        for revision in ["bad", "9999999999999999999"]:
            self.assertEqual(self.client.post("/ia/enviar/",dict(data,revise=revision)).status_code,404)
        self.assertEqual(self.client.post("/ia/enviar/",dict(data,tip=self.a["pk"])).status_code,409)
        self.client.force_login(User.objects.create_user("other"))
        self.assertEqual(self.client.post(self.url,{"action":"version","turn":self.a["pk"]}).status_code,404)
        self.assertEqual(self.client.post("/ia/enviar/",dict(data,revise=self.b["pk"])).status_code,404)
