#!/usr/bin/env python3
"""Exercise complete real-data review bundles in a browser, with no write actions."""

import argparse
import gzip
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from threading import Thread
import urllib.parse

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "/review/project"


class PreviewHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if not self.path.startswith(PREFIX + "/"):
            self.send_error(404)
            return
        super().do_GET()

    def translate_path(self, path):
        return super().translate_path(path.removeprefix(PREFIX))

    def log_message(self, *_args):
        pass


def capture(page, directory, name):
    if directory:
        directory.mkdir(parents=True, exist_ok=True)
        page.evaluate("document.activeElement.blur();window.scrollTo(0,0)")
        page.screenshot(
            path=str(directory / name),
            full_page=not page.locator("dialog[open]").count(), animations="disabled"
        )


def assert_text_contrast(page, selector):
    """Check the reported small text against its actual rendered background (WCAG AA)."""
    failures = page.locator(selector).evaluate_all(r"""elements => {
      const rgb = text => (text.match(/[\d.]+/g) || []).map(Number);
      const lum = color => color.slice(0, 3).map(v => {
        const s = v / 255; return s <= .04045 ? s / 12.92 : ((s + .055) / 1.055) ** 2.4;
      }).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
      return elements.filter(el => el.getClientRects().length).flatMap(el => {
        let bg = [255, 255, 255], node = el;
        for (; node; node = node.parentElement) {
          const c = rgb(getComputedStyle(node).backgroundColor);
          if (c.length === 3 || c[3] === 1) { bg = c; break; }
        }
        let opacity = 1;
        for (let n = el; n; n = n.parentElement) opacity *= Number(getComputedStyle(n).opacity);
        const fg = rgb(getComputedStyle(el).color).map((v, i) => v * opacity + bg[i] * (1 - opacity));
        const a = lum(fg), b = lum(bg);
        const ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
        return ratio >= 4.5 ? [] : [{ text: el.textContent, ratio }];
      });
    }""")
    assert not failures, failures


