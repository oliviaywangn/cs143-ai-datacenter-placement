"""Actual browser smoke test for reports/maps/dashboard/downloads; no external network."""
import csv
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


def port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));return s.getsockname()[1]


def ready(url):
    for _ in range(100):
        try:
            with urlopen(url,timeout=1) as r:
                if r.status==200:return
        except Exception:
            time.sleep(.2)
    raise RuntimeError('Local test server did not become ready: '+url)


def main():
    http,app=port(),port()
    env=dict(os.environ,STREAMLIT_BROWSER_GATHER_USAGE_STATS='false')
    with tempfile.TemporaryFile() as log:
        servers=[subprocess.Popen([sys.executable,'-m','http.server',str(http),'--bind','127.0.0.1'],cwd=ROOT,stdout=log,stderr=log),
                 subprocess.Popen([sys.executable,'-m','streamlit','run','county_siting/dashboard.py','--server.address','127.0.0.1','--server.port',str(app),'--server.headless','true'],cwd=ROOT,env=env,stdout=log,stderr=log)]
        try:
            ready(f'http://127.0.0.1:{http}/outputs/2025/REPORT.html')
            ready(f'http://127.0.0.1:{app}/_stcore/health')
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True)
                page=browser.new_page(viewport={'width':1450,'height':1050},accept_downloads=True)
                errors=[];external=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                def route(r):
                    if r.request.url.startswith(('http://127.0.0.1:','ws://127.0.0.1:','data:','blob:')):r.continue_()
                    else:external.append(r.request.url);r.abort()
                page.route('**/*',route)
                page.goto(f'http://127.0.0.1:{http}/outputs/2025/REPORT.html',wait_until='networkidle')
                assert page.get_by_text('Executive findings',exact=True).is_visible()
                assert page.locator('img').count()>=10
                assert page.evaluate('Array.from(document.images).every(i=>i.complete && i.naturalWidth>0)')
                page.screenshot(path='/tmp/county_siting_report.png')
                page.goto(f'http://127.0.0.1:{http}/outputs/2025/annual_cost_map.html',wait_until='networkidle')
                page.wait_for_selector('.js-plotly-plot')
                assert page.evaluate("document.querySelector('.js-plotly-plot').data.length")==255
                page.screenshot(path='/tmp/county_siting_interactive_map.png')
                page.goto(f'http://127.0.0.1:{app}',wait_until='networkidle')
                page.get_by_test_id('stMetricValue').filter(has_text='Carson County').wait_for(timeout=30000)
                page.get_by_role('button',name='Download current county results').wait_for(timeout=30000)
                with page.expect_download() as event:
                    page.get_by_role('button',name='Download current county results').click()
                download=event.value
                rows=list(csv.DictReader(Path(download.path()).read_text().splitlines()))
                assert len(rows)==254 and all(len(r['county_fips'])==5 for r in rows)
                with page.expect_download() as event:
                    page.get_by_role('button',name='Download active configuration').click()
                assert 'pue: 1.3' in Path(event.value.path()).read_text()
                page.get_by_text('Stop',exact=True).wait_for(state='hidden',timeout=30000)
                page.get_by_role('button',name='equal_nonproximity',exact=True).click()
                page.get_by_role('heading',name='Selected scenario: equal_nonproximity',exact=True).wait_for(timeout=30000)
                page.get_by_test_id('stMetricValue').filter(has_text='Parmer County').wait_for(timeout=30000)
                page.get_by_text('Stop',exact=True).wait_for(state='hidden',timeout=30000)
                with page.expect_download() as event:
                    page.get_by_role('button',name='Download active configuration').click()
                selected_config=Path(event.value.path()).read_text()
                assert 'selected_scenario: equal_nonproximity' in selected_config
                # The map remains in dollars, with a distinct star trace for the preference winner.
                map_figure=page.get_by_test_id('stPlotlyChart').first
                assert map_figure.locator('.js-plotly-plot').evaluate("el => el.data.some(t => t.name === 'Best under selected scenario' && t.text.includes('Parmer County'))")
                page.get_by_role('heading',name='Texas county data-center screening',exact=True).scroll_into_view_if_needed()
                page.wait_for_timeout(500)
                page.screenshot(path='/tmp/county_siting_dashboard.png')
                assert not errors,errors
                browser.close()
                result={'report_images':'loaded','interactive_polygon_traces':254,'dashboard_counties':len(rows),'csv_download':'passed','configuration_download':'passed','scenario_row_click':'equal_nonproximity -> Parmer County; map and exported configuration updated','page_errors':errors,'external_requests_blocked':external}
                (ROOT/'outputs/2025/browser_verification.json').write_text(json.dumps(result,indent=2)+'\n')
                print(json.dumps(result))
        finally:
            for proc in servers:
                proc.terminate()
            for proc in servers:
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()


if __name__=='__main__':main()
