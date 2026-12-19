"""Local optional Playwright verification. Creates no persistent trial records."""
import sys,os,json,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from iddcd12.pilot import deck,analyze,validate

with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
    b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'))
    for width in (320,390,1280):
        p=b.new_page(viewport={'width':width,'height':852},accept_downloads=True)
        errs=[]
        p.on('pageerror',lambda e:errs.append(str(e)))
        p.on('request',lambda r:errs.append(r.url) if r.url.startswith('http') else None)
        p.goto((ROOT/'pilot'/'IDDCD-Start.html').as_uri())
        p.set_default_timeout(2500)
        def click(key):
            p.locator('#'+key).click()
            assert p.evaluate('document.documentElement.scrollWidth')<=width
        def export():
            with p.expect_download() as job:click('save')
            path=Path(tmp)/job.value.suggested_filename
            job.value.save_as(path)
            data=json.loads(path.read_text())
            validate(data)
            assert 'seed' not in analyze([data])
            click('erase')
            assert p.evaluate('records.length===0 && seed===null && deck.length===0')
            click('home')
            return data
        def show_offer():
            p.locator('[data-rate="7"]').click()
            click('conditions')
        if os.environ.get('SCREENSHOTS') and width==390:p.screenshot(path=os.environ['SCREENSHOTS']+'/intro.png')
        assert p.evaluate('makeDeck(1992)')==deck(1992)
        click('close');click('home');click('start')
        assert p.is_disabled('#conditions')
        click('stop');click('back');click('stop');click('yes')
        assert export()['records'][0]['action']=='stop_before_offer'
        click('start');show_offer();click('stop');click('yes')
        assert export()['records'][0]['action']=='stop_at_offer'
        click('start')
        for _ in range(9):
            show_offer()
            if p.evaluate('current.cost')>1:
                click('go');click('stop');click('yes');break
            click('skip');click('next')
        assert export()['records'][-1]['action']=='stop_after_start'
        click('start')
        for n in range(27):
            show_offer()
            if n==0 and os.environ.get('SCREENSHOTS') and width==390:p.screenshot(path=os.environ['SCREENSHOTS']+'/choice.png')
            if n<9:click('skip')
            else:
                cost=p.evaluate('current.cost')
                click('go')
                if n<18 and cost>1:click('cancel')
                else:
                    for _ in range(cost-1):click('tap')
            click('next')
        data=export()
        assert len(data['records'])==27 and data['ending']=='complete'
        stats=analyze([data])
        assert stats['total']==dict(decisions=27,initiated=18,revealed=12)
        assert not errs,errs
        print(width,'px, no network requests, matching JS/Python cards, all exit stages, JSON export, delete, 27 choices passed')
        p.close()
    b.close()
