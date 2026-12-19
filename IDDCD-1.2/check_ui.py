from playwright.sync_api import sync_playwright
from pathlib import Path
import sys,os
outfile=Path(__file__).parent
pagepath=Path(sys.argv[1] if len(sys.argv)>1 else 'IDDCD-1.2.html').resolve()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'))
 for width in [1280,390,320]:
    p=b.new_page(viewport={'width':width,'height':865},device_scale_factor=1)
    errs=[]
    p.on('pageerror',lambda e:errs.append(str(e)))
    p.on('request',lambda r:errs.append(r.url) if r.url.startswith('http') else None)
    p.goto(pagepath.as_uri());p.wait_for_load_state('load')
    assert not errs,errs
    print(width,p.title(),p.locator('#facts').inner_text().replace('\n',' '),p.locator('#endstate').text_content())
    print('Width',p.evaluate('document.documentElement.scrollWidth'),p.evaluate('[...document.querySelectorAll(".tablewrap")].map(e=>[e.scrollWidth,e.clientWidth])'))
    assert p.evaluate('document.documentElement.scrollWidth')<=width
    if width>320 and os.environ.get('SCREENSHOTS'):
        p.screenshot(path=str(outfile/('html'+str(width)+'.png')))
        p.locator('#path').screenshot(path=str(outfile/('path'+str(width)+'.png')))
    assert '19 轮' in p.locator('#facts').inner_text() and '24 轮' in p.locator('#facts').inner_text()
    assert '79.75%' in p.locator('#lchart').inner_text() and '0.129965' in p.locator('#human').inner_text()
    assert '85.1%' in p.locator('#recovery').inner_text()
    p.select_option('#span','fixed')
    assert '100.0%' in p.locator('#recovery').inner_text()
    p.locator('#full').click()
    assert '相同' in p.locator('#dtext').inner_text()
    p.locator('#empty').click()
    p.select_option('#gate','no_report')
    assert '尚无' in p.locator('#facts').inner_text() and '24 轮' in p.locator('#facts').inner_text()
    p.locator('#prev').click();assert '23' in p.locator('#at').inner_text()
    p.locator('#next').click();assert '24' in p.locator('#at').inner_text()
    p.locator('[data-idx="18"]').click();assert '18' in p.locator('#at').inner_text()
    p.select_option('#gate','low');p.select_option('#seed','121921')
    p.select_option('#kind','via');p.select_option('#resp','.25')
    p.select_option('#setting','null');assert '3.32%' in p.locator('#lchart').inner_text()
    p.select_option('#count','14')
    p.select_option('#format','num')
    assert '262' in p.locator('#guards').inner_text() and '23' in p.locator('#guards').inner_text()
    p.select_option('#step','24');assert '180' in p.locator('#guards').inner_text()
    p.select_option('#sample','sensitivity');assert '38 / 75' in p.locator('#contrast').inner_text()
    p.select_option('#comparison','secondary');p.select_option('#sample','validation')
    assert '0.138702' in p.locator('#human').inner_text()
    p.evaluate("""() => {
      for(let o of $('span').options)for(let q of $('mid').options)for(let z of $('nt').options){$('span').value=o.value;$('mid').value=q.value;$('nt').value=z.value;design()}
      for (let r of D.traces){$('seed').value=r.seed;$('kind').value=r.kind;$('resp').value=r.response===0.75?'.75':'.25';$('gate').value=r.gate;replay();}
      for(let o of $('setting').options)for(let q of $('count').options){$('setting').value=o.value;$('count').value=q.value;learning();}
      for(let o of $('step').options)for(let q of $('format').options){$('step').value=o.value;$('format').value=q.value;risk()}
      for(let o of $('sample').options)for(let q of $('comparison').options){$('sample').value=o.value;$('comparison').value=q.value;human()}
     }""")
    assert not errs,errs
    p.close()
 b.close()
print('PASS: offline, widths, 18 designs, 72 trajectories, 40 skill conditions, all risk and sample selectors.')
