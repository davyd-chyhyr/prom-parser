"""Тести без мережі: HTML-приклади повторюють розмітку сайту."""

import requests
from openpyxl import load_workbook

import main as app
import prom
from crawler import crawl
from product import Product
from sites import books_toscrape as site

LISTING = """
<article class="product_pod"><h3><a href="book-a_1/index.html">A</a></h3></article>
<article class="product_pod"><h3><a href="book-b_2/index.html">B</a></h3></article>
<ul><li class="next"><a href="page-2.html">next</a></li></ul>
"""

PRODUCT = """
<ul class="breadcrumb"><li><a>Home</a></li><li><a>Books</a></li><li><a>Poetry</a></li></ul>
<div id="product_gallery"><img src="../../media/cover.jpg"></div>
<div class="product_main"><h1>Book A</h1><p class="price_color">£51.77</p></div>
<div id="product_description"></div><p>Nice book</p>
<table class="table">
<tr><th>UPC</th><td>abc123</td></tr>
<tr><th>Product Type</th><td>Books</td></tr>
<tr><th>Availability</th><td>In stock (22 available)</td></tr>
</table>
"""

URL = "https://books.toscrape.com/catalogue/book-a_1/index.html"


def test_parse_listing_links_and_next_page():
    links, next_page = site.parse_listing(LISTING, site.START_URL)
    assert links[0] == "https://books.toscrape.com/catalogue/book-a_1/index.html"
    assert next_page == "https://books.toscrape.com/catalogue/page-2.html"


def test_parse_product_fields():
    p = site.parse_product(PRODUCT, URL)
    assert (p.sku, p.name, p.price, p.currency) == ("abc123", "Book A", 51.77, "GBP")
    assert p.category == "Poetry"
    assert p.images == ["https://books.toscrape.com/media/cover.jpg"]
    assert p.in_stock and p.quantity == 22
    assert p.characteristics == {"Тип": "Books"}
    assert prom.problems(p) == []


def test_price_with_rate_and_markup():
    assert prom.final_price(10, rate=50, markup=20) == 600.0
    assert prom.final_price(None, rate=50) is None


def test_problems_are_reported():
    assert set(prom.problems(Product(sku="", name="x", url="u"))) == {
        "немає ідентифікатора",
        "немає опису",
        "немає ціни",
        "немає фото",
    }


def test_crawl_respects_limit_and_survives_broken_page():
    def fetch(url):
        if url.endswith("page-1.html"):
            return LISTING
        if "book-a" in url:
            raise requests.ConnectionError("немає зв'язку")
        if "page-2" in url:
            return "<html></html>"
        return PRODUCT

    products, errors = crawl(site, fetch, site.START_URL, limit=5)
    assert len(products) == 1 and len(errors) == 1


def test_workbook_matches_prom_format(tmp_path):
    product = site.parse_product(PRODUCT, URL)
    product.description = "=HYPERLINK(1)"
    wb = prom.build_workbook([product], rate=50, markup=10, translations={"abc123": {"name_uk": "Книга А"}})
    path = tmp_path / "out.xlsx"
    wb.save(path)

    loaded = load_workbook(path)
    assert loaded.sheetnames == ["Export Products Sheet", "Export Groups Sheet"]
    sheet = loaded.worksheets[0]
    headers = [c.value for c in sheet[1]]
    row = dict(zip(headers, [c.value for c in sheet[2]]))
    assert row["Назва_позиції"] == "Book A"
    assert row["Назва_позиції_укр"] == "Книга А"
    assert row["Ціна"] == 2847.35 and row["Валюта"] == "UAH"
    assert row["Наявність"] == "+" and row["Ідентифікатор_товару"] == "abc123"
    assert headers[-3:] == prom.CHARACTERISTIC_HEADERS
    assert sheet.cell(2, headers.index("Опис") + 1).data_type == "s"  # не формула
    assert loaded.worksheets[1].cell(2, 2).value == "Poetry"


def test_main_end_to_end(tmp_path, capsys):
    def fetch(url):
        return LISTING if "page-" in url else PRODUCT

    out = tmp_path / "result.xlsx"
    assert app.main(["--limit", "2", "-o", str(out)], fetch=fetch) == 0
    assert out.exists()
    assert "Готово: 2 товарів" in capsys.readouterr().out