def check_finding_columns(page, issues, screenshots):
    """Column filtering keeps input focus and adjustable widths on both layouts."""
    rows = page.locator('.consistency-table tbody tr.review-issue')
    expect(page.locator('.report-filters, #finding-comparison')).to_have_count(0)
    expect(page.locator('.finding-filters input, .finding-filters select')).to_have_count(7)
    page.locator('#finding-dataset').fill('ADSL')
    page.locator('#finding-variable').fill('BMIBL')
    expect(rows).to_have_count(sum(i['dataset'] == 'ADSL' and 'BMIBL' in i.get('variable', '') for i in issues))
    page.locator('#finding-dataset').fill('BMIBL')
    expect(rows).to_have_count(0)
    page.locator('#finding-dataset').fill('ADSL')
    selected = next(i for i in issues if i['dataset'] == 'ADSL' and i.get('variable') == 'BMIBL'
                    and i['comparison'] == 'documented_rules' and i['impact']['status'] == 'observed')
    issue_query = selected['title']
    query = page.locator('#finding-issue')
    query.press_sequentially(issue_query, delay=10)
    expect(query).to_be_focused()
    expect(query).to_have_value(issue_query)
    expect(rows).to_have_count(1)
    expect(rows.locator('h3')).to_have_text(selected['title'])
    page.locator('#finding-impact').fill('subjects differ')
    page.locator('#finding-kind').select_option(selected['kind'])
    page.locator('#finding-critical').select_option(selected['critical']['status'])
    page.locator('#finding-agent').select_option(selected['review'])
    page.locator('#finding-review').select_option('unreviewed')
    expect(rows).to_have_count(1)
    assert dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(page.url).fragment.partition('?')[2]))['issueSearch'] == issue_query
    page.reload()
    expect(query).to_have_value(issue_query)
    expect(page.locator('#finding-dataset')).to_have_value('ADSL')
    expect(page.locator('#finding-variable')).to_have_value('BMIBL')
    expect(page.locator('#finding-impact')).to_have_value('subjects differ')
    expect(page.locator('#finding-review')).to_have_value('')
    expect(rows).to_have_count(1)
    if screenshots:
        page.locator('.consistency-table').screenshot(path=str(screenshots / 'finding-column-filter-table.png'))
    widths = {}
    for key in ['impact', 'issue']:
        handle = page.locator(f'[data-finding-table] [data-resize-column="{key}"]')
        before = int(handle.get_attribute('aria-valuenow'))
        handle.focus()
        handle.press('ArrowRight')
        expect(handle).to_have_attribute('aria-valuenow', str(before + 10))
        widths[key] = before + 10
    handle = page.locator('[data-finding-table] [data-resize-column="issue"]')
    box = handle.bounding_box()
    page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
    page.mouse.down()
    page.mouse.move(box['x'] + box['width'] / 2 + 40, box['y'] + box['height'] / 2, steps=4)
    page.mouse.up()
    widths['issue'] += 40
    expect(handle).to_have_attribute('aria-valuenow', str(widths['issue']))
    capture(page, screenshots, 'finding-column-filters.png')
    query.fill('no such finding')
    expect(query).to_be_focused()
    expect(page.locator('.consistency-table tbody')).to_contain_text('No issues match')
    page.get_by_role('button', name='Clear filters', exact=True).click()
    expect(rows).to_have_count(len(issues))
    for selector in ['#finding-search', '#finding-dataset', '#finding-variable', '#finding-issue', '#finding-impact', '#finding-kind', '#finding-agent', '#finding-critical', '#finding-review']:
        expect(page.locator(selector)).to_have_value('')
    page.get_by_role('button', name='SDTM -> ADaM', exact=True).click()
    page.get_by_role('button', name='Consistency findings', exact=True).click()
    for key, width in widths.items():
        expect(page.locator(f'[data-finding-table] [data-resize-column="{key}"]')).to_have_attribute('aria-valuenow', str(width))
    page.set_viewport_size({'width': 375, 'height': 1000})
    page.locator('#finding-dataset').fill('ADSL')
    page.locator('#finding-variable').fill('BMIBL')
    page.locator('#finding-issue').fill(issue_query)
    expect(rows).to_have_count(1)
    expect(page.locator('#finding-critical')).to_be_visible()
    expect(page.locator('#finding-review')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    capture(page, screenshots, 'finding-column-filters-phone.png')
    page.get_by_role('button', name='Clear filters', exact=True).click()
    page.set_viewport_size({'width': 1600, 'height': 1000})
    expect(rows).to_have_count(len(issues))


def assert_page_fits(page, selector):
    assert page.locator(selector).evaluate("""region => {
      const last = region.querySelector('tbody tr:last-child');
      return region.scrollHeight <= region.clientHeight + 1 &&
        last.getBoundingClientRect().bottom <= region.getBoundingClientRect().bottom + 1;
    }"""), selector + " clips the selected page of rows"


def check_workbook(workbook):
    """Exercise sheet selection, keyboard access and independent comparison tables."""
    tabs = workbook.get_by_role('tablist', name='Worksheets').get_by_role('tab')
    panels = workbook.locator('.workbook-sheet:visible')
    expect(panels).to_have_count(1)
    assert workbook.locator('body').evaluate(
        'body => body.getBoundingClientRect().height <= innerHeight'
    ), 'Worksheet controls and tables should fit within the viewer'
    tabs.first.focus()
    tabs.first.press('End')
    expect(tabs.last).to_have_attribute('aria-selected', 'true')
    expect(panels).to_have_count(1)
    tabs.last.press('Home')
    expect(tabs.first).to_have_attribute('aria-selected', 'true')
    workbook.get_by_role('button', name='Compare worksheets', exact=True).click()
    expect(panels).to_have_count(2)
    tabs.nth(2).click()
    expect(panels).to_have_count(3)
    table = workbook.locator('#sheet-3 .workbook-table')
    table.evaluate('table => table.scrollTop = 80')
    offset = table.evaluate('table => table.scrollTop')
    assert offset > 0, 'Worksheet tables scroll independently of the tabs'
    assert workbook.locator('#sheet-1 .workbook-table').evaluate('table => table.scrollTop') == 0
    tabs.nth(2).click()
    expect(panels).to_have_count(2)
    tabs.nth(2).click()
    expect(panels).to_have_count(3)
    assert table.evaluate('table => table.scrollTop') == offset
    assert workbook.locator('[id]').evaluate_all(
        'elements => new Set(elements.map(e => e.id)).size === elements.length'
    ), 'Worksheet comparison must preserve unique citation anchors'
    tabs.first.click()
    tabs.nth(1).click()
    tabs.nth(2).click()  # The last selected worksheet cannot be deselected.
    expect(panels).to_have_count(1)
    workbook.get_by_role('button', name='Close worksheet comparison', exact=True).click()
    expect(panels).to_have_count(1)
    expect(workbook.locator('#sheet-3')).to_be_visible()
    tabs.nth(2).click()  # Selecting the current sheet keeps it open.
    expect(panels).to_have_count(1)
    workbook.locator('body').evaluate("() => location.hash = 'sheet-2-row-1'")
    expect(workbook.locator('#sheet-2-row-1')).to_be_visible()
    expect(panels).to_have_count(1)


def assert_yaml_context(page, specification, inputs, intermediates):
    focus = specification["resolved"]["lineage"]["focus"]
    for name, span in focus["inputs"].items():
        line = page.locator(f'#spec-L{span["start"]}')
        if name in inputs:
            expect(line).not_to_have_attribute("hidden", "")
        else:
            expect(line).to_have_attribute("hidden", "")
    span = focus["output_columns"]
    expect(page.locator(f'#spec-L{span["start"]}')).to_have_attribute("hidden", "")
    shown = page.locator('.spec-line[data-intermediate]:visible').evaluate_all(
        "lines => [...new Set(lines.map(line => line.dataset.intermediate))]"
    )
    assert set(shown) == set(intermediates), (shown, intermediates)


def check(browser, base, site_dir, screenshots):
    context = browser.new_context(viewport={"width": 1600, "height": 1000}, reduced_motion="reduce",
                                  permissions=["clipboard-read", "clipboard-write"])
    context.route(
        "https://giscus.app/client.js",
        lambda r: r.fulfill(body="", content_type="application/javascript"),
    )
    errors = []
    context.on("weberror", lambda e: errors.append(str(e.error)))
    catalog = json.loads(
        (site_dir / "evidence/dashboard/cdiscpilot01/catalog.json").read_text()
    )
    adsl = next(d for d in catalog["datasets"] if d["name"] == "ADSL")
    dm = next(i["table"] for i in adsl["inputs"] if i["alias"] == "DM")
    ex = next(i["table"] for i in adsl["inputs"] if i["alias"] == "EX")
    page = context.new_page()

    def open_trace(row):
        row.get_by_role("button", name="Start review", exact=True).click()
        trace = page.locator("dialog.trace-review-dialog")
        expect(trace).to_be_visible()
        expect(trace.locator(".trace-introduction, .trace-basis, .trace-measurements, #trace-data, #trace-assessment")).to_have_count(0)
        return trace

    def open_workspace(row):
        # The finding's variable name opens its affected subjects in the workspace.
        if page.locator("dialog.trace-review-dialog").count():
            page.keyboard.press("Escape")
            expect(page.locator("dialog.trace-review-dialog")).to_have_count(0)
        row.locator("th [data-finding]").click()
        expect(page.locator(".trace-workspace-note")).to_be_visible()

    def assert_issue_listing(items, all_items):
        """Filters and grouped-check totals must match the published review model."""
        rows = page.locator('.consistency-table tbody tr[data-finding-id]')
        expect(rows).to_have_count(len(items))
        assert set(rows.evaluate_all('rows => rows.map(row => row.dataset.findingId)')) == {
            item['id'] for item in items
        }
        check_count = len({key for item in items for key in item['check_ids']})
        issue_label = 'issue' if len(all_items) == 1 else 'issues'
        check_label = 'check' if check_count == 1 else 'checks'
        count_text = f'{len(items)} of {len(all_items)} {issue_label} \u00b7 {check_count} supporting {check_label}'
        comparison = dict(urllib.parse.parse_qsl(
            urllib.parse.urlsplit(page.url).fragment.partition('?')[2])).get('comparison')
        if comparison:
            comparison_labels = {'input_output': 'Input -> output logic', 'source_documents': 'Source documents',
                                 'documented_rules': 'Documented rules', 'dataset_define': 'Dataset vs Define-XML'}
            count_text += f' Comparison: {comparison_labels.get(comparison, comparison)} Remove'
        expect(page.locator('.result-count')).to_have_text(count_text)
        if not items:
            expect(page.locator('.consistency-table tbody')).to_contain_text('No issues match')

    def assert_coverage(report):
        items = report.get('coverage_items', [])
        coverage = page.locator('.coverage-gaps')
        expect(coverage).to_have_count(1 if items else 0)
        if not items:
            return
        label = 'check' if len(items) == 1 else 'checks'
        expect(coverage.locator('summary')).to_have_text(
            f'Study coverage gaps: {len(items)} {label} not assessed')
        if coverage.get_attribute('open') is None:
            coverage.locator('summary').click()
        expect(coverage.locator('li')).to_have_text([
            f"{'.'.join(filter(None, [item.get('dataset'), item.get('variable')])) or 'Study'}: "
            f"{item.get('reason') or item.get('title') or 'Assessment unavailable.'}"
            for item in items
        ])
        expect(coverage).to_contain_text('do not establish a data discrepancy')

    study = base + "/studies/cdiscpilot01/"
    # Treatment codes use DM; exposure dates retain EX and its matching keys.
    for name in ["cdiscpilot01", "submission-pilot3", "submission-pilot5"]:
        url = base + f"/studies/{name}/#{name}/datasets/ADSL?focus=output."
        study_model = json.loads((site_dir / f"evidence/dashboard/{name}/catalog.json").read_text())
        dataset = next(d for d in study_model["datasets"] if d["name"] == "ADSL")
        spec = json.loads((site_dir / f'evidence/dashboard/{name}/{dataset["spec"]}').read_text())
        page.goto(url + "TRT01AN")
        expect(page.locator('.review-tabs button')).to_have_text([
            'SDTM -> ADaM', 'Consistency findings', 'Define-XML comparison', 'Source documents'
        ])
        expect(page.locator('.input-group [data-panel]')).to_have_count(1)
        expect(page.locator('.input-group [data-domain="DM"]')).to_be_visible()
        expect(page.locator('.input-group [data-domain="EX"]')).to_have_count(0)
        assert_yaml_context(page, spec, {"DM"}, set())
        expect(page.locator('[data-line-node="spec.TRT01A"]').first).not_to_be_visible()
        if name == "cdiscpilot01":
            capture(page, screenshots, "focused-treatment-specification.png")
        page.goto(url + "TRTSDT")
        expect(page.locator('.input-group [data-domain="EX"]')).to_be_visible()
        expect(page.locator('.input-group [data-domain="EX"] .key-badge')).not_to_have_count(0)
        # All three packages share the study layer's first-dose rule.
        assert_yaml_context(page, spec, {"DM", "EX"}, set())
        # The merged findings UI applies to every published pilot study.
        page.get_by_role("button", name="Consistency findings", exact=True).click()
        study_report = json.loads((site_dir / f"evidence/dashboard/{name}/report.json").read_text())
        issues = study_report["review"]["issues"]
        checks = study_report["review"]["counts"]["checks"]
        assert checks == len({key for item in issues for key in item['check_ids']})
        expect(page.locator(".consistency-summary")).to_contain_text(f"{len(issues)} findings awaiting review")
        expect(page.locator(".reference-summary")).to_be_visible()
        expect(page.locator(".consistency-summary")).to_be_visible()
        expect(page.locator(".reference-summary h2")).to_have_text("ADaM derivation")
        expect(page.locator(".reference-summary")).to_contain_text("100% of ADaM datasets matched by using yamaa framework")
        expect(page.locator(".comparison-explanation li")).to_have_text([
            "Generated ADaM dataset agreement measures reproduction of the generated ADaM datasets using yamaa framework.",
            "Consistency review checks agreement between ADaM dataset and Define-XML.",
            "Findings can remain open even when reproduced ADaM dataset agreement is 100%.",
        ])
        expect(page.locator(".consistency-summary .your-progress")).to_have_count(0)
        expect(page.get_by_role("button", name="View consistency findings", exact=True)).to_have_count(0)
        critical = sum(i["critical"]["status"] == "yes" for i in issues)
        expect(page.locator(".consistency-summary .critical-counts")).to_contain_text(f"{critical} critical;")
        assert_issue_listing(issues, issues)
        assert_coverage(study_report)
        expect(page.locator(".consistency-table .filter-label")).to_have_text([
            "Dataset", "Variable", "Critical finding", "Type", "Documented rule vs data", "Issue", "Evidence"
        ])
        expect(page.locator("#issue-review")).to_have_count(0)
        for issue in issues:
            row = page.locator(f'[data-finding-id="{issue["id"]}"]')
            expect(row.locator(".issue-summary")).to_have_text(issue["title"])
            expect(row.locator(".issue-summary > *")).to_have_count(1)
            expect(row.locator(".issue-impact")).to_have_text(re.compile(r"^Documented rule vs data: (\d+ subjects? differ|Differences observed|No differences in tested data|Not measured)$"))
            for cell_class in ("issue-critical", "issue-type"):
                expect(row.locator(f".{cell_class} .status")).to_have_count(1)
                expect(row.locator(f".{cell_class} p, .{cell_class} small")).to_have_count(0)
        assert page.locator(".issue-summary").evaluate_all(
            "cells => cells.every(cell => getComputedStyle(cell).overflow === 'visible' "
            "&& getComputedStyle(cell.querySelector('h3')).whiteSpace === 'nowrap')"
        )
        expect(page.locator(".issue-status")).to_have_count(0)
        page.locator(".skip-findings").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#finding-table")).to_be_focused()
        page.set_viewport_size({"width": 1440, "height": 900})
        page.locator('.consistency-table tbody tr.review-issue').first.scroll_into_view_if_needed()
        expect(page.locator('.consistency-table tbody tr.review-issue').first).to_be_in_viewport()
        page.set_viewport_size({"width": 1600, "height": 1000})
        expect(page.locator(".consistency-table .finding-evidence")).to_have_count(0)
        expect(page.locator('.finding-filters input, .finding-filters select')).to_have_count(7)
        expect(page.locator('#finding-agent')).to_be_visible()
        trace = open_trace(page.locator('.consistency-table tbody tr.review-issue').first)
        expect(trace.locator('#trace-finding, #trace-sources, #trace-examples, #trace-your-review')).to_have_count(4)
        expect(trace.locator('input[name="side"]')).not_to_have_count(0)
        if name == "submission-pilot5":
            page.keyboard.press('Escape')
            item = next(i for i in issues if not i.get('expected') and not i.get('observed') and i.get('action'))
            trace = open_trace(page.locator(f'[data-finding-id="{item["id"]}"]'))
            expect(trace.locator('#trace-finding')).not_to_contain_text(item['summary'])
            expect(trace.locator('#trace-finding')).not_to_contain_text(item['action'])
            expect(trace.locator('#trace-finding')).not_to_contain_text(item['critical']['reason'])
            expect(trace.get_by_role('radio', name='Neither', exact=True)).to_have_count(1)
            expect(trace.get_by_role('group', name=re.compile('Which source is right'))).to_be_attached()
        capture(page, screenshots, f'{name}-shared-review.png')
        page.keyboard.press('Escape')
        expect(trace).to_have_count(0)
        expect(page.get_by_role("button", name="Copy review context", exact=True)).to_have_count(0)
        page.get_by_role("button", name="Define-XML comparison", exact=True).click()
        expect(page.locator('.define-comparison iframe')).to_have_count(2)
        expect(page.locator('.define-status')).to_contain_text(
            'Metadata matched' if study_model['validation']['define_xml']['comparison'] == 'matched' else 'Metadata differs')
        expect(page.locator('.define-differences tbody tr')).to_have_count(
            len(study_model['validation']['define_xml']['metadata']['differences']))
        expect(page.get_by_role('link', name='Download XML', exact=True)).to_have_count(2)
        for side, label in [('reference', 'Original'), ('candidate', 'yamaa-generated')]:
            frame = page.frame_locator(f'iframe[title="{label} Define-XML"]')
            expect(frame.locator('table').first).to_be_visible()
            expect(frame.locator('body')).to_contain_text('USUBJID')
            expect(page.locator(f'iframe[title="{label} Define-XML"]')).to_have_attribute(
                'src', base + f'/evidence/dashboard/{name}/define/{side}.xml.original.html')
            expect(page.locator('.define-pane').nth(0 if side == 'reference' else 1)
                   .get_by_role('link', name='Open source', exact=True)).to_have_attribute(
                'href', base + f'/evidence/dashboard/{name}/define/{side}.html')
        assert '/define/ADSL' in page.url
        page.reload()
        expect(page.locator('.define-comparison iframe')).to_have_count(2)
        if name == 'cdiscpilot01':
            if screenshots:
                screenshots.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(screenshots / 'define-xml-comparison.png'))
            page.set_viewport_size({'width': 600, 'height': 900})
            panes = page.locator('.define-pane').all()
            first, second = [pane.bounding_box() for pane in panes]
            assert second['y'] >= first['y'] + first['height']
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.set_viewport_size({'width': 1600, 'height': 1000})
    # A layered column always shows its executable composed rule, including
    # when an older shared link requests an authored source view.
    copied = json.loads((site_dir / "evidence/dashboard/cdiscpilot01/specs/adtte.json").read_text())
    for view in ["", "&specView=resolved", "&specView=source:1"]:
        page.goto(base + "/studies/cdiscpilot01/#cdiscpilot01/datasets/ADTTE?focus=output.AGE" + view)
        expect(page.locator(".spec-line.node-selected").first).to_be_visible()
        expect(page.locator("#spec-view, #copy-specification, #spec-caption, .review-footnote")).to_have_count(0)
        expect(page.locator(".spec-pane .pane-footer")).to_have_count(0)
        selected = page.locator(".spec-line.node-selected code").all_text_contents()
        span = copied["resolved"]["lineage"]["spans"]["AGE"]
        composed = copied["resolved"]["text"].split("\n")[span["start"] - 1:span["end"]]
        assert selected == [line or " " for line in composed]
        assert "ADSL.AGE" in "\n".join(selected)
        assert page.locator(".spec-omission:visible").count() > 0
        expect(page.locator(".spec-pane").get_by_role("link", name="Open source", exact=True)).to_have_attribute(
            "href", re.compile(re.escape(copied["resolved"]["path"])))
        page.reload()
        expect(page.locator(".spec-line.node-selected code")).to_have_text(selected)
    capture(page, screenshots, "composed-specification.png")
    # The page was just reloaded, so this is its first route change. The route
    # stays in the page: instant navigation must not refetch the page and
    # replace the mounted dashboard while it renders the new view.
    page.evaluate("document.getElementById('study-dashboard').dataset.routeProbe = 'kept'")
    page_path = urllib.parse.urlsplit(study).path
    refetched = []

    def page_refetch(request):
        if request.resource_type in ("xhr", "fetch") and urllib.parse.urlsplit(request.url).path == page_path:
            refetched.append(request.url)

    page.on("request", page_refetch)
    page.goto(study + "#cdiscpilot01/datasets/ADSL")
    # The previous ADTTE view also shows 3 rows, 3 subjects and no sidebar;
    # wait for the ADSL inputs before measuring the layout.
    expect(page.locator(".input-group h3")).to_have_text(["DM - Demographics"])
    expect(page.locator("#output-table tbody tr")).to_have_count(3)
    expect(page.locator("#subject-summary")).to_contain_text("3 /")
    expect(page.locator(".md-sidebar--primary")).not_to_be_visible()
    expect(page.locator("#study-dashboard")).to_have_attribute("data-route-probe", "kept")
    page.remove_listener("request", page_refetch)
    assert not refetched, f"A route change refetched the page: {refetched}"
    assert page.locator("#study-dashboard").bounding_box()["width"] >= 0.95 * 1600
    expect(
        page.locator("#copy-view, #wide-mode, .provenance, [data-export]")
    ).to_have_count(0)
    expect(
        page.locator(
            '.review-tabs [data-view="comments"], .review-tabs [data-view="findings"]'
        )
    ).to_have_count(0)
    source = page.get_by_role("link", name="Study source", exact=True)
    assert (
        source.get_attribute("href")
        == f'https://github.com/RConsortium/submissions-pilot7-synthetic-data/tree/{catalog["revision"]}/cdiscpilot01'
    )
    title = page.locator(".review-hero h1").bounding_box()
    links = page.locator(".hero-actions").bounding_box()
    assert title["x"] + title["width"] < links["x"] < title["x"] + title["width"] + 50
    assert abs(links["y"] - title["y"]) < 15
    expect(page.locator("#input-picker summary")).to_have_text("Select domain (1)")
    expect(page.locator("#output-picker summary")).to_have_text("Select domain (1)")
    expect(page.locator('#input-table th[data-node="DM.STUDYID"]')).to_have_class("key-column")
    expect(page.locator('#output-table th[data-node="output.USUBJID"] .key-badge')).to_have_text("Key")
    # Outside clicks, focus changes and Escape dismiss selection popovers.
    page.locator("#subject-summary").click()
    page.locator("#subject-search").fill(catalog["subjects"][0])
    expect(page.locator("[data-subject-option]:visible")).to_have_count(1)
    page.locator("#record-search").click()
    expect(page.locator("#subject-picker")).not_to_have_attribute("open", "")
    page.locator("#subject-summary").click()
    page.keyboard.press("Escape")
    expect(page.locator("#subject-picker")).not_to_have_attribute("open", "")
    page.locator("#subject-summary").click()
    page.locator("#subject-search").fill("")
    page.locator("#record-search").focus()
    expect(page.locator("#subject-picker")).not_to_have_attribute("open", "")
    # Independent input/output page sizes, original ordering, and all subjects.
    page.locator("#subject-summary").click()
    page.get_by_role("button", name="Select all", exact=True).click()
    page.locator("#subject-summary").click()
    expect(page.locator("#output-table tbody tr")).to_have_count(10)
    expect(page.locator("#input-table tbody tr")).to_have_count(10)
    assert page.locator("#output-table tbody th").all_text_contents() == [
        str(i) for i in range(1, 11)
    ]
    assert_page_fits(page, "#input-table")
    assert_page_fits(page, "#output-table")
    ten_row_height = page.locator("#input-table").bounding_box()["height"]
    for size in [25, 50, 100]:
        page.get_by_label("DM input rows per page", exact=True).select_option(str(size))
        expect(page.locator("#input-table tbody tr")).to_have_count(size)
        page.get_by_label("ADSL output rows per page", exact=True).select_option(
            str(size)
        )
        expect(page.locator("#output-table tbody tr")).to_have_count(size)
        assert_page_fits(page, "#input-table")
        assert_page_fits(page, "#output-table")
        assert page.locator("#input-table").bounding_box()["height"] > ten_row_height
    page.get_by_label("ADSL output rows per page", exact=True).select_option("25")
    expect(page.locator("#input-table tbody tr")).to_have_count(100)
    page.get_by_role("button", name="Next ADSL output rows", exact=True).click()
    expect(page.locator("#output-footer")).to_contain_text("26-50 of 254")
    assert page.locator("#output-table tbody th").all_text_contents() == [
        str(i) for i in range(26, 51)
    ]
    page.locator("#output-select").select_option("reference")
    expect(page.locator("#output-table tbody tr")).to_have_count(25)
    page.locator("#output-select").select_option("derived")
    for name in ["DM input rows per page", "ADSL output rows per page"]:
        page.get_by_label(name, exact=True).select_option("10")
    assert_page_fits(page, "#input-table")
    assert_page_fits(page, "#output-table")
    assert page.locator("#input-table").bounding_box()["height"] < ten_row_height + 5
    # Specification, area split and table columns resize with keyboard and pointer.
    before = page.locator(".spec-pane").bounding_box()["width"]
    page.locator("#spec-resizer").focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator("#spec-resizer")).to_have_attribute("aria-valuenow", "27")
    assert page.locator(".spec-pane").bounding_box()["width"] > before
    before = page.locator(".input-group").bounding_box()["height"]
    page.locator("#data-resizer").focus()
    page.keyboard.press("ArrowDown")
    expect(page.locator("#data-resizer")).to_have_attribute("aria-valuenow", "52")
    assert page.locator(".input-group").bounding_box()["height"] > before
    handle = page.get_by_role("separator", name="Resize DM.ARM column", exact=True)
    handle.focus()
    page.keyboard.press("ArrowRight")
    expect(handle).to_have_attribute("aria-valuenow", "130")
    box = handle.bounding_box()
    page.mouse.move(box["x"] + 3, box["y"] + 5)
    page.mouse.down()
    page.mouse.move(box["x"] + 43, box["y"] + 5)
    page.mouse.up()
    expect(handle).to_have_attribute("aria-valuenow", "170")
    card = page.locator(f"#panel-i-{dm}")
    before = card.bounding_box()["width"]
    page.get_by_role("button", name="Widen DM input panel", exact=True).click()
    assert card.bounding_box()["width"] > before + 70
    page.get_by_role("button", name="Reset layout", exact=True).click()
    expect(page.locator("#spec-resizer")).to_have_attribute("aria-valuenow", "25")
    # Manual multiple input and output choices remain open while choosing datasets.
    page.locator("#input-picker summary").click()
    page.locator(f'[data-input-dataset="{ex}"]').check()
    expect(page.locator("#input-picker")).to_have_attribute("open", "")
    expect(page.locator(".input-group [data-panel]")).to_have_count(2)
    page.locator("#record-search").click()
    expect(page.locator("#input-picker")).not_to_have_attribute("open", "")
    page.locator("#output-picker summary").click()
    page.locator('[data-output-dataset="ADAE"][type=checkbox]').check()
    expect(page.locator(".output-group [data-panel]")).to_have_count(2)
    page.locator("#record-search").click()
    # Selecting an output in the comparison changes the specification and follows
    # ADSL-derived inputs all the way back to DM and EX, while displaying AE.
    other = page.locator("#panel-o-ADAE")
    other.locator('button[data-node="output.TRTSDT"]').click()
    expect(page.locator("#dataset-select")).to_have_value("ADAE")
    expect(page.locator('.input-group [data-domain="ADSL"]')).to_be_visible()
    expect(page.locator('.input-group [data-domain="DM"]')).to_be_visible()
    expect(page.locator('.input-group [data-domain="EX"]')).to_be_visible()
    expect(page.locator('.input-group [data-domain="AE"]')).to_be_visible()
    expect(
        page.locator(
            '.input-group [data-domain="EX"] th[data-node="table:' + ex + '.EXSTDTC"]'
        )
    ).to_have_count(1)
    visible = page.locator(
        '.input-group [data-domain="DM"] thead button[data-node]'
    ).all_text_contents()
    assert not any("AGE" in name for name in visible)
    assert page.locator('[data-line-node="spec.TRTSDT"].node-selected').count() > 0
    assert page.locator('.spec-line[data-spec-kind="columns"][hidden]').count() > 0
    adae_spec = json.loads((site_dir / f'evidence/dashboard/cdiscpilot01/{next(d for d in catalog["datasets"] if d["name"] == "ADAE")["spec"]}').read_text())
    assert_yaml_context(page, adae_spec, {"AE", "ADSL"}, {"ADSL_SBJ"})
    expect(page.locator('#panel-o-ADAE th[data-node="output.TRTSDT"]')).to_have_class(
        "node-selected"
    )
    expect(page.locator('[data-line-node="spec.TRTSDT"]').first).to_be_in_viewport()
    expect(page.locator('#panel-o-ADAE th[data-node="output.AESEQ"] .key-badge')).to_have_text("Key")
    assert page.locator('#panel-o-ADAE th.key-column').first.evaluate("e=>getComputedStyle(e).backgroundColor") != page.locator('#panel-o-ADAE th.node-selected').evaluate("e=>getComputedStyle(e).backgroundColor")
    capture(page, screenshots, "connected-datasets.png")
    # All columns can be restored; clearing focus restores manually pinned panels.
    page.locator("#column-mode").select_option("all")
    expect(page.locator(".spec-line[hidden]")).to_have_count(0)
    assert (
        page.locator('.input-group [data-domain="DM"] thead button[data-node]').count()
        > 10
    )
    page.get_by_role("button", name="Clear highlight", exact=True).click()
    expect(page.locator(".node-selected")).to_have_count(0)
    page.locator("#dataset-select").select_option("ADSL")
    page.locator('.input-group [data-domain="DM"] button[data-node="DM.ARM"]').click()
    expect(page.locator('#panel-o-ADSL th[data-node="output.TRT01P"]')).to_have_class(
        "node-related"
    )
    page.get_by_role("button", name="Clear highlight", exact=True).click()
    capture(page, screenshots, "dataset-workspace.png")
    # Restored links retain compared datasets and independently chosen table sizes.
    page.get_by_label("ADSL output rows per page", exact=True).select_option("50")
    bookmark = page.url
    page.reload()
    expect(page.get_by_label("ADSL output rows per page", exact=True)).to_have_value(
        "50"
    )
    expect(page.locator(".output-group [data-panel]")).to_have_count(2)
    shared = context.new_page()
    shared.goto(bookmark)
    expect(shared.get_by_label("ADSL output rows per page", exact=True)).to_have_value(
        "50"
    )
    shared.close()
    # Evidence and bottom-of-page comments retain the selected dataset context.
    page.locator("#dataset-select").select_option("ADAE")
    cdisc_report = json.loads(
        (site_dir / "evidence/dashboard/cdiscpilot01/report.json").read_text()
    )
    cdisc_issues = cdisc_report["review"]["issues"]
    cdisc_checks = cdisc_report["review"]["checks"]
    cdisc_issue_count = len(cdisc_issues)
    expect(page.locator('.review-tabs [data-view="datasets"]')).to_have_text("SDTM -> ADaM")
    expect(page.locator('.review-tabs [data-view="overview"]')).to_have_text("Consistency findings")
    page.locator('.review-tabs [data-view="overview"]').click()
    expect(page.locator('.consistency-summary .summary-value')).to_have_text(
        f"{cdisc_issue_count} findings awaiting review"
    )
    expect(page.locator('.consistency-summary [data-view="overview"]')).to_have_count(0)
    expect(page.locator(".consistency-table")).to_be_visible()
    assert_issue_listing(cdisc_issues, cdisc_issues)
    assert_coverage(cdisc_report)
    expect(page.locator(".review-howto")).to_have_text(
        "Open Start review for the finding's evidence, record both decisions under Human Review."
    )
    expect(page.locator("#view-content h2, #view-content .uncited")).to_have_count(0)
    check_finding_columns(page, cdisc_issues, screenshots)
    # Comparison-scoped links retain their exact filtered model and can be removed.
    for category in ['input_output', 'source_documents', 'dataset_define']:
        page.goto(study + '#cdiscpilot01/overview/ADAE?comparison=' + category)
        filtered = [item for item in cdisc_issues if item['comparison'] == category]
        assert_issue_listing(filtered, cdisc_issues)
        expect(page.locator('.consistency-table tbody')).not_to_contain_text('Executed')
        page.get_by_role('button', name='Remove comparison filter', exact=True).click()
        assert_issue_listing(cdisc_issues, cdisc_issues)
    assert any(item['comparison'] == 'dataset_define' for item in cdisc_issues), (
        'The production bundle must exercise actual dataset/Define-XML metadata findings')
    page.goto(study + '#cdiscpilot01/overview/ADAE?comparison=documented_rules')
    page.locator('#finding-search').fill('ADSL.BMIBL')
    bmi_issues = [item for item in cdisc_issues
                  if item['dataset'] == 'ADSL' and item['variable'] == 'BMIBL'
                  and item['comparison'] == 'documented_rules']
    assert len(bmi_issues) == 1, 'The documented BMI formula must remain one grouped finding'
    bmi_issue = bmi_issues[0]
    assert_issue_listing(bmi_issues, cdisc_issues)
    expect(page.locator(".finding-evidence")).to_have_count(0)
    trace = open_trace(page.locator(".consistency-table tbody tr"))
    # The open finding is part of the shareable state; this one is alone in the filtered list.
    assert "review=" in page.url and "ADSL.BMIBL" in page.url
    expect(trace.locator(".trace-review-footer")).to_contain_text("Finding 1 of 1 in the current list")
    expect(trace.get_by_role("button", name=re.compile(r"finding in list"))).to_have_count(0)
    # The review shows example subjects itself; the workspace opens from the finding's row.
    expect(trace.locator("[data-finding]")).to_have_count(0)
    # The simplified review omits the separate GitHub and technical sections.
    expect(trace.locator("#trace-discussion, .trace-technical")).to_have_count(0)
    expect(trace.locator('[data-trace-section="trace-discussion"]')).to_have_count(0)
    popup = page.locator("dialog.review-source-dialog")
    capture(page, screenshots, "consistency-review.png")
    open_workspace(page.locator(".consistency-table tbody tr.review-issue"))
    capture(page, screenshots, "source-evidence.png")
    trace = open_trace(page.locator(".trace-workspace-note"))
    trace.get_by_role("button", name="View source", exact=True).first.click()
    expect(popup.locator("iframe")).to_have_attribute(
        "src", re.compile(r"define-adam\.xml.*#ADSL\.BMIBL$")
    )
    cited = popup.locator("iframe").get_attribute("src")
    assert b"BMIBL" in page.request.get(cited.split("#")[0]).body()
    page.keyboard.press("Escape")
    expect(popup).to_have_count(0)
    expect(trace).to_be_visible()
    page.keyboard.press("Escape")
    expect(trace).to_have_count(0)
    page.locator('.review-tabs [data-view="datasets"]').click()
    page.get_by_role("button", name="Close source evidence", exact=True).click()
    expect(page.locator("#comments-host script")).to_have_attribute(
        "data-term", "pilot7/studies/cdiscpilot01/ADSL"
    )
    expect(page.get_by_role("region", name="Comments", exact=True)).to_be_visible()
    expect(page.locator("#comments-heading")).to_have_text("Comments")
    expect(page.locator("#review-comments .section-heading p")).to_have_count(0)
    expect(page.locator("#comments-host script")).to_have_attribute("data-reactions-enabled", "0")
    expect(page.get_by_role("button", name="Copy review context", exact=True)).to_have_count(0)
    expect(page.locator("#share-fallback, #share-url")).to_have_count(0)
    page.locator('.review-tabs [data-view="materials"]').click()
    expect(page.locator("#view-content h2, #view-content h3")).to_have_count(0)
    primary_tabs = page.get_by_role("tablist", name="Document 1 files", exact=True)
    primary_tabs.get_by_role("tab", name="define-adam.xml", exact=True).click()
    expect(page.locator("#source-frame")).to_have_attribute("title", "Original XML HTML: define-adam.xml")
    expect(page.frame_locator("#source-frame").locator("table").first).to_be_visible()
    expect(page.locator("#document-select, #document-mode")).to_have_count(0)
    expect(page.get_by_role("link", name="Original document", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="Published upstream source", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="Source manifest", exact=True)).to_have_count(0)
    expect(page.locator(".source-viewer-heading")).not_to_contain_text("cdiscpilot01/spec/")
    expect(page.locator(".source-viewer-heading").get_by_role("link", name="Source", exact=True)).to_have_attribute("href", f'https://github.com/RConsortium/submissions-pilot7-synthetic-data/blob/{catalog["revision"]}/cdiscpilot01/spec/define/define-adam.xml')
    page.evaluate("window.originalSourceFrame=document.querySelector('#source-frame')")
    page.get_by_role("button", name="Compare side by side", exact=True).click()
    expect(page.locator(".source-pane")).to_have_count(2)
    secondary_tabs = page.get_by_role("tablist", name="Document 2 files", exact=True)
    expect(secondary_tabs.get_by_role("tab", name="define-adam.xml", exact=True)).to_be_disabled()
    secondary_tabs.get_by_role("tab", name="SAP.pdf", exact=True).click()
    expect(page.locator("#source-frame-compare")).to_have_attribute("src", re.compile(r"SAP\.pdf$"))
    assert page.evaluate("window.originalSourceFrame===document.querySelector('#source-frame')")
    left = page.locator(".source-pane").nth(0).bounding_box()
    right = page.locator(".source-pane").nth(1).bounding_box()
    assert left["x"] + left["width"] <= right["x"] and abs(left["y"] - right["y"]) < 2
    page.evaluate("window.comparedSourceFrame=document.querySelector('#source-frame-compare')")
    primary_tabs.get_by_role("tab", name="define-sdtm.xml", exact=True).click()
    assert page.evaluate("window.comparedSourceFrame===document.querySelector('#source-frame-compare')")
    primary_tabs.get_by_role("tab", name="define-adam.xml", exact=True).click()
    # Background requests (repository facts, PDF viewers) keep the network busy in CI.
    expect(page.locator("#source-frame")).to_have_attribute("title", "Original XML HTML: define-adam.xml")
    expect(page.frame_locator("#source-frame").locator("table").first).to_be_visible()
    capture(page, screenshots, "source-documents-side-by-side.png")
    page.reload()
    expect(page.locator(".source-pane")).to_have_count(2)
    expect(page.locator("#source-frame-compare")).to_have_attribute("src", re.compile(r"SAP\.pdf$"))
    page.set_viewport_size({"width": 375, "height": 1000})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert page.locator(".source-pane").nth(1).bounding_box()["y"] > page.locator(".source-pane").nth(0).bounding_box()["y"]
    page.set_viewport_size({"width": 1600, "height": 1000})
    page.get_by_role("button", name="Close comparison", exact=True).click()
    expect(page.locator(".source-pane")).to_have_count(1)
    primary_tabs = page.get_by_role("tablist", name="Document 1 files", exact=True)
    primary_tabs.get_by_role("tab", name="define-adam.xml", exact=True).focus()
    page.keyboard.press("End")
    expect(primary_tabs.get_by_role("tab").last).to_have_attribute("aria-selected", "true")
    expect(primary_tabs.get_by_role("tab").last).to_be_focused()
    page.keyboard.press("Home")
    expect(primary_tabs.get_by_role("tab").first).to_have_attribute("aria-selected", "true")
    expect(primary_tabs.get_by_role("tab").first).to_be_focused()
    expect(page.frame_locator("#source-frame").locator("table").first).to_be_visible()
    capture(page, screenshots, "original-xml.png")
    page.locator('.review-tabs [data-view="overview"]').click()
    page.get_by_role("button", name="Clear filters", exact=True).click()
    expect(page.locator(".consistency-table tbody tr")).not_to_have_count(0)
    page.locator("#finding-kind").select_option("inconsistent")
    assert_issue_listing([item for item in cdisc_issues if item['kind'] == 'inconsistent'], cdisc_issues)
    expect(page.locator(".consistency-table tbody")).not_to_contain_text("Executed")
    page.locator("#finding-search").fill("no such source rule")
    expect(page.locator(".consistency-table tbody")).to_contain_text(
        "No issues match"
    )
    # Related checks form one issue; the primary trace is concise and its full
    # evidence remains available. Source links and impact subjects still work.
    page.get_by_role("button", name="Clear filters", exact=True).click()
    page.locator("#finding-search").fill("HEIGHTBL*100")
    rule = page.locator(".consistency-table tbody tr.review-issue")
    assert_issue_listing(bmi_issues, cdisc_issues)
    expect(rule.locator("h3")).to_have_text(bmi_issue['title'])
    bmi_rules = list({check['rule']['id']: check['rule'] for check in cdisc_checks
                      if check['id'] in bmi_issue['check_ids'] and check.get('rule')}.values())
    assert bmi_rules, 'The grouped BMI finding retains its current supporting rule'
    expect(rule.locator(".rule-legend > summary")).to_have_text([item['id'] for item in bmi_rules])
    # Selecting a rule ID states what the rule requires; Escape closes it.
    legend = rule.locator(".rule-legend").first
    legend.locator("summary").click()
    expect(legend.locator(".rule-popover")).to_be_visible()
    expect(legend.locator(".rule-popover")).to_contain_text(
        f"{bmi_rules[0]['id']}: {bmi_rules[0]['title']}")
    expect(legend.locator('.rule-popover')).to_contain_text(bmi_rules[0]['statement'])
    page.keyboard.press("Escape")
    expect(legend.locator(".rule-popover")).to_be_hidden()
    trigger = rule.get_by_role("button", name="Start review", exact=True)
    trigger.focus()
    page.keyboard.press("Enter")
    trace = page.locator(".trace-review-dialog")
    expect(trace).to_be_visible()
    expect(trace.locator(".quote-source + blockquote").first).to_contain_text("WEIGHTBL / ((HEIGHTBL*100)**2)")
    # Start review keeps the evidence and human review; #249 removed the
    # agent and automated criticality assessment prose from the dialog.
    expect(trace).not_to_contain_text("Agent review:")
    expect(trace).not_to_contain_text("Automated criticality assessment:")
    expect(trace.locator("#trace-sources")).not_to_contain_text("adrg.pdf")
    expect(trace.locator("#trace-sources pre.spec-lines").first).to_be_visible()
    expect(trace.locator("#trace-examples h3")).to_have_text("Subject examples")
    expect(trace.locator(".trace-data-table thead")).not_to_contain_text("yamaa output")
    expect(trace.locator(".trace-cell-difference").first).to_be_visible()
    expect(trace.locator("pre.spec-lines mark").first).to_be_visible()
    code_context = trace.locator(".trace-source-grid pre.spec-lines").first

    def assert_context_layout():
        assert code_context.evaluate("""(pre) => {
          const rows = [...pre.querySelectorAll('.context-line')];
          const bounds = pre.getBoundingClientRect();
          return rows.length > 1 && rows.every(row => {
            const number = row.querySelector('.context-line-number').getBoundingClientRect();
            const text = row.querySelector('.context-line-text').getBoundingClientRect();
            return Math.abs(number.top - text.top) < 1 && text.left >= number.right;
          }) && getComputedStyle(rows[0]).whiteSpace === 'pre'
            && bounds.right <= pre.closest('.issue-citation').getBoundingClientRect().right;
        }""")

    assert_context_layout()
    assert_text_contrast(page, ".trace-form-body small, .trace-record-context, .context-line-number")
    capture(page, screenshots, "documented-rules.png")
    page.set_viewport_size({"width": 390, "height": 844})
    assert_context_layout()
    code_context.focus()
    page.keyboard.press("ArrowRight")
    capture(page, screenshots, "full-context-mobile.png")
    page.set_viewport_size({"width": 1600, "height": 1000})
    trace.get_by_role("button", name="View source", exact=True).first.click()
    expect(page.locator("dialog.review-source-dialog iframe")).to_have_attribute(
        "src", re.compile(r"define-adam\.xml.*#ADSL\.BMIBL$"))
    expect(page.frame_locator("dialog.review-source-dialog iframe").locator(".yamaa-cited")).to_contain_text("BMIBL")
    page.get_by_role("button", name="Close source", exact=True).click()
    expect(page.locator("dialog.review-source-dialog")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(trace).to_have_count(0)
    page.locator('.review-tabs [data-view="overview"]').click()
    open_workspace(rule)
    expect(page.locator("#subject-summary")).to_contain_text(f"{bmi_issue['impact']['subject_count']} /")
    page.get_by_role("button", name="Close source evidence", exact=True).click()
    page.locator('.review-tabs [data-view="overview"]').click()
    page.get_by_role("button", name="Clear filters", exact=True).click()
    page.locator("#finding-search").fill("ADSL")
    listed_count = sum(i['dataset'] == 'ADSL' for i in cdisc_issues)
    expect(rule).to_have_count(listed_count)
    expect(rule.locator(".finding-evidence")).to_have_count(0)
    # The footer walks observed differences and reloaded links reopen the same finding.
    trace = open_trace(rule.first)
    expect(trace.locator(".trace-review-footer")).to_contain_text(f"Finding 1 of {listed_count} in the current list")
    trace.get_by_role("button", name="Next finding in list", exact=True).click()
    expect(trace.locator(".trace-review-footer")).to_contain_text(f"Finding 2 of {listed_count} in the current list")
    page.set_viewport_size({"width": 390, "height": 844})
    expect(trace.get_by_role("button", name="Previous finding in list", exact=True)).to_be_in_viewport()
    trace.get_by_role("button", name="Previous finding in list", exact=True).click()
    expect(trace.locator(".trace-review-footer")).to_contain_text(f"Finding 1 of {listed_count} in the current list")
    trace.get_by_role("button", name="Next finding in list", exact=True).click()
    page.set_viewport_size({"width": 1600, "height": 1000})
    reopened = trace.locator("#trace-review-title").inner_text()
    linked = page.url
    page.keyboard.press("Escape")
    assert "review=" not in page.url
    page.goto(linked)
    expect(page.locator("dialog.trace-review-dialog #trace-review-title")).to_have_text(reopened)
    page.keyboard.press("Escape")
    page.locator('#finding-search').fill('BMIBLGR1')
    assert_issue_listing([item for item in cdisc_issues if item['variable'] == 'BMIBLGR1'], cdisc_issues)
    page.locator('#finding-search').fill('VISNUMEN')
    assert_issue_listing([item for item in cdisc_issues if item['variable'] == 'VISNUMEN'], cdisc_issues)
    page.get_by_role("button", name="Clear filters", exact=True).click()
    for status in ("yes", "no", "needs_review"):
        page.locator("#finding-critical").select_option(status)
        assert_issue_listing([item for item in cdisc_issues if item['critical']['status'] == status], cdisc_issues)
    page.locator("#finding-critical").select_option("yes")
    page.reload()
    expect(page.locator("#finding-critical")).to_have_value("yes")
    assert_issue_listing([item for item in cdisc_issues if item['critical']['status'] == 'yes'], cdisc_issues)
    page.get_by_role("button", name="Clear filters", exact=True).click()
    expect(page.locator("#finding-critical")).to_have_value("")
    assert_issue_listing(cdisc_issues, cdisc_issues)
    page.locator("#finding-search").fill("ADAE.TRTEMFL")
    assert_issue_listing([item for item in cdisc_issues if item['dataset'] == 'ADAE' and item['variable'] == 'TRTEMFL'], cdisc_issues)
    page.get_by_role("button", name="Clear filters", exact=True).click()
    page.locator("#finding-search").fill("ADAE.AOCC01FL")
    aocc_issues = [item for item in cdisc_issues
                   if item['dataset'] == 'ADAE' and item['variable'] == 'AOCC01FL']
    assert_issue_listing(aocc_issues, cdisc_issues)
    selection_issue = next(item for item in aocc_issues if item['impact']['status'] == 'observed')
    selection = page.locator(f'[data-finding-id="{selection_issue["id"]}"]')
    trace = open_trace(selection)
    expect(trace.locator("[data-trace-status]")).to_have_count(0)
    expect(trace.get_by_role("button", name="Download review", exact=True)).to_have_count(0)
    expect(trace.locator("input:checked")).to_have_count(0)
    examples = cdisc_report['trace_examples']['ADAE.AOCC01FL']
    assert len([item for item in examples['calculations'] if item['reading'] == 'literal']) == 1
    affected_examples = [item for item in examples['subjects']
                         if item['id'] in selection_issue['impact']['subjects']]
    displayed_examples = (affected_examples or examples['subjects'])[:2]
    assert len(displayed_examples) == 2, 'Exercise two actual subject examples and their tab navigation'
    expect(trace.get_by_role('tablist', name='Example subjects').get_by_role('tab')).to_have_text(
        [item['id'] for item in displayed_examples])
    expect(trace.locator(".trace-data-table tbody tr")).to_have_count(len(displayed_examples[0]['rows']))
    first_term = next((row['inputs']['AEDECOD'] for row in displayed_examples[0]['rows']
                       if row.get('inputs', {}).get('AEDECOD')), None)
    assert first_term, 'Actual dictionary-term input is retained with the example calculation'
    expect(trace.locator('.trace-data-table')).to_contain_text(first_term)
    second_subject = displayed_examples[1]['id']
    trace.get_by_role("tab", name=second_subject, exact=True).click()
    expect(trace.get_by_role("tab", name=second_subject, exact=True)).to_be_in_viewport()
    expect(trace.locator(".trace-data-table")).to_be_in_viewport()
    expect(trace.locator(".trace-data-table tbody tr")).to_have_count(len(displayed_examples[1]['rows']))
    second_term = next((row['inputs']['AEDECOD'] for row in displayed_examples[1]['rows']
                        if row.get('inputs', {}).get('AEDECOD')), None)
    assert second_term
    expect(trace.locator('.trace-data-table')).to_contain_text(second_term)
    capture(page, screenshots, "trace-review-evidence.png")
    trace.get_by_role("link", name="Go to Human Review", exact=True).click()
    expect(trace.get_by_role("button", name="Save locally", exact=True)).to_have_count(0)
    expect(trace.get_by_role("button", name="Copy review instead", exact=True)).to_have_count(0)
    submit_review = trace.get_by_role("button", name="Submit review on GitHub", exact=True)
    submit_review.click()
    expect(trace.locator(".trace-review-feedback")).to_contain_text("Choose both")
    trace.get_by_role("radio", name="Agree", exact=True).check()
    trace.get_by_role("radio", name="Not critical", exact=True).check()
    trace.get_by_role("textbox", name="Comments").fill("Correct the blank query condition; reference flags follow the guide.")
    capture(page, screenshots, "trace-review-form.png")
    original_term = page.locator("#comments-host script").get_attribute("data-term")
    page.evaluate("window.originalCommentsHost=document.querySelector('#comments-host')")
    # GitHub's composer opens in a new tab; the site holds no credentials and this check never reaches GitHub.
    page.evaluate("window.open=url=>{window.openedReview=url;return {}}")
    submit_review.click()
    opened = page.evaluate("window.openedReview")
    composer = urllib.parse.urlsplit(opened)
    assert composer._replace(query="").geturl() == "https://github.com/RConsortium/submissions-pilot7-synthetic-data/discussions/new"
    params = dict(urllib.parse.parse_qsl(composer.query, keep_blank_values=True))
    assert params["category"] == "general"
    assert params['title'] == f"Review: cdiscpilot01 ADAE.AOCC01FL - {selection_issue['title']}"
    prepared = trace.locator("#trace-github-comment")
    text = prepared.input_value()
    assert params["body"] == text
    for fragment in ("**Agreement:** Agree", "**Criticality:** Not critical", selection_issue['id'], catalog["revision"], "blank query",
                     *selection_issue['check_ids']):
        assert fragment in text
    expect(trace.locator(".trace-review-feedback")).to_contain_text("select Start discussion")
    expect(trace.locator(".trace-review-feedback a")).to_have_attribute("href", opened)
    expect(page.locator("#review-comments #comments-host script")).to_have_attribute("data-term", original_term)
    expect(page.locator("#comments-host")).to_have_count(1)
    assert prepared.input_value() == text
    expect(trace.locator("#trace-fix details")).to_have_count(0)
    trace.get_by_role("textbox", name="Comments").fill("Confirm the dermatologic group; reference flags follow the guide.")
    expect(trace.locator("[data-trace-comment-stale]")).to_be_visible()
    submit_review.click()
    expect(trace.locator(".trace-review-feedback")).to_contain_text("select Start discussion")
    expect(prepared).to_have_value(re.compile("Confirm the dermatologic group"))
    expect(trace.locator("[data-trace-comment-stale]")).to_be_hidden()
    trace.get_by_role("textbox", name="Comments").fill("Correct the blank query condition; reference flags follow the guide.")
    submit_review.click()
    expect(trace.locator(".trace-review-feedback")).to_contain_text("select Start discussion")
    # The listing behind the dialog keeps the reviewer's own ledger current.
    expect(page.locator("#review-ledger")).to_contain_text("1 of ")
    expect(page.locator("#review-ledger")).to_contain_text("1 with both decisions; 0 drafts; 1 opened in GitHub or copied")
    expect(page.locator(f'[data-human-review="{selection_issue["id"]}"]')).to_have_text("Your review: Opened in GitHub composer")
    expect(page.locator('.study-review-progress')).to_contain_text(f"1 / {len(cdisc_issues)} reviewed in this study")
    expect(trace.locator('main, aside')).to_have_count(0)
    expect(trace.get_by_role('button', name='Next not reviewed', exact=True)).to_be_enabled()
    capture(page, screenshots, "trace-github-comments.png")
    current_title = trace.locator('#trace-review-title').inner_text()
    trace.get_by_role('button', name='Next not reviewed', exact=True).click()
    expect(trace.locator('#trace-review-title')).not_to_have_text(current_title)
    page.keyboard.press('Escape')
    trace = open_trace(selection)
    # The footer walks the full listing here; the aside still moves between this variable's findings.
    expect(trace.locator(".trace-review-footer")).to_contain_text("in the current list")
    assert set(trace.locator('.trace-review-nav [data-trace-sibling]').evaluate_all(
        'buttons => buttons.map(button => button.dataset.traceSibling)')) == {
            item['id'] for item in aocc_issues
        }
    expect(trace.locator('#trace-specifications, #trace-fix')).to_have_count(0)
    expect(trace.locator('#trace-your-review h3')).to_have_text('Human Review')
    expect(trace.locator('.trace-data-table thead th')).to_have_text([key for key in examples['keys'] if key != examples['subject_key']] +
        examples['input_columns'] + ['ADaM data', 'Documented Rule'])
    expect(page.locator("#review-comments #comments-host script")).to_have_attribute("data-term", original_term)
    assert page.evaluate("window.originalCommentsHost===document.querySelector('#comments-host')")
    expect(trace.get_by_role("radio", name="Agree", exact=True)).to_be_checked()
    trace.get_by_role("link", name="Go to Human Review", exact=True).click()
    page.keyboard.press("Escape")
    expect(selection.get_by_role("button", name="Start review", exact=True)).to_be_focused()
    page.reload()
    trace = open_trace(selection)
    expect(trace.get_by_role("radio", name="Agree", exact=True)).to_be_checked()
    expect(trace.get_by_role("radio", name="Not critical", exact=True)).to_be_checked()
    expect(trace.get_by_role("textbox", name="Comments")).to_have_value(re.compile("blank query"))
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Clear filters", exact=True).click()
    # A finding can belong to a different dataset than the underlying workspace.
    discussion_page = context.new_page()
    discussion_page.goto(study + "#cdiscpilot01/overview/ADSL?findingSearch=ADAE.AOCC01FL")
    expect(discussion_page.locator("#comments-host script")).to_have_attribute("data-term", "pilot7/studies/cdiscpilot01/ADSL")
    discussion_page.locator(".consistency-table [data-trace-issue]").first.click()
    discussion_trace = discussion_page.locator("dialog.trace-review-dialog")
    expect(discussion_trace.locator("#trace-discussion, .trace-technical, #comments-host")).to_have_count(0)
    expect(discussion_page.locator("#review-comments #comments-host script")).to_have_attribute("data-term", "pilot7/studies/cdiscpilot01/ADSL")
    discussion_page.set_viewport_size({"width": 390, "height": 844})
    assert discussion_page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    capture(discussion_page, screenshots, "trace-github-comments-mobile.png")
    discussion_page.keyboard.press("Escape")
    expect(discussion_page.locator("#review-comments #comments-host script")).to_have_attribute("data-term", "pilot7/studies/cdiscpilot01/ADSL")
    discussion_page.close()
    # Pilot and synthetic reports share summary metrics and study tables.
    page.get_by_role("link", name="All pilot studies", exact=True).click()
    report = page.locator(".study-report")
    pilot_studies = [entry for entry in json.loads(
        (site_dir / "evidence/dashboard/index.json").read_text())["studies"]
        if entry.get("kind") != "synthetic"]
    expect(report.locator("#studies + .report-table thead a")).to_have_count(
        len(pilot_studies)
    )
    expect(report.locator("#dataset-results + .report-table thead a")).to_have_count(
        len(pilot_studies)
    )
    matrix = report.locator("#dataset-results + .report-table")
    expect(report).not_to_contain_text("CAR-T for ALL")
    for entry in pilot_studies:
        model = json.loads((site_dir / f"evidence/dashboard/{entry['id']}/catalog.json").read_text())
        if model["status"] == "pending":
            continue
        review = json.loads((site_dir / f"evidence/dashboard/{entry['id']}/report.json").read_text())["review"]
        for dataset in model["datasets"]:
            count = sum(i["dataset"] == dataset["name"] for i in review["issues"])
            label = f"{count} issue{'s' if count != 1 else ''}"
            badge = matrix.get_by_label(f"{label} for {model['title']} / {dataset['name']}", exact=True)
            expect(badge).to_have_text(label)
    expect(report.locator("#dataset-issues-note")).to_contain_text("Each issue counts once")
    expect(report.locator("details")).to_have_count(0)
    expect(report.locator(".report-provenance, #reading, #review-items")).to_have_count(0)
    expect(report).to_contain_text("Subject-Level Analysis Dataset")
    expect(report.locator(".reference-summary")).to_contain_text("100% of ADaM datasets matched by using yamaa framework")
    expect(report.locator(".consistency-summary")).to_contain_text("findings awaiting review")
    expect(report.locator(".comparison-explanation")).to_contain_text("Findings can remain open")
    expect(report.locator("#dataset-results + .report-table .report-status.good")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    nav = page.locator(".md-nav--primary")
    expect(nav).to_contain_text("Pilot studies")
    expect(nav).to_contain_text("Synthetic studies")
    capture(page, screenshots, "study-report.png")
    page.goto(base + "/")
    home = page.locator(".pilot-metrics")
    expect(home).to_contain_text("Datasets matching generated ADaM datasets")
    expect(home).to_contain_text("Cells in matching datasets")
    expect(home).to_contain_text("Consistency review")
    expect(home).to_contain_text("needing assessment")
    expect(home.locator("thead th")).to_have_text([
        "Study", "Generated ADaM dataset agreement", "Consistency review"
    ])
    assert home.evaluate("region => region.scrollWidth <= region.clientWidth + 1")
    capture(page, screenshots, "home-comparison-summary.png")
    page.set_viewport_size({"width": 375, "height": 1000})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert home.evaluate("region => region.scrollWidth <= region.clientWidth + 1")
    capture(page, screenshots, "home-comparison-phone.png")
    page.set_viewport_size({"width": 1600, "height": 1000})
    page.go_back()
    first_badge = matrix.locator("a.report-issues").first
    issue_count = int(first_badge.inner_text().split()[0])
    first_badge.click()
    expect(page.locator("#finding-search")).to_have_value("ADSL")
    expect(page.locator(".consistency-table tbody tr[data-finding-id]")).to_have_count(
        issue_count
    )
    page.go_back()
    # Instant navigation makes the report's relative links absolute.
    report.locator("#studies + .report-table").get_by_role("link", name="CDISC Pilot 01", exact=True).click()
    expect(page.locator('.review-tabs [data-view="overview"]')).to_have_attribute(
        "aria-current", "page"
    )
    page.go_back()
    report.locator("#dataset-results + .report-table").get_by_role("link", name="Submission Pilot 3", exact=True).click()
    expect(page.locator('.review-tabs [data-view="overview"]')).to_have_attribute("aria-current", "page")
    page.locator('.review-tabs [data-view="datasets"]').click()
    expect(page.locator("#output-table tbody tr")).to_have_count(3)
    page.locator('.review-tabs [data-view="materials"]').click()
    page.get_by_role("tablist", name="Document 1 files", exact=True).get_by_role("tab", name="adam-pilot-3.xlsx", exact=True).click()
    expect(page.locator("#source-frame")).to_have_attribute(
        "title", "Excel tables: adam-pilot-3.xlsx"
    )
    expect(page.frame_locator("#source-frame").locator("table").first).to_be_visible()
    expect(
        page.frame_locator("#source-frame").locator("#sheet-1-row-1")
    ).to_be_visible()
    workbook = page.frame_locator("#source-frame")
    assert workbook.locator("body").evaluate("""body =>
      getComputedStyle(body).maxWidth === 'none' &&
      body.getBoundingClientRect().width >= innerWidth - 64
    """), "Workbook tables should use the available viewer width"
    assert workbook.locator("tbody tr").evaluate_all("""rows => rows.every(row =>
      [...row.querySelectorAll('td')].some(cell => cell.textContent.trim())
    )"""), "Workbook tables should omit blank rows"
    check_workbook(workbook)
    capture(page, screenshots, "excel-source-tables.png")
    page.get_by_role("tablist", name="Document 1 files", exact=True).get_by_role("tab", name="define-adam.xml", exact=True).click()
    expect(page.frame_locator("#source-frame").locator("table").first).to_be_visible()
    page.locator('.review-tabs [data-view="datasets"]').click()
    page.locator("#dataset-select").select_option("ADADAS")
    # Composed row templates retain selectable column and row rules.
    expression = page.locator(
        '.spec-line[data-row-node="row.obs"][data-line-node="spec.ADT"]'
    ).first
    expression.click()
    expect(expression).to_have_class("spec-line node-selected")
    expect(expression).to_be_in_viewport()
    expect(
        page.locator(
            '.spec-line[data-spec-kind="columns"][data-line-node="spec.ADT"]'
        ).first
    ).to_have_class("spec-line node-selected")
    expect(
        page.locator(
            '.spec-line[data-row-node="row.obs"][data-line-node="spec.VISIT"]'
        ).first
    ).not_to_be_visible()
    page.locator(
        '.spec-line[data-row-node="row.obs"][data-line-node="row.obs"]'
    ).first.click()
    expect(page.locator('.spec-line[data-row-node="row.obs"]')).not_to_have_count(0)
    expect(
        page.locator('.spec-line[data-row-node="row.obs"]:not(.node-selected)')
    ).to_have_count(0)
    capture(page, screenshots, "focused-row-specification.png")
    page.get_by_role("button", name="Clear highlight", exact=True).click()
    expect(page.locator(".spec-line[hidden]")).to_have_count(0)
    page.goto(base + "/synthetic/")
    synthetic_index = json.loads(
        (site_dir / "evidence/dashboard/synthetic/index.json").read_text()
    )
    synthetic = page.locator("#synthetic-dashboard.study-report")
    expect(synthetic.locator(".report-kpis > div")).to_have_count(5)
    expect(synthetic.get_by_role("table", name="Synthetic study overview").locator("thead th")).to_have_count(1 + len(synthetic_index["studies"]))
    expect(synthetic.get_by_role("table", name="Workflow readiness").locator("tbody tr")).to_have_count(4)
    expect(synthetic.locator(".report-provenance, #reading, .study-card")).to_have_count(0)
    capture(page, screenshots, "synthetic-report.png")
    expect(synthetic.get_by_role("link", name="CAR-T for ALL", exact=True)).to_be_visible()
    for name in ["kn189", "kn564"]:
        page.goto(base + f"/studies/{name}/#{name}/datasets/ADSL?focus=output.AGE")
        expect(page.locator(".review-hero h1")).to_have_text(name.upper())
        expect(page.locator(".review-workbench")).to_be_visible()
        expect(page.locator("#output-table tbody tr")).not_to_have_count(0)
        expect(page.locator('.input-group [data-domain="DM"]')).to_be_visible()
        expect(page.locator(".metric-strip")).to_contain_text("No independent generated ADaM comparison datasets")
        expect(page.locator(".md-sidebar--primary")).not_to_be_visible()
        capture(page, screenshots, name + "-workspace.png")
        page.get_by_role("button", name="Analysis development", exact=True).click()
        expect(page.locator(".synthetic-development")).to_contain_text("Human analysis review pending")
        expect(page.locator(".synthetic-downloads").get_by_role("link", name="(ClinicalTrials.gov)")).to_be_visible()
        capture(page, screenshots, name + "-development.png")
        page.get_by_role("link", name="All synthetic studies", exact=True).click()
        expect(page.locator("#synthetic-dashboard h1")).to_have_text("Synthetic data report")
    page.goto(base + '/studies/submission-pilot5/#submission-pilot5/materials/ADSL'
              '?document=submission-pilot5%2Fspec%2Fsource%2Fprograms%2Fadsl.r&documentSection=L60-L65')
    program = page.frame_locator('#source-frame')
    expect(program.locator('.cited')).to_have_count(6)
    expect(program.locator('#upstream')).to_have_attribute('href', re.compile(r'#L60-L65$'))
    colors = program.locator('.program .c1, .program .s, .program .kr, .program .o').evaluate_all(
        '(nodes) => new Set(nodes.map(node => getComputedStyle(node).color)).size')
    assert colors >= 3, 'R comments, strings and operators have syntax colors'
    positions = program.locator('.cited').evaluate_all(
        '(nodes) => nodes.map(node => ({x: node.getBoundingClientRect().x, y: node.getBoundingClientRect().y}))')
    assert all(b['x'] == a['x'] and b['y'] > a['y'] for a, b in zip(positions, positions[1:])), positions
    capture(page, screenshots, 'r-source-highlighting.png')
    for width in [375, 768, 1600, 2560]:
        page.set_viewport_size({"width": width, "height": 1000})
        for view in ["datasets", "findings", "materials", "define"]:
            page.goto(study + f"#cdiscpilot01/{view}/ADAE?focus=output.TRTSDT")
            if view == "datasets":
                expect(page.locator("#dataset-select")).to_be_visible()
                expect(page.locator("#output-table tbody tr")).not_to_have_count(0)
                assert_page_fits(page, "#output-table")
            elif view == "findings":
                expect(page.get_by_role("region", name="Consistency findings", exact=True)).to_be_visible()
                trace = open_trace(page.locator(".consistency-table tbody tr.review-issue").first)
                expect(trace.locator("#trace-sources")).to_be_visible()
            elif view == "materials":
                expect(page.locator("#source-frame")).to_be_visible()
            else:
                expect(page.locator('.define-comparison iframe')).to_have_count(2)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                width,
                view,
            )
            if width == 375 and view == "datasets":
                page.locator("#subject-summary").click()
                box = page.locator(".subject-popover").bounding_box()
                assert box["x"] >= 0 and box["x"] + box["width"] <= width
                page.locator("#record-search").click()
                capture(page, screenshots, "mobile-workspace.png")
        for path, title in [("synthetic", "Synthetic data report"), ("studies/kn189", "KN189"), ("studies/kn564", "KN564")]:
            page.goto(base + "/" + path + "/")
            expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
            if path == "synthetic":
                expect(page.get_by_role("table", name="Workflow readiness").locator("tbody tr")).to_have_count(4)
            else:
                expect(page.locator("#output-table tbody tr")).not_to_have_count(0)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (width, path)
    page.goto(study + "#cdiscpilot01/datasets/ADAE?focus=output.TRTSDT")
    expect(page.locator("#panel-o-ADAE th.node-selected")).to_have_count(1)
    page.evaluate('document.body.dataset.mdColorScheme="slate"')
    capture(page, screenshots, "dark-workspace.png")
    page.goto(
        study
        + "#cdiscpilot01/datasets/UNKNOWN?subjects=UNKNOWN&outputs=UNKNOWN&rowSearch=%3Cimg%20src=x%3E"
    )
    expect(page.locator("#dataset-select")).to_have_value("ADSL")
    expect(page.locator("#output-table")).to_contain_text("No subjects selected")
    expect(page.locator("#record-search")).to_have_value("<img src=x>")
    expect(page.locator("#view-content img")).to_have_count(0)
    page.goto(study + "#cdiscpilot01/comments/ADAE")
    expect(page.locator("#input-table tbody tr")).not_to_have_count(0)
    expect(page.locator("#review-comments")).to_be_in_viewport()
    assert not errors, errors
    context.close()
    # A failure affects its own panel and remains retryable.
    for mode, scheme in [('light', 'default'), ('dark', 'slate')]:
        first_visit = browser.new_context(color_scheme=mode)
        first_visit.route('https://giscus.app/client.js', lambda route: route.fulfill(body=''))
        themed_page = first_visit.new_page()
        themed_page.goto(base + '/studies/kn189/')
        expect(themed_page.locator('.spec-line').first).to_be_visible()
        assert_text_contrast(themed_page, '.review-table th button small, .line-number')
        themed_page.locator('.review-table th button:has(small):not(:disabled)').first.click()
        assert_text_contrast(themed_page, '.review-table th button small, .line-number')
        expect(themed_page.locator('body')).to_have_attribute('data-md-color-scheme', scheme)
        first_visit.close()

    failure_context = browser.new_context()
    failure_context.route(
        "https://giscus.app/client.js",
        lambda r: r.fulfill(body="", content_type="application/javascript"),
    )
    page = failure_context.new_page()
    attempts = []

    def once(route):
        if not attempts:
            attempts.append(True)
            route.fulfill(status=503, body="Unavailable")
        else:
            route.continue_()

    page.route("**/cdiscpilot01/tables/t000/0.json.gz", once)
    page.goto(study + "#cdiscpilot01/datasets/ADSL")
    expect(page.locator("#input-table .error-state")).to_be_visible()
    expect(page.locator("#output-table tbody tr")).to_have_count(3)
    page.locator("#input-table [data-retry]").click()
    expect(page.locator("#input-table tbody tr")).to_have_count(3)
    failure_context.close()
    decoded_context = browser.new_context()
    page = decoded_context.new_page()
    decoded_context.route(
        "https://giscus.app/client.js",
        lambda r: r.fulfill(body="", content_type="application/javascript"),
    )
    chunk = site_dir / "evidence/dashboard/cdiscpilot01/tables/t000/0.json.gz"
    page.route(
        "**/cdiscpilot01/tables/t000/0.json.gz",
        lambda r: r.fulfill(
            body=gzip.decompress(chunk.read_bytes()), content_type="application/json"
        ),
    )
    page.goto(study + "#cdiscpilot01/datasets/ADSL")
    expect(page.locator("#input-table tbody tr")).to_have_count(3)
    decoded_context.close()

    delayed = browser.new_context()
    delayed.route(
        "https://giscus.app/client.js",
        lambda r: r.fulfill(body="", content_type="application/javascript"),
    )
    page = delayed.new_page()
    pending = []
    page.route(
        "**/cdiscpilot01/tables/t000/1.json.gz", lambda route: pending.append(route)
    )
    page.goto(study + "#cdiscpilot01/datasets/ADSL")
    expect(page.locator("#output-table tbody tr")).to_have_count(3)
    page.locator("#subject-summary").click()
    page.get_by_role("button", name="Select all", exact=True).click()
    expect(page.locator("#input-table")).to_contain_text(
        "Loading selected study records"
    )
    page.locator("#record-search").fill(catalog["subjects"][0])
    expect(page.locator("#input-table")).to_contain_text(
        "Loading selected study records"
    )
    for route in pending:
        route.continue_()
    expect(page.locator("#input-table tbody tr")).to_have_count(1)
    delayed.close()


    independent = browser.new_context()
    independent.route('https://giscus.app/client.js', lambda route: route.fulfill(body=''))
    blocked = []
    audit_requests = []
    independent.route('**/cdiscpilot01/report.json', lambda route: blocked.append(route))
    independent.on('request', lambda request: audit_requests.append(request.url) if '/audit.json' in request.url else None)
    independent_page = independent.new_page()
    independent_page.goto(study + "#cdiscpilot01/datasets/ADSL")
    expect(independent_page.locator('#output-table tbody tr')).to_have_count(3)
    assert not blocked, 'The workspace must not request the findings report'
    with independent_page.expect_request('**/cdiscpilot01/report.json'):
        independent_page.get_by_role('button', name='Consistency findings', exact=True).click()
    independent_page.get_by_role('button', name='SDTM -> ADaM', exact=True).click()
    expect(independent_page.locator('#output-table tbody tr')).to_have_count(3)
    for route in blocked:
        route.continue_()
    independent_page.get_by_role('button', name='Consistency findings', exact=True).click()
    expect(independent_page.locator('a[href$="/audit.json"]')).to_have_count(0)
    assert not audit_requests, 'The dashboard never requests the raw audit'
    independent.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, default=ROOT / "site")
    parser.add_argument("--browser-path")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if not (args.site_dir / "evidence/dashboard/index.json").is_file():
        parser.error("Build real review artifacts first.")
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        partial(PreviewHandler, directory=str(args.site_dir.resolve())),
    )
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=args.browser_path)
            try:
                check(
                    browser,
                    f"http://127.0.0.1:{server.server_port}{PREFIX}",
                    args.site_dir,
                    args.screenshots,
                )
            except Exception:
                if args.screenshots:
                    for n, context in enumerate(browser.contexts):
                        for m, page in enumerate(context.pages):
                            capture(page, args.screenshots, f"failure-{n}-{m}.png")
                raise
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        worker.join()
    print(
        "Browser checks passed: separate pilot/synthetic dashboards, repository source links, 10/25/50/100 row counts, compared datasets, cross-specification lineage, dynamic columns, pane/column resizing, source evidence, original-file tabs and two-pane comparisons, shared URLs, inline comments, responsive layouts, and retryable panel errors. Comment posting/authentication is not exercised."
    )


if __name__ == "__main__":
    main()
