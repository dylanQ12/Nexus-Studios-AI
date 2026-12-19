import os
from unittest.mock import patch
from django.core.cache import cache
from django.test import TransactionTestCase, override_settings
from apps.accounts.models import User
from apps.ai.policy import assigned, tune, local_reply
from apps.ai.models import Engine
from apps.chats.models import Turn, Usage
from apps.knowledge.models import Article

@override_settings(SECURE_SSL_REDIRECT=False)
class Policy(TransactionTestCase):
    def setUp(self):
        cache.clear()
        env=patch.dict(os.environ,OPENROUTER_API_KEY="test",NEXUS_AI_ADMIN="0")
        env.start()
        self.addCleanup(env.stop)
        self.root=User.objects.create_user("owner",is_staff=True,is_superuser=True)
        self.buyer=User.objects.create_user("buyer")
        self.pro=Engine.objects.create(provider="router",label="Pro",model="test",premium=True,enabled=True)
        self.basic=Engine.objects.create(provider="router",label="Chaty",model="openai/gpt-4o-mini",customers=True,enabled=True)
        self.client.force_login(self.buyer)
        self.data=dict(question="Idea creativa",engine=self.basic.pk,remote="yes")

    def test_roles(self):
        third=Engine.objects.create(provider="router",model="third",customers=True,enabled=True)
        self.assertEqual(list(assigned(self.root)),[self.pro])
        self.assertEqual(list(assigned(self.buyer)),[self.basic])
        for e in (third,self.pro):
            self.assertEqual(self.client.post('/ia/enviar/',dict(self.data,engine=e.pk)).status_code,404)
        admin=User.objects.create_user("other",role="admin")
        self.assertFalse(assigned(admin).exists())
        with patch.dict(os.environ,NEXUS_AI_ADMIN="1"):
            self.assertEqual(assigned(admin).get(),self.pro)

    def test_no_charge(self):
        r=self.client.post('/ia/enviar/',dict(self.data,remote='check'))
        self.assertTrue(r.json()['remote'])
        self.assertFalse(Turn.objects.exists())
        Article.objects.create(active=True,public=True,title="Cámara",keywords="Equipo recomendado;Cámara ideal",body="Respuesta")
        with patch('apps.ai.providers.stream') as stream:
            for q in ['Hola','camara ideal','¿Cuánto cuesta una boda?']:
                r=self.client.post('/ia/enviar/',dict(self.data,question=q,remote=""))
                list(r.streaming_content)
            stream.assert_not_called()
        self.assertFalse(Usage.objects.exists())
        self.assertTrue(Turn.objects.filter(answer="Respuesta").exists())

    def test_quota(self):
        Usage.objects.bulk_create([Usage(user=self.buyer,provider="router",model="demo",latency_ms=1,status="done") for i in range(20)])
        self.assertEqual(self.client.post('/ia/enviar/',self.data).status_code,429)

    def test_caps(self):
        for engine,quality,cap,limit in [(self.pro,"fast",2048,2),(self.pro,"deep",8192,4),(self.basic,"deep",384,1)]:
            self.assertEqual(tune(engine,quality)[0],limit)
            self.assertEqual(engine.max_tokens,cap)

    def test_review(self):
        for user in (self.buyer,self.root):
            self.client.force_login(user)
            list(self.client.post('/ia/enviar/',dict(question="Consulta de ejemplo")).streaming_content)
            t=Turn.objects.last()
            r=self.client.post(f'/ia/hilo/{t.thread_id}/',dict(action='draft',turn=t.pk))
            self.assertEqual(r.status_code,200 if user==self.root else 404)
        a=Article.objects.get(title=t.question)
        self.assertFalse(a.active or a.public)
        a.active=True
        a.save()
        self.assertIsNone(local_reply(self.buyer,t.question))
        self.assertEqual(local_reply(self.root,t.question),a.body)

    def test_private_usage(self):
        async def reply(engine,messages,meta):
            meta.update(cost=0.032,prompt_tokens=240,completion_tokens=9)
            yield "Mensaje"
        with patch("apps.ai.providers.stream",new=reply):
            import json
            for u,e in ((self.buyer,self.basic),(self.root,self.pro)):
                self.client.force_login(u)
                page=self.client.get('/ia/').content.decode()
                self.assertEqual("Tokens de hoy" in page,u.is_superuser)
                r=self.client.post('/ia/enviar/',dict(self.data,engine=e.pk))
                events=[json.loads(line.decode()[6:]) for line in r.streaming_content]
                self.assertEqual('metrics' in events[-1],u.is_superuser)
                self.assertEqual("USD" in str(events),u.is_superuser)
                detail=self.client.get('/ia/hilo/'+events[0]['id']+'/').json()
                self.assertEqual(bool(detail['items'][0]['model']),u.is_superuser)
                self.assertEqual(Usage.objects.get(user=u).input_tokens,240)

    def test_fast_path(self):
        r=self.client.post('/ia/enviar/',dict(self.data,remote='auto'))
        self.assertEqual(r.json(),{'remote':True})
        self.assertFalse(Turn.objects.exists())
        r=self.client.post('/ia/enviar/',dict(self.data,question="¡Hola, Chaty!",remote='auto'))
        self.assertTrue(r.streaming)
        self.assertNotIn(b'metrics',b''.join(r.streaming_content))
        self.assertEqual(Turn.objects.get().status,'done')
        self.assertFalse(Usage.objects.exists())
