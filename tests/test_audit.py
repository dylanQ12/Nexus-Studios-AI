import os
import sys
import subprocess
from decimal import Decimal
from datetime import timedelta
from unittest.mock import Mock

from django.conf import settings
from django.test import TestCase, SimpleTestCase, RequestFactory
from django.utils import timezone
from apps.accounts.models import User
from apps.billing.models import Quote, Entry
from apps.billing.balances import balances, outstanding
from apps.billing.sri import prepare, reserve
from apps.safety.middleware import Guard
from apps.safety.models import Device, Factor
from apps.chats.views import today_window


class AuditTests(TestCase):
    def setUp(self):
        self.actor=User.objects.create_user("owner",is_staff=True,is_superuser=True)
        self.person=User.objects.create_user("client")
        self.doc=Quote.objects.create(actor=self.actor,client=self.person,valid=timezone.localdate(),
            price=Decimal("10.05"),discount=1,rate=10,state="sale")

    def test_balance_rounds_before_sum(self):
        for kind in ["pay","credit"]:
            Entry.objects.create(actor=self.actor,quote=self.doc,kind=kind,amount=1)
        Quote.objects.create(actor=self.actor,client=self.person,valid=timezone.localdate(),
            price=Decimal("10.05"),rate=10,state="sale")
        Quote.objects.create(actor=self.actor,client=self.person,valid=timezone.localdate(),
            price=100,rate=10,state="void")
        with self.assertNumQueries(1):
            self.assertEqual(outstanding(),Decimal("19.02"))
        with self.assertNumQueries(1):
            rows=balances().only("service","state","valid").order_by("pk")
            self.assertEqual([(d.balance,d.status) for d in rows],
                [(Decimal("7.96"),"Por cobrar"),(Decimal("11.06"),"Por cobrar"),(0,"Anulada")])

    def test_device_and_mfa_one_roundtrip(self):
        req=RequestFactory().get("/panel/")
        req.user=self.actor
        now=timezone.now()
        dev=Device.objects.create(owner=req.user,seen=now,expires=now+timedelta(hours=2))
        req.session={"nx_device":str(dev.pk)}
        guard=Guard(None)
        with self.assertNumQueries(1):
            self.assertIsNone(guard.check(req))
        Factor.objects.create(owner=req.user,secret=b"x")
        with self.assertNumQueries(1):
            self.assertEqual(guard.check(req).status_code,302)

    def test_sri_fail_closed(self):
        draft=reserve(self.actor,self.doc.pk)
        for step in ("validate_certificate","verify_signature"):
            adapter=Mock(environment="test")
            adapter.validate_certificate.return_value=True
            adapter.verify_signature.return_value=True
            adapter.xml.return_value=("1"*49,b"xml")
            adapter.sign_p12.return_value=b"signed"
            getattr(adapter,step).return_value=False
            with self.assertRaises(ValueError):
                prepare(self.actor,draft.pk,adapter)
            draft.refresh_from_db()
            self.assertEqual(draft.phase,"draft")
            self.assertIsNone(draft.signed_xml)
            adapter.receive.assert_not_called()
            if step=="validate_certificate":
                adapter.sign_p12.assert_not_called()

    def test_local_day(self):
        with timezone.override("America/Guayaquil"):
            bounds=today_window()
            self.assertEqual(bounds["created__gte"].hour,0)
            self.assertEqual(bounds["created__lt"].date(),timezone.localdate()+timedelta(days=1))


class ProductionTests(SimpleTestCase):
    def launch(self,**overrides):
        env=dict(os.environ,DJANGO_SETTINGS_MODULE="config.production",DJANGO_DEBUG="0",
            DJANGO_SECRET_KEY="abcde12345"*6,DJANGO_ALLOWED_HOSTS="studio.example",
            PGPASSWORD="fixture",NEXUS_MEDIA_ROOT=str(settings.BASE_DIR.parent/"private"),
            NEXUS_STATIC_ROOT=str(settings.BASE_DIR.parent/"public"),NEXUS_GOOGLE_ID="")
        env.update(overrides)
        result=subprocess.run([sys.executable,"-c","import config.production as p; assert p.CSRF_COOKIE_SECURE and p.SESSION_COOKIE_SECURE and p.SECURE_SSL_REDIRECT"],
            cwd=settings.BASE_DIR,env=env,capture_output=True,timeout=15)
        if result.returncode:
            self.assertIn(b"ImproperlyConfigured",result.stderr)
        return result.returncode

    def test_valid_production(self):
        self.assertEqual(self.launch(),0)

    def test_reject_unsafe_settings(self):
        for key,value in [("DJANGO_ALLOWED_HOSTS","studio.example, .example"),
                ("DJANGO_ALLOWED_HOSTS","https://studio.example"),("DJANGO_SECRET_KEY","x"*64),
                ("NEXUS_STATIC_ROOT",str(settings.BASE_DIR/"config")),
                ("NEXUS_MEDIA_ROOT",str(settings.BASE_DIR.parent/"public"/"uploads"))]:
            with self.subTest(key=key,value=value):
                self.assertNotEqual(self.launch(**{key:value}),0)
