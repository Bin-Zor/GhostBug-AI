"""Chromium end-to-end checks; optional Playwright dependency, CI only."""
import json
import threading
from http.server import HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect
from ghostbug.dashboard import Handler

def main():
    server=HTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            page=browser.new_page(accept_downloads=True)
            errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}')
            page.locator('#preset').select_option('csharp')
            page.locator('#budget').fill('1000')
            page.locator('#run').click()
            expect(page.locator('#status')).to_have_text('Counterexample found.')
            expect(page.locator('#executed')).to_have_text('1000')
            expect(page.locator('#bug')).to_contain_text('shrink_attempts')
            with TemporaryDirectory() as tmp:
                with page.expect_download() as dl: page.locator('#report').click()
                path=Path(tmp)/'report.json';dl.value.save_as(path)
                report=json.loads(path.read_text());assert report['counterexample']['inputs']=={'amount':250}
                with page.expect_download() as dl: page.locator('#regression').click()
                path=Path(tmp)/'test.py';dl.value.save_as(path)
                compile(path.read_text(),str(path),'exec')
            page.locator('#target').fill('x;')
            page.locator('#run').click()
            expect(page.locator('#status')).to_contain_text('Unsupported C# token')
            assert not errors,errors
            page.set_viewport_size({'width':390,'height':844})
            expect(page.locator('#run')).to_be_visible()
            browser.close()
        print('PASS: Chromium input, live result, report download, regression export and validation')
    finally:
        server.shutdown();server.server_close();thread.join()

if __name__=='__main__':main()
