import json
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from apps.accounts.models import User
from apps.portal.models import Gallery, Asset, Selection


@override_settings(SECURE_SSL_REDIRECT=False)
class SelectionTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_user('sol')
        self.client.force_login(self.owner)
        self.admin=Client()
        self.admin.force_login(User.objects.create_superuser('admin'))
        self.g=Gallery.objects.create(client=self.owner,title='Retrato',visible=True)
        self.a=Asset.objects.create(gallery=self.g,name='IMG_001.jpg')
        self.b=Asset.objects.create(gallery=self.g,name='IMG_002.jpg')
        self.url=reverse('choose',args=[self.g.pk])
        self.panel=reverse('manage_selection',args=[self.g.pk])
        self.assertEqual(self.admin.post(self.panel,dict(action='limit',limit=1,version=0)).status_code,302)
        self.pick=dict(id=self.a.pk,note='Recorte vertical',name='inventado.jpg')

    def send(self,*rows,action='submit',version=1):
        return self.client.post(self.url,dict(action=action,version=version,picks=json.dumps(rows)))

    def test_submit(self):
        self.assertEqual(self.send(self.pick).status_code,302)
        self.assertEqual(self.send(self.pick,version=2).status_code,409)
        self.assertContains(self.admin.get(self.panel),'Recorte vertical')
        self.assertContains(self.admin.get(reverse('studio')+'?selecciones=nuevas'),'Retrato')
        self.assertEqual(self.admin.get(self.panel+'?txt=1').content,b'IMG_001.jpg')
        self.admin.post(self.panel,dict(action='review',version=2))
        self.assertNotContains(self.admin.get(reverse('studio')+'?selecciones=nuevas'),'Retrato')
        self.admin.post(self.panel,dict(action='reopen',version=3))
        self.assertEqual(self.send(dict(id=self.b.pk),version=4).status_code,302)

    def test_draft(self):
        self.assertEqual(self.send(self.pick,action='draft').status_code,302)
        self.assertContains(self.client.get(self.url),'Recorte vertical')
        self.assertNotContains(self.admin.get(self.panel),'Recorte vertical')
        self.assertEqual(self.admin.get(self.panel+'?txt=1').status_code,404)
        self.assertEqual(self.send(self.pick).status_code,409)

    def test_limit(self):
        self.assertEqual(self.send().status_code,400)
        self.assertEqual(self.send(self.pick,dict(id=self.b.pk)).status_code,400)
        self.assertEqual(self.send(dict(id=self.b.pk,note='a'*401)).status_code,400)
        self.assertEqual(self.admin.post(self.panel,dict(action='limit',version=1,limit=0)).status_code,400)

    def test_access(self):
        self.assertEqual(self.client.get(self.panel).status_code,403)
        other=User.objects.create_user('otro')
        g=Gallery.objects.create(client=other,title='Otro',visible=True)
        foreign=Asset.objects.create(gallery=g,name='privada.jpg')
        self.assertEqual(self.send(dict(id=foreign.pk)).status_code,400)
        self.client.force_login(other)
        self.assertEqual(self.send(self.pick).status_code,404)

    def test_invalid_asset(self):
        for field in ('video','removed'):
            Asset.all_files.filter(pk=self.a.pk).update(**{field:True})
            self.assertEqual(self.send(self.pick).status_code,400)
            Asset.all_files.filter(pk=self.a.pk).update(**{field:False})
        self.assertFalse(Selection.objects.get(gallery=self.g).picks)

    def test_links(self):
        page=self.client.get(self.g.get_absolute_url())
        self.assertContains(page,'class="pick-link"')
        self.assertNotContains(page,'class="zip"')
        self.assertContains(page,self.url)
