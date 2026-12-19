import json
import os
from unittest.mock import patch

import httpx
from django.core.cache import cache
from django.test import Client, TransactionTestCase, override_settings

from apps.accounts.models import User
from apps.ai.models import Engine
from apps.chats.models import Thread, Turn, Usage
from apps.chats.rendering import render_answer
from apps.knowledge.models import Article
from apps.portal.models import Gallery


@override_settings(SECURE_SSL_REDIRECT=False)
class ChatTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.a=User.objects.create_user("ana")
        self.b=User.objects.create_user("bea")

    def ask(self,q,**kw):
        res=self.client.post("/ia/enviar/",dict(question=q,**kw))
        self.assertEqual(res.status_code,200)
        return [json.loads(s.decode()[6:]) for s in res.streaming_content]

    def test_public(self):
        for active,public in [(True,False),(False,True)]:
            Article.objects.create(title="montaje",body="oculto",active=active,public=public)
        self.assertNotIn("oculto",self.ask("montaje")[-1]["html"])
        self.assertFalse(Thread.objects.exists())
        self.a.role="admin"
        self.a.save()
        self.client.force_login(self.a)
        self.assertIn("oculto",self.ask("montaje")[-1]["html"])
        self.assertIn("Solicitudes sin atender",self.ask("resumen")[-1]["html"])

    def test_isolation(self):
        for name,user,visible in [("Mia",self.a,True),("Ajena",self.b,True),("Borrador",self.a,False)]:
            Gallery.objects.create(title=name,client=user,visible=visible)
        self.client.force_login(self.a)
        events=self.ask("mis proyectos")
        self.assertIn("Mia",events[-1]["html"])
        for name in ("Ajena","Borrador"):
            self.assertNotIn(name,events[-1]["html"])
        pk=events[0]["id"]
        url=f"/ia/hilo/{pk}/"
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(url).status_code,404)
        self.assertEqual(self.client.post(url,{"action":"delete"}).status_code,404)
        self.assertEqual(self.client.post("/ia/enviar/",{"question":"hola","thread":pk}).status_code,404)
        self.a.role="employee"
        self.a.save()
        self.client.force_login(self.a)
        self.assertEqual(self.client.get(url).status_code,404)

    def test_limits(self):
        url="/ia/enviar/"
        data={"question":"hola"}
        self.assertEqual(Client(enforce_csrf_checks=True).post(url,data).status_code,403)
        for _ in range(12):
            self.ask("hola")
        self.assertEqual(self.client.post(url,data).status_code,429)

    def test_providers(self):
        self.client.force_login(self.a)
        pk=self.ask("mis proyectos")[0]["id"]
        real=httpx.AsyncClient
        sent=[]
        def respond(req):
            sent.append(req)
            return httpx.Response(200,text='data: {"choices":[{"delta":{"content":"**Hola**"}}]}\n\ndata: {"choices":[],"usage":{"prompt_tokens":8,"completion_tokens":3,"cost":0.0001}}\n\ndata: [DONE]\n\n')
        with patch("apps.ai.providers.httpx.AsyncClient",side_effect=lambda **kw:real(transport=httpx.MockTransport(respond),**kw)),patch.dict(os.environ,{"OPENROUTER_API_KEY":"test"}):
            for provider in ["studio","ollama","router"]:
                engine=Engine.objects.create(provider=provider,label="Demo",model="demo",enabled=True)
                data=dict(question="Escribe un guion",thread=pk,engine=engine.pk)
                self.assertEqual(self.client.post("/ia/enviar/",data).status_code,404)
                engine.customers=True
                engine.save()
                if provider=="router":
                    self.assertEqual(self.client.post("/ia/enviar/",data).status_code,400)
                r=self.ask(data["question"],thread=pk,engine=engine.pk,remote="yes")
                self.assertIn("<strong>Hola</strong>",r[-1]["html"])
                self.assertEqual(r[-1]["status"],"done")
                self.assertEqual(len(json.loads(sent[-1].content)["messages"]),2)
            self.ask("precios",engine=engine.pk,remote="yes")
            self.assertEqual(len(sent),3)
            self.assertEqual(Usage.objects.filter(input_tokens=8,estimated=False).count(),3)
            self.assertEqual(Usage.objects.get(provider="router").cost_source,"Reportado")

    def test_incomplete(self):
        self.client.force_login(self.a)
        e=Engine.objects.create(provider="studio",label="Demo",model="demo",enabled=True,customers=True)
        real=httpx.AsyncClient
        transport=httpx.MockTransport(lambda req:httpx.Response(200,text="data: {}\n\n"))
        with patch("apps.ai.providers.httpx.AsyncClient",side_effect=lambda **kw:real(transport=transport,**kw)):
            self.assertEqual(self.ask("Dame ideas de iluminación",engine=e.pk)[-1]["status"],"failed")
        self.assertEqual(Turn.objects.get().status,"failed")

    def test_markup(self):
        html=render_answer('<script>alert(1)</script> ![a](https://example.org)',True)
        self.assertNotIn("<script",html)
        self.assertNotIn("<img",html)

    async def test_asgi(self):
        r=await self.async_client.post("/ia/enviar/",{"question":"hola"})
        chunks=[chunk async for chunk in r.streaming_content]
        self.assertIn(b'"done"',chunks[-1])
