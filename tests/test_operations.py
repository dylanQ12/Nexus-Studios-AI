from datetime import timedelta
from decimal import Decimal
from django.test import TestCase,override_settings,RequestFactory
from django.urls import reverse
from django.utils import timezone
from apps.dashboard.models import Assignment,FollowUp,Production
from apps.dashboard.desk import calendar_data
from apps.accounts.models import User
from apps.portal.models import Gallery
from apps.billing.models import Quote,Entry
from apps.public_site.models import Inquiry
from apps.services.models import Service


@override_settings(SECURE_SSL_REDIRECT=False)
class OperationsTests(TestCase):
    def setUp(self):
        self.manager=User.objects.create_user("coord",role="admin")
        self.root=User.objects.create_user("director",is_staff=True,is_superuser=True)
        self.employee=User.objects.create_user("editora",role="employee")
        self.person=User.objects.create_user("cliente")
        self.today=timezone.localdate()
        self.job=Gallery.objects.create(client=self.person,title="Boda",due=self.today)
        self.add=reverse("task_add",args=[self.job.pk])
        self.plan=reverse("desk_plan",args=[self.job.pk])
        self.form=dict(owner=self.employee.pk,title="Revisar audio",state="wait",due=self.today.isoformat())
        self.client.force_login(self.manager)

    def create_task(self):
        self.assertRedirects(self.client.post(self.add,self.form),self.plan)
        return Assignment.objects.get()

    def test_assignment_access(self):
        item=self.create_task()
        url=reverse("task_state",args=[item.pk])
        for user in [self.person,User.objects.create_user("otro",role="employee")]:
            self.client.force_login(user)
            self.assertEqual(self.client.post(url,{"state":"done"}).status_code,403)
            self.assertEqual(self.client.get(self.add).status_code,403)
            self.assertEqual(self.client.get("/panel/tareas/").status_code,403)
            self.assertNotContains(self.client.get("/panel/"),"Revisar audio",status_code=403 if user==self.person else 200)
        self.client.force_login(self.employee)
        self.assertContains(self.client.get("/panel/"),item.title)
        self.assertEqual(self.client.get(url).status_code,405)
        self.assertEqual(self.client.post(url,{"state":"bad"}).status_code,400)
        self.assertRedirects(self.client.post(url,{"state":"done","owner":self.person.pk}),"/panel/")
        item.refresh_from_db()
        self.assertEqual((item.owner,item.state),(self.employee,"done"))
        self.assertContains(self.client.get("/panel/?estado=done"),item.title)

    def test_restrict_assignees(self):
        self.employee.is_active=False
        self.employee.save()
        for u in (self.person,self.employee):
            r=self.client.post(self.add,dict(self.form,owner=u.pk))
            self.assertIn("owner",r.context["form"].errors)
        self.assertFalse(Assignment.objects.exists())

    def test_reassign_and_filter(self):
        item=self.create_task()
        url=reverse("task_edit",args=[self.job.pk,item.pk])
        self.assertRedirects(self.client.post(url,dict(self.form,owner=self.root.pk)),self.plan)
        self.assertContains(self.client.get("/panel/tareas/",{"owner":self.root.pk}),item.title)
        self.assertNotContains(self.client.get("/panel/tareas/",{"owner":self.employee.pk}),item.title)
        self.assertContains(self.client.get("/panel/equipo/"),"1 pendiente →")

    def test_schedule(self):
        Production.objects.create(project=self.job,photos=25)
        data=dict(action="schedule",stage="edit",date=self.today.isoformat(),due=(self.today-timedelta(days=1)).isoformat())
        self.assertContains(self.client.post(self.plan,data),"La entrega debe")
        self.job.refresh_from_db()
        self.assertEqual(self.job.stage,"booked")
        self.assertRedirects(self.client.post(self.plan,dict(data,due=self.today.isoformat(),visible="on")),self.plan)
        self.job.refresh_from_db()
        self.assertEqual((self.job.stage,self.job.visible,self.job.production.photos),("edit",False,25))

    def test_follow(self):
        inquiry=Inquiry.objects.create(name="Ana Luna",email="ana@example.org",service=Service.objects.first(),message="Boda")
        url=reverse("desk_follow",args=[inquiry.pk])
        self.assertRedirects(self.client.post(url,dict(note="Llamar",next_date=self.today.isoformat())),"/panel/solicitudes/")
        self.assertContains(self.client.get("/panel/"),"Ana Luna")
        self.client.force_login(self.root)
        r=self.client.get("/panel/clientes/nuevo/",{"solicitud":inquiry.pk})
        self.assertEqual(r.context["form"].initial["first_name"],"Ana")
        self.assertEqual(r.context["form"].initial["email"],inquiry.email)
        self.client.post(reverse("desk_handle",args=[inquiry.pk]),{"action":"close"})
        self.assertNotContains(self.client.get("/panel/"),"Ana Luna")
        self.assertEqual(FollowUp.objects.get().note,"Llamar")

    def test_calendar_budget(self):
        Assignment.objects.bulk_create([Assignment(owner=self.employee,project=self.job,title=str(i),due=self.today) for i in range(20)])
        with self.assertNumQueries(3):
            rows=dict(calendar_data(RequestFactory().get("/"),self.today)["cells"])[self.today]
            self.assertEqual(len([obj.owner.username for label,obj in rows if label=="Tarea"]),20)

    def test_client_summary(self):
        q=Quote.objects.create(client=self.person,actor=self.manager,state="sale",price=100,rate=0,valid=self.today)
        Entry.objects.create(kind="pay",quote=q,actor=self.manager,amount=30)
        Entry.objects.create(kind="credit",quote=q,actor=self.manager,amount=5)
        r=self.client.get(reverse("desk_client",args=[self.person.pk]))
        self.assertEqual((r.context["docs"][0].paid_total,r.context["due"]),(Decimal("30"),Decimal("65")))

    def test_settings(self):
        path=reverse("desk_settings")
        self.assertEqual(self.client.get(path).status_code,403)
        self.client.force_login(self.root)
        self.assertContains(self.client.get(path),"/admin/services/service/")
        self.assertContains(self.client.get("/admin/"),"Panel del equipo")

    def test_staff_creation(self):
        path=reverse("desk_staff_new")
        data=dict(username="ana",password1="T8xz!bUw79#",password2="T8xz!bUw79#",role="employee",is_superuser=True)
        self.assertEqual(self.client.post(path,data).status_code,403)
        self.client.force_login(self.root)
        self.assertContains(self.client.get(path),"Nuevo miembro")
        self.assertEqual(self.client.post(path,dict(data,role="client")).status_code,200)
        self.assertFalse(User.objects.filter(username="ana").exists())
        self.assertRedirects(self.client.post(path,data),reverse("team"))
        member=User.objects.get(username="ana")
        self.assertEqual(member.role,"employee")
        self.assertFalse(member.is_superuser or member.is_staff)

    def test_sidebar_pending_badge(self):
        path = "/panel/solicitudes/"
        self.assertContains(self.client.get(path), "Solicitudes</a>")
        item = Inquiry.objects.create(name="Ana Luna", email="ana@example.org",
                                      service=Service.objects.first(), message="Boda")
        self.assertContains(self.client.get(path), "Solicitudes <b>1</b>")
        item.handled = True
        item.save(update_fields=["handled"])
        self.assertContains(self.client.get(path), "Solicitudes</a>")
        self.assertContains(self.client.get("/panel/"), "Sin atender</small><b>0</b>")
