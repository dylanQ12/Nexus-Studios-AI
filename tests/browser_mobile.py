"""Optional: run against the demo site using Playwright with Chromium installed."""
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
 for w,h in [(244,610),(280,653),(305,760),(320,568),(336,800),(375,667),(390,844),(421,800),(540,810),(1440,900)]:
    p=b.new_page(viewport=dict(width=w,height=h),reduced_motion='reduce',has_touch=True)
    p.set_default_timeout(2000)
    p.goto("http://127.0.0.1:8251/")
    p.evaluate('document.fonts.ready')
    result=p.evaluate("""()=>{const box=s=>document.querySelector(s).getBoundingClientRect();return [document.documentElement.scrollWidth,box('header .pill').height,box('.track').width,box('.actions').height,box('.hero .eyebrow').height,box('.hero h1').height,box('.hero .actions a').right]}""")
    print(w,result,flush=True)
    assert result[0]==w and result[-1]<=w,(w,result)
    if w<=540:
        assert result[1]<=44 and result[2]>=w*.85 and result[3]<=45 and result[4]<=17,(w,result)
        p.tap('#menu');assert p.locator('nav').is_visible()
        p.tap('#menu');p.tap('#play');assert p.locator('dialog').is_visible()
        p.tap('#close');p.tap('.hero .actions a');assert p.url.endswith('#contacto')
    p.close()
 b.close()
