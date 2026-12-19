from django.test import TestCase, override_settings
from django.utils import timezone
from datetime import timedelta
from apps.portal.models import Gallery
from apps.accounts.models import User
from apps.dashboard.desk import common

@override_settings(SECURE_SSL_REDIRECT=False)
class PerformanceTests(TestCase):
    def test_dashboard_budget(self):
        client=User.objects.create_user("budget")
        today=timezone.localdate()
        for offset in [-1,0,6,7,None]:
            Gallery.objects.create(client=client,title=str(offset),due=today+timedelta(days=offset) if offset is not None else None)
        Gallery.objects.create(client=client,title="Final",stage="done",due=today)
        for section in ("home","deliveries"):
            with self.assertNumQueries(2):
                data=common(section)
            self.assertEqual([data[k] for k in ("active","late","soon")],[5,1,2])
        for section in ("clients","inbox","plan","client","new_client"):
            with self.assertNumQueries(1):
                common(section)

    def test_separate_video_sources(self):
        page=self.client.get("/")
        self.assertContains(page,'cine/portada.mp4')
        self.assertContains(page,'data-full="/static/cine/reel.mp4"')
