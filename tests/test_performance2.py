from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings
from django.templatetags.static import static
from config.settings import video_base
from apps.portfolio.models import Brand
from apps.portfolio.views import public_video


@override_settings(SECURE_SSL_REDIRECT=False,MEDIA_CDN_URL="")
class MediaTests(TestCase):
    def test_lazy_and_poster(self):
        page=self.client.get("/")
        self.assertContains(page,'poster="'+static('cine/poster.webp')+'"')
        self.assertContains(page,'preload="none"',count=4)
        self.assertContains(page,'loading="lazy"')
        self.assertContains(page,'width="1600" height="2000"')
        self.assertContains(page,'151974-800.webp')
        self.assertContains(page,'portada-hd.webm')
        self.assertEqual(public_video("portada-lite.mp4"),static("cine/portada-lite.mp4"))

    @override_settings(MEDIA_CDN_URL="https://cdn.example.org/assets")
    def test_cdn_and_local(self):
        page=self.client.get("/")
        self.assertContains(page,"https://cdn.example.org/assets/cine/boda-lite.mp4")
        self.assertContains(page,'data-local="/static/cine/boda-lite.mp4"')
        self.assertContains(page,'src="/static/cine/portada.mp4"')
        self.assertIn("media-src 'self' blob: https://cdn.example.org;", page["Content-Security-Policy"])
        self.assertNotIn("cdn.example.org",self.client.get("/ia/")["Content-Security-Policy"])

    @override_settings(MEDIA_CDN_URL="https://cdn.example.org")
    def test_brand_stays_local(self):
        brand=Brand.objects.create(reel="portfolio/"+"b"*32+".mp4",samples=False)
        page=self.client.get("/")
        self.assertContains(page,brand.film)
        self.assertNotContains(page,"cdn.example.org")
        self.assertContains(page,'poster="'+static('cine/poster.webp')+'"')

    def test_cdn_validation(self):
        self.assertEqual(video_base("https://cdn.example.org/v/"),"https://cdn.example.org/v")
        for url in ("http://cdn.example.org","https://admin@cdn.example.org","https://cdn.example.org/?a",
                    "https://cdn.example.org;","https://cdn.example.org/#frag"):
            with self.assertRaises(ImproperlyConfigured):
                video_base(url)

    def test_deferred_chat(self):
        page=self.client.get("/ia/")
        for script in ("theme.js","chat.js"):
            self.assertContains(page,'<script defer src="'+static(script))

    def test_static_policy(self):
        nginx=(settings.BASE_DIR/"deploy/nginx.conf.example").read_text()
        self.assertIn("[0-9a-f]{12}",nginx)
        self.assertIn("max-age=31536000, immutable",nginx)
        self.assertIn("location ^~ /media/ { return 404; }",nginx)
        self.assertIn("gzip on;",nginx)

    def test_public_files_and_deferred_scripts(self):
        from django.contrib.staticfiles import finders
        for filename in ("portada-lite.mp4","portada-hd.webm","portada-lite.webm",
                         "boda-lite.mp4","evento-lite.mp4","reel-lite.mp4","poster.webp"):
            self.assertTrue(finders.find("cine/"+filename))
        self.assertTrue(finders.find("lago.webp"))
        for template in (settings.BASE_DIR/"templates").glob("*.html"):
            self.assertNotIn('<script src=',template.read_text(encoding="utf-8"))
