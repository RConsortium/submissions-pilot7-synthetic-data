"""Exercise genuine synthetic build evidence and the shared human review form."""

import argparse
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright
from browser import PREFIX, PreviewHandler


NOTE = 'AUTOMATED UI TEST - pending human review'


def check_study(page, study, expected_findings, expected_datasets, screenshots=None, offline=False):
    expect(page.locator('[data-finding-id]')).to_have_count(expected_findings)
    expect(page.get_by_role('table', name='Built synthetic datasets').locator('tbody tr')).to_have_count(expected_datasets)
    expect(page.locator('.synthetic-development')).to_contain_text('Human analysis review pending')
    search = page.locator('[data-findings-search]')
    search.fill('no-finding-can-match-this-value')
    expect(page.locator('[data-finding-id]:visible')).to_have_count(0)
    search.fill('')
    page.locator('[data-findings-kind]').select_option('gap')
    assert page.locator('[data-finding-id]:visible:not([data-kind="gap"])').count() == 0
    page.locator('[data-findings-kind]').select_option('all')
    finding = page.locator('[data-finding-id]').first
    identifier = finding.get_attribute('data-finding-id')
    finding.locator('summary').first.click()
    # The same form, wording and hand-over as every pilot finding.
    form = finding.locator('form.trace-human-review')
    expect(form.locator('h3')).to_have_text('Human Review')
    expect(form.locator('legend')).to_have_text([
        'Do you agree with this finding? Required', 'Is this finding critical to the analysis? Required',
        'Which option do you recommend? Optional'])
    ledger = page.locator('.synthetic-development .review-ledger')
    expect(ledger).to_contain_text(f'0 of {expected_findings} reviewed in this tab')
    expect(ledger.get_by_role('button', name='Download your reviews')).to_be_disabled()
    form.get_by_role('radio', name='Agree', exact=True).check()
    expect(finding.locator('[data-development-review]')).to_have_text('Your review: Draft')
    form.get_by_role('radio', name='Critical', exact=True).check()
    option = form.locator('[name="option"]').first
    option.check()
    chosen = option.input_value()
    form.locator('textarea[name="comment"]').fill(NOTE)
    expect(finding.locator('[data-development-review]')).to_have_text('Your review: Saved locally')
    expect(ledger).to_contain_text(f'1 of {expected_findings} reviewed in this tab')
    page.evaluate("window.open = (url) => { window.openedReview = url; return {}; }")
    if offline:
        page.evaluate("Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: async (text) => { window.copiedReview = text; }}})")
        form.get_by_role('button', name='Copy review', exact=True).click()
        expect(form.locator('.trace-review-feedback')).to_contain_text('Review copied')
        shared = page.evaluate('window.copiedReview')
    else:
        form.get_by_role('button', name='Submit review on GitHub', exact=True).click()
        shared = parse_qs(urlsplit(page.evaluate('window.openedReview')).query)['body'][0]
        assert f'/studies/{study}/?v=' in shared and f'#finding-{identifier})' in shared, shared
    for text in ['**Agreement:** Agree', '**Criticality:** Critical', f'**Recommended option:** {chosen}', NOTE, f'**Finding:** `{identifier}`']:
        assert text in shared, shared
    with page.expect_download() as download:
        ledger.get_by_role('button', name='Download your reviews').click()
    assert download.value.suggested_filename.startswith(f'{study}-analysis-review-') and download.value.suggested_filename.endswith('.md')
    document = Path(download.value.path()).read_text()
    assert document.startswith('# Review of ') and document.count('\n## ') == 1 and NOTE in document, document
    page.reload()
    expect(page.locator(f'[data-finding-id="{identifier}"] textarea[name="comment"]')).to_have_value(NOTE)
    expect(ledger).to_contain_text(f'1 of {expected_findings} reviewed in this tab')
    if screenshots:
        screenshots.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(screenshots / f'{study}-desktop.png'), full_page=True)
    page.set_viewport_size({'width': 390, 'height': 844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), 'page overflows phone viewport'
    if screenshots:
        page.screenshot(path=str(screenshots / f'{study}-phone.png'), full_page=True)
    page.set_viewport_size({'width': 1440, 'height': 1000})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site-dir', type=Path, required=True)
    parser.add_argument('--offline-review', type=Path)
    parser.add_argument('--browser-path')
    parser.add_argument('--screenshots', type=Path)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(PreviewHandler, directory=str(args.site_dir.resolve())))
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=args.browser_path)
            context = browser.new_context(viewport={'width': 1440, 'height': 1000}, accept_downloads=True)
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            origin = f'http://127.0.0.1:{server.server_port}{PREFIX}'
            for study, findings, datasets in [('kn189', 17, 27), ('kn564', 19, 24)]:
                page.goto(origin + f'/studies/{study}/')
                expect(page.locator('.review-hero h1')).to_have_text(study.upper())
                expect(page.locator('.spec-line').first).to_be_visible()
                expect(page.locator('[data-table-for]').first).to_be_visible()
                expect(page.get_by_role('link', name='All synthetic studies')).to_have_attribute('href', origin + '/synthetic/')
                page.get_by_role('button', name='Analysis development', exact=True).click()
                check_study(page, study, findings, datasets, args.screenshots)
                coverage_link = page.locator('a[href^="#finding-"]').first
                anchor = coverage_link.get_attribute('href')
                coverage_link.click()
                expect(page.locator(anchor)).to_have_attribute('open', '')
                page.reload()
                expect(page.locator(anchor)).to_have_attribute('open', '')
                href = page.locator('.synthetic-downloads a').first.get_attribute('href')
                assert href.startswith(origin + '/evidence/dashboard/synthetic/' + study)
                assert page.request.get(href).ok
                citation = page.locator('.synthetic-finding blockquote a').first.get_attribute('href')
                assert citation.startswith('https://cdn.clinicaltrials.gov/large-docs/') and '#page=' in citation, citation
            assert not errors, errors
            context.close()
            if args.offline_review:
                # Managed browsers may prohibit file: navigation. Serve the exact
                # portable bytes locally and check that no external request occurs.
                portable = ThreadingHTTPServer(('127.0.0.1', 0), partial(
                    PreviewHandler, directory=str(args.offline_review.resolve().parent)))
                portable_worker = Thread(target=portable.serve_forever, daemon=True)
                portable_worker.start()
                try:
                    local_origin = f'http://127.0.0.1:{portable.server_port}{PREFIX}'
                    offline = browser.new_page(viewport={'width': 1440, 'height': 1000}, accept_downloads=True)
                    offline.on('pageerror', lambda error: errors.append(str(error)))
                    requests = []
                    offline.on('request', lambda request: requests.append(request.url))
                    offline.goto(local_origin + '/' + args.offline_review.name)
                    check_study(offline, 'kn189', 17, 27, offline=True)
                    offline.locator('#study').select_option('kn564')
                    expect(offline.locator('[data-finding-id]')).to_have_count(19)
                    expect(offline.get_by_role('heading', name='KN564 study review')).to_be_visible()
                    assert not errors, errors
                    assert all(url.startswith((local_origin, 'data:')) for url in requests), requests
                    if args.screenshots:
                        offline.screenshot(path=str(args.screenshots / 'portable-kn564.png'))
                finally:
                    portable.shutdown()
                    portable.server_close()
                    portable_worker.join()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        worker.join()
    print('Synthetic browser checks passed: both studies, measured findings, filters, linked citations, downloads, shared review form and Markdown hand-over, phone layout and portable review with no external requests.')


if __name__ == '__main__':
    main()
