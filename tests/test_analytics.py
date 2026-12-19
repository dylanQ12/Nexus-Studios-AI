from datetime import timedelta
from decimal import Decimal
from django.test import TestCase,override_settings
from django.utils import timezone
from apps.accounts.models import User
from apps.billing.models import Quote,Entry
from apps.chats.models import Usage


@override_settings(SECURE_SSL_REDIRECT=False)
class AnalyticsTests(TestCase):
    url="/panel/analitica/"

    def setUp(self):
        self.manager=User.objects.create_user("manager",role="admin")
        self.person=User.objects.create_user("cliente01")
        self.client.force_login(self.manager)

    def test_private(self):
        for u in [self.person,User.objects.create_user("team",role="employee")]:
            self.client.force_login(u)
            for section in ["","?vista=ia"]:
                self.assertEqual(self.client.get(self.url+section).status_code,403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code,302)

    def test_finance(self):
        q=Quote.objects.create(client=self.person,actor=self.manager,service="Boda",name="Ana",identity="cf",
            price=500,discount=0,rate=0,valid=timezone.localdate(),state="sale")
        old=Entry.objects.create(quote=q,actor=self.manager,kind="pay",amount=80)
        Entry.objects.filter(pk=old.pk).update(created=timezone.now()-timedelta(days=10))
        for k,x in [("pay","90.10"),("credit","20"),("income","10"),("expense","8")]:
            Entry.objects.create(actor=self.manager,kind=k,amount=Decimal(x),quote=q if k in ("pay","credit") else None)
        r=self.client.get(self.url+"?dias=7")
        self.assertEqual(r.context["net"],Decimal("92.10"))
        self.assertEqual(r.context["due"],Decimal("309.90"))
        self.assertEqual(r.context["rankings"][0][1][0],("Boda",Decimal("90.10"),100))
        self.assertEqual(self.client.get(self.url).context["income"],Decimal("180.10"))
        self.assertIn("no-store",r["Cache-Control"])

    def test_ai(self):
        for state,cost in [("failed",None),("done","0.0025"),("interrupted",None)]:
            Usage.objects.create(user=self.person,provider="router",model="Demo",status=state,
                latency_ms=150,input_tokens=100,output_tokens=2,cost=cost)
        for group in ("modelo","usuario","proveedor"):
            r=self.client.get(self.url+"?vista=ia&grupo="+group)
            info=r.context["stats"]
            self.assertEqual(info["unknown"],2)
            self.assertEqual(info["total_cost"],Decimal("0.0025"))
            self.assertEqual(info["errors"],1)
            self.assertEqual(info["stops"],1)
            self.assertEqual(info["incoming"],300)
            self.assertEqual(len(r.context["groups"]),1)

    def test_empty(self):
        self.assertContains(self.client.get(self.url+"?dias=-1"),"Sin ingresos")
        self.assertContains(self.client.get(self.url+"?vista=ia"),"Sin actividad")
