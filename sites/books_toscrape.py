"""Адаптер сайту books.toscrape.com (навчальний магазин, створений для тренування парсерів).

Щоб перенести парсер на інший сайт, напишіть такий самий модуль із двома функціями:
parse_listing(html, url) -> (посилання на товари, наступна сторінка)
parse_product(html, url) -> Product
"""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from product import Product

START_URL = "https://books.toscrape.com/catalogue/page-1.html"
CURRENCIES = {"£": "GBP", "$": "USD", "€": "EUR"}


def parse_listing(html: str, url: str) -> tuple[list[str], str | None]:
    soup = BeautifulSoup(html, "html.parser")
    links = [urljoin(url, a["href"]) for a in soup.select("article.product_pod h3 a[href]")]
    next_link = soup.select_one("li.next a[href]")
    return links, urljoin(url, next_link["href"]) if next_link else None


def parse_price(text: str) -> tuple[float | None, str]:
    """'£51.77' -> (51.77, 'GBP')."""
    currency = next((code for sign, code in CURRENCIES.items() if sign in text), "UAH")
    match = re.search(r"\d+(?:[.,]\d+)?", text.replace("\xa0", "").replace(" ", ""))
    return (float(match.group().replace(",", ".")) if match else None), currency


def parse_product(html: str, url: str) -> Product:
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one("div.product_main h1")
    if title is None:
        raise ValueError("на сторінці немає назви товару (змінилася розмітка?)")

    table = {
        row.th.get_text(strip=True): row.td.get_text(strip=True)
        for row in soup.select("table.table tr")
        if row.th and row.td
    }
    price_tag = soup.select_one("div.product_main p.price_color")
    price, currency = parse_price(price_tag.get_text() if price_tag else "")

    availability = table.get("Availability", "")
    stock = re.search(r"\((\d+) available\)", availability)

    description = soup.select_one("#product_description ~ p")
    breadcrumbs = soup.select("ul.breadcrumb li a")
    images = [urljoin(url, img["src"]) for img in soup.select("#product_gallery img[src]")]

    characteristics = {}
    if table.get("Product Type"):
        characteristics["Тип"] = table["Product Type"]
    if table.get("Number of reviews"):
        characteristics["Кількість відгуків"] = table["Number of reviews"]

    return Product(
        sku=table.get("UPC", ""),
        name=title.get_text(strip=True),
        url=url,
        price=price,
        currency=currency,
        description=description.get_text(strip=True) if description else "",
        category=breadcrumbs[-1].get_text(strip=True) if len(breadcrumbs) > 2 else "",
        images=images,
        in_stock="In stock" in availability,
        quantity=int(stock.group(1)) if stock else None,
        characteristics=characteristics,
    )
