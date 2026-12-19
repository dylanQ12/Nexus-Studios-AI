from decimal import Decimal
from uuid import uuid4
from unittest.mock import Mock
from django.core.exceptions import PermissionDenied
from django.test import TestCase,override_settings
from django.utils import timezone
from apps.accounts.models import User
from apps.billing.models import Quote,Entry
from apps.billing.sri import reserve,prepare,transmit
from apps.knowledge.search import answer

@override_settings(SECURE_SSL_REDIRECT=False)
class BillingTests(TestCase):
    def setUp(self):
        self.a=User.objects.create_user("ana")
        self.b=User.objects.create_user("bea")
        self.manager=User.objects.create_user("coor",role="admin")
        self.client.force_login(self.manager)
        self.data=dict(client=self.a.pk,name="Ana",identity="cf",service="DemoFilm",details="15 fotos",price="100.50",discount="10.00",rate="15",valid=timezone.localdate().isoformat(),confirm="on",token=uuid4())
        self.root="/finanzas/"
        self.assertEqual(self.client.post(self.root+"nueva/",self.data).status_code,302)
        self.doc=Quote.objects.get()
        self.url=self.root+f"documento/{self.doc.pk}/"

    def post(self,action,amount="1.00",token=None):
        return self.client.post(self.url+action+"/",dict(amount=amount,note="prueba",confirm="on",token=token or uuid4()))

    def test_money(self):
        self.assertEqual(self.doc.tax,Decimal("13.58"))
        self.assertEqual(self.doc.balance,0)
        self.post("pay")
        self.assertFalse(Entry.objects.exists())
        self.post("sale")
        self.doc.refresh_from_db()
        token=uuid4()
        for i in range(2):
            self.post("pay","50",token)
        self.post("credit","4.08")
        self.assertEqual(self.doc.balance,50)
        self.post("pay","50.01")
        self.post("pay","-1")
        self.assertEqual(Entry.objects.count(),2)
        self.post("pay","50")
        self.assertEqual(self.doc.balance,0)
        self.assertEqual(self.client.get(self.root).context["income"],100)

    def test_access(self):
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(self.url+"pdf/").status_code,404)
        self.assertNotIn("DemoFilm",answer(self.b,"mis saldos"))
        self.client.force_login(self.a)
        self.assertIn("DemoFilm",answer(self.a,"mis saldos"))
        self.assertEqual(self.client.get(self.url).status_code,200)
        self.assertEqual(self.client.get(self.root+"reportes/pdf/").status_code,403)
        self.assertEqual(self.post("sale").status_code,403)
        self.assertEqual(self.client.post(self.root+"nueva/",self.data).status_code,403)
        self.a.role="employee"
        self.a.save()
        self.assertEqual(self.client.get(self.root).status_code,403)

    def test_reports(self):
        for kind in ["expense","income"]:
            self.client.post(self.root+kind+"/",dict(amount="20",note="=1+1",confirm="on",token=uuid4()))
        for fmt,magic in [("xlsx",b"PK"),("pdf",b"%PDF"),("csv",b"\xef\xbb\xbf")]:
            r=self.client.get(self.root+"reportes/"+fmt+"/")
            self.assertTrue(r.content.startswith(magic))
            if fmt=="csv":
                self.assertIn(b"'=1+1",r.content)
        self.assertTrue(self.client.get(self.url+"pdf/").content.startswith(b"%PDF"))

    def test_forms(self):
        for extra in [dict(confirm=""),dict(identity="ci",number="1"),dict(discount=999),dict(rate=101)]:
            r=self.client.post(self.root+"nueva/",{**self.data,"token":uuid4(),**extra})
            self.assertTrue(r.context["form"].errors)
        self.client.post(self.root+"nueva/",self.data)
        self.assertEqual(Quote.objects.count(),1)
        self.post("void")
        self.post("sale")
        self.assertEqual(Quote.objects.get().state,"void")

    def test_sri_guard(self):
        self.post("sale")
        su=User.objects.create_user("testadmin",is_superuser=True,is_staff=True)
        with self.assertRaises(PermissionDenied):
            reserve(su,self.doc.pk,environment="production")
        with self.assertRaises(PermissionDenied):
            transmit()
        d=reserve(su,self.doc.pk)
        self.assertEqual(d.pk,reserve(su,self.doc.pk).pk)
        adapter=Mock(environment="test")
        adapter.validate_certificate.return_value=True
        adapter.verify_signature.return_value=True
        adapter.xml.return_value=("1"*49,b"demo")
        adapter.sign_p12.return_value=b"fixture"
        for i in range(2):
            prepare(su,d.pk,adapter)
        adapter.sign_p12.assert_called_once()
        adapter.receive.assert_not_called()
