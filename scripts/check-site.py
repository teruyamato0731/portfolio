"""Check the public portfolio's principal pages and responsive layout."""

import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1] / "docs"


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.references = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if identity := attrs.get("id"):
            if identity in self.ids:
                raise AssertionError(f"Duplicate ID: {identity}")
            self.ids.add(identity)
        for attr in ("href", "src"):
            if value := attrs.get(attr):
                self.references.append(value)
        if value := attrs.get("srcset"):
            self.references.extend(part.strip().split()[0] for part in value.split(","))


def local_links():
    for name in ("index.html", "about.html"):
        source = ROOT / name
        page = Page()
        page.feed(source.read_text())
        for reference in page.references:
            url = urlsplit(reference)
            if url.scheme or url.netloc:
                continue
            if not url.path:
                if url.fragment:
                    assert url.fragment in page.ids, (name, reference)
                continue
            target = source.parent / unquote(url.path)
            assert target.exists() or target.with_suffix(".html").is_file(), (name, reference)
    print("Local links and resources: OK")


def check_dates(page):
    dates = page.locator("time")
    assert dates.count() > 0
    for date in dates.all():
        value = date.inner_text()
        assert re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", value)
        assert date.get_attribute("datetime") is None
        assert date.evaluate("(element) => getComputedStyle(element).userSelect") != "none"
        selected = date.evaluate("""(element) => {
            const selection = window.getSelection();
            const range = document.createRange();
            range.selectNodeContents(element);
            selection.removeAllRanges();
            selection.addRange(range);
            const text = selection.toString();
            selection.removeAllRanges();
            return text;
        }""")
        assert selected == value
    assert re.fullmatch(r"（\d+歳）", page.locator("#age").inner_text())


def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        for width in (320, 375, 768, 1280):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.route("https://**", lambda route: route.abort())
            page.goto((ROOT / "index.html").as_uri())
            check_dates(page)
            assert page.locator(".project-card").count() == 6
            assert page.locator("#About").get_by_text("ベスト4", exact=False).count() > 0
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), width
            assert page.locator("a[href='https://github.com/teruyamato0731/anbai']").is_visible()
            for public_url in (
                "https://pypi.org/project/pidstack/",
                "https://teruyamato0731.github.io/pidstack-playground/",
                "https://zenn.dev/teruyamato0731/articles/84dfd4b3f4d2e4",
                "https://zenn.dev/teruyamato0731/articles/e3ed00f6f69abb",
            ):
                assert page.locator(f"a[href='{public_url}']").is_visible()
            assert page.locator(".project-card").get_by_text("cpprefjp", exact=True).count() == 0
            assert page.locator("a[href*='cpprefjp']").count() == 0
            if width <= 768:
                page.locator(".hamburger-button label").click()
                assert page.get_by_role("navigation").locator("a[href='#Works']").is_visible()
            page.goto((ROOT / "about.html").as_uri())
            check_dates(page)
            assert page.locator("#Skills").get_by_text("ROS 2", exact=False).count() > 0
            assert page.locator("a[href*='cpprefjp']").count() == 0
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), width
            page.close()
            print(f"Browser viewport {width}px: OK")
        browser.close()


if __name__ == "__main__":
    local_links()
    browser()
