"""Offline functional and layout checks for the paper-versus-reproduction plate viewer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent

def check_page(path):
    folder=HERE/'qa';folder.mkdir(exist_ok=True)
    candidates=[Path(os.environ.get('PROGRAMFILES',''))/'Google/Chrome/Application/chrome.exe',
                Path(os.environ.get('PROGRAMFILES(X86)',''))/'Microsoft/Edge/Application/msedge.exe']
    executable=next((str(p) for p in candidates if p.is_file()),None)
    problems=[]; opened=set(); source_keys=set()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=executable,headless=True,timeout=35000)
        ctx=browser.new_context(viewport={'width':1360,'height':950},offline=True,reduced_motion='reduce')
        tab=ctx.new_page()
        tab.on('pageerror',lambda exc:problems.append(str(exc)))
        tab.goto(path.resolve().as_uri(),wait_until='load')
        tab.locator('#fig6 .imgbutton img').evaluate_all('xs=>Promise.all(xs.map(x=>x.decode()))')
        tab.screenshot(path=str(folder/'desktop.png'))
        def plates(scope):
            for b in scope.locator('.imgbutton').all():
                key=(b.get_attribute('data-item'),b.get_attribute('data-side'))
                b.click();tab.locator('#big').evaluate('x=>x.decode()')
                assert tab.locator('dialog').is_visible()
                assert tab.locator('#big').evaluate('x=>x.naturalWidth')>400
                tab.locator('#zoom').click()
                assert 'zoom' in (tab.locator('#zoomarea').get_attribute('class') or '').split()
                if tab.locator('#viewLocal').is_visible():
                    tab.locator('#viewLocal').click();tab.locator('#big').evaluate('x=>x.decode()')
                    tab.locator('#viewPaper').click();tab.locator('#big').evaluate('x=>x.decode()')
                tab.keyboard.press('Escape');opened.add(key)
        def code_checks(scope):
            for b in scope.locator('.codeBtn').all():
                key=b.get_attribute('data-key')
                if key in source_keys:continue
                b.click()
                assert tab.locator('#source').is_visible() and len(tab.locator('#source').inner_text())>60
                tab.locator('#close').click();source_keys.add(key)
        for group in ['#resultPlates','#tablePlates']:
            s=tab.locator(group);plates(s);code_checks(s)
        code_checks(tab.locator('#diagnosticCharts'))
        assert tab.locator('#diagnosticCharts img').count()==3
        for b in tab.locator('.principleBtn').all():
            b.click();plates(tab.locator('#methodPair'));code_checks(tab.locator('#methodPair'))
        def expand(target):
            tab.locator(target).evaluate("el=>el.closest('details').open=true")
        expand('#symbols');plates(tab.locator('#symbols'))
        expand('#methodnav')
        for b in tab.locator('.meth').all():
            b.click();assert b.get_attribute('aria-pressed')=='true'
            assert tab.locator('#methodbody li').count()>=3
            code_checks(tab.locator('#methodbody'))
            tab.locator('#methodbody .tiny').click();tab.keyboard.press('Escape')
        for option in tab.locator('#variantPick option').all():
            tab.locator('#variantPick').select_option(option.get_attribute('value'))
            assert len(tab.locator('#variantText').inner_text())>10
        expand('#numbers')
        for scene in ['ut_one','ut_two','ut_guide']:
            for metric in ['Time','N','AvgSpeed','SlowTime','Dist']:
                tab.locator('#scene').select_option(scene);tab.locator('#metric').select_option(metric)
                assert tab.locator('#numbers tr').count()==10
        assert len(opened)==27 and len(source_keys)>=20
        tab.set_viewport_size({'width':390,'height':844})
        tab.evaluate("window.scrollTo({top:0,behavior:'instant'})")
        tab.screenshot(path=str(folder/'mobile.png'))
        assert tab.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1')
        tab.locator('#fig7 .imgbutton').last.click();assert tab.locator('dialog').bounding_box()['width']<=390
        tab.keyboard.press('Escape');browser.close()
    if problems:raise RuntimeError(problems)
    summary=dict(html=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),methods=10,variants=10,
                 original_items=14,rerun_figures=5,principle_figures=5,rerun_tables=3,diagnostic_figures=3,
                 table_views=15,plate_views=len(opened),code_views=len(source_keys),offline=True,
                 viewport_widths=[1360,390],page_errors=problems)
    (folder/'browser.json').write_text(json.dumps(summary,indent=2),encoding='utf8');print(summary)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('html',type=Path)
    check_page(ap.parse_args().html)
