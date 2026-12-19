from django.contrib.auth.forms import UserCreationForm
from django.views.decorators.debug import sensitive_post_parameters
from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from apps.accounts.models import User
from apps.portal.models import Gallery
from apps.public_site.models import Inquiry
from .models import Assignment, FollowUp
from .desk import common, manager, paginate


def staff():
    return User.objects.filter(is_active=True).filter(
        Q(is_superuser=True)|Q(role__in=["admin","employee"])).order_by("username")


def date_input():
    return forms.DateInput(format="%Y-%m-%d",attrs={"type":"date"})


class TaskForm(forms.ModelForm):
    owner = forms.ModelChoiceField(queryset=staff(), label="Responsable")

    class Meta:
        model = Assignment
        fields = ("title","owner","due","state")
        widgets = {"due": date_input()}


class Schedule(forms.ModelForm):
    class Meta:
        model = Gallery
        fields = ("date","due","stage")
        widgets = {"date":date_input(),"due":date_input()}

    def clean(self):
        data = super().clean()
        if data.get("date") and data.get("due") and data["date"]>data["due"]:
            self.add_error("due","La entrega debe ser posterior o igual al evento.")
        return data


class FollowForm(forms.ModelForm):
    class Meta:
        model = FollowUp
        fields = ("next_date","note")
        widgets = {"next_date":date_input(),"note":forms.Textarea(attrs={"rows":3})}


@manager
def team(request):
    term=request.GET.get("q","").strip()[:100]
    members=staff().annotate(workload=Count("assignments",filter=~Q(assignments__state="done")))
    if term:
        members=members.filter(Q(username__icontains=term)|Q(first_name__icontains=term)|Q(last_name__icontains=term))
    return render(request,"desk.html",dict(common("team"),page=paginate(request,members),q=term))


@manager
def tasks(request):
    qs=Assignment.objects.select_related("owner","project")
    owner=request.GET.get("owner","")
    if owner.isascii() and owner.isdigit() and len(owner)<10:
        qs=qs.filter(owner_id=int(owner))
    else:
        owner=""
    mode=request.GET.get("estado","open")
    if mode=="late":
        qs=qs.exclude(state="done").filter(due__lt=timezone.localdate())
    elif mode=="done":
        qs=qs.filter(state="done")
    elif mode!="all":
        qs=qs.exclude(state="done")
        mode="open"
    return render(request,"desk.html",dict(common("tasks"),page=paginate(request,qs),
        members=staff(),owner=owner,mode=mode))


@manager
@transaction.atomic
def task_edit(request,pk,task_id=None):
    job=get_object_or_404(Gallery,pk=pk)
    obj=get_object_or_404(Assignment.objects.select_for_update() if request.method=="POST"
                          else Assignment,pk=task_id,project=job) if task_id else None
    form=TaskForm(request.POST if request.method=="POST" else None,instance=obj,initial={} if obj else {"due":job.due})
    if request.method=="POST" and form.is_valid():
        item=form.save(commit=False)
        item.project=job
        item.save()
        messages.success(request,"Tarea guardada.")
        return redirect("desk_plan",pk=job.pk)
    return render(request,"desk.html",dict(common("task_edit"),form=form,job=job))


@never_cache
@login_required
@require_POST
def task_state(request,pk):
    if not request.user.internal:
        raise PermissionDenied
    state=request.POST.get("state")
    if state not in Assignment.State.values:
        return HttpResponseBadRequest("Estado incorrecto")
    qs=Assignment.objects.filter(pk=pk)
    if not request.user.manager:
        qs=qs.filter(owner=request.user)
    if not qs.update(state=state,updated=timezone.now()):
        raise PermissionDenied
    messages.success(request,"Estado actualizado.")
    return redirect("desk_tasks" if request.user.manager else "dashboard")


@manager
@transaction.atomic
def follow(request,pk):
    inquiry=get_object_or_404(Inquiry.objects.select_for_update() if request.method=="POST" else Inquiry,pk=pk)
    form=FollowForm(request.POST if request.method=="POST" else None,instance=getattr(inquiry,"followup",None))
    if request.method=="POST" and form.is_valid():
        item=form.save(commit=False)
        item.inquiry=inquiry
        item.save()
        messages.success(request,"Seguimiento guardado.")
        return redirect("desk_inbox")
    return render(request,"desk.html",dict(common("follow"),form=form,inquiry=inquiry))


@manager
def settings_page(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    from apps.portfolio.models import Brand, Project
    from apps.services.models import Service
    return render(request,"desk.html",dict(common("settings"),brand=Brand.objects.first(),
        work_count=Project.objects.filter(published=True,category__visible=True).count(),
        service_count=Service.objects.filter(visible=True).count()))


class StaffCreation(UserCreationForm):
    role = forms.ChoiceField(choices=[("employee","Empleado"),("admin","Administrador")], label="Rol")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email", "role")


@sensitive_post_parameters()
@manager
def staff_new(request):
    if not request.user.is_superuser:
        raise PermissionDenied
    form = StaffCreation(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Cuenta creada.")
        return redirect("team")
    return render(request, "desk.html", dict(common("staff_new"), form=form))
