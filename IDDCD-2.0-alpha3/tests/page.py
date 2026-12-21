"""Optional local Chromium checks; requires Python Playwright. No remote inputs."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import os,sys
root=Path(__file__).resolve().parents[1]
url=(root/'IDDCD-2.0-alpha3.html').as_uri()
def run():
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'))
        for width in (1280,390,320):
            page=browser.new_page(viewport={'width':width,'height':940})
            page.set_default_timeout(4000)
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r: errors.append(r.url) if not r.url.startswith('file:') else None)
            page.goto(url)
            def check(tag):
                if len(sys.argv)>1: page.screenshot(path=f'{sys.argv[1]}/{tag}{width}.png',full_page=True)
                assert not errors,errors
                over=page.evaluate("Array.from(document.querySelectorAll('main,header,section,.panel,table,td,select')).filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>[e.tagName,e.id,e.innerText.slice(0,28),e.clientWidth,e.scrollWidth])")
                assert not over,over
            check('start')
            s=lambda sel:page.locator(sel).inner_text()
            assert '0.450' in s('#readout') and '0.468' in s('#readout')
            click=page.click
            click('#back')
            assert s('#readout').count('0.600')>=2
            click('#next')
            click('#play')
            page.wait_for_timeout(880)
            click('#play')
            click('[data-case=stock]')
            assert '1.850' in s('#readout')
            click('[data-case=fusion]')
            first=s('#readout')
            page.select_option('#src','1')
            assert s('#readout')==first
            click('[data-case=auto]')
            assert '自动活动' in s('#explain')
            click('#reset')
            page.select_option('#condition','clear')
            assert '清除' in s('#explain')
            page.select_option('#condition','redirect')
            click('#cost')
            assert '0.450' not in s('#readout')
            click('[data-view=loop]')
            click('#ten')
            click('#save')
            click('#mute')
            click('#one')
            assert '本步生成输入 0.000' in s('#liveNote')
            click('#restore')
            click('#ten')
            expected=s('#events')
            click('#restore')
            click('#ten')
            assert s('#events')==expected
            click('#stopWater')
            click('#many')
            check('loop')
            page.select_option('#scene','swap')
            page.select_option('#liveKind','stock')
            click('#restart')
            assert '累加' in s('#running')
            click('[data-view=results]')
            check('results')
            page.select_option('#detail','steady')
            assert '7,338' in s('#replay') and '40 组' in s('#paired')
            click('[data-view=pulse]')
            assert page.locator('#chart svg').count()==1
            assert not errors,errors
            print(width,'ok')
            page.close()
        browser.close()
if __name__=='__main__':run()
