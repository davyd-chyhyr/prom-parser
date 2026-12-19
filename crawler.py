"""Обхід сайту: сторінки каталогу -> картки товарів. Із паузами й повторами."""

from __future__ import annotations

import logging
import time
from typing import Callable

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from product import Product

log = logging.getLogger(__name__)


def make_fetcher(delay: float = 0.5, timeout: float = 20) -> Callable[[str], str]:
    """Повертає функцію url -> html з паузою між запитами та трьома повторами."""
    session = requests.Session()
    session.headers["User-Agent"] = "prom-parser/1.0"
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.mount("http://", HTTPAdapter(max_retries=retry))

    def fetch(url: str) -> str:
        time.sleep(delay)
        response = session.get(url, timeout=timeout)
        response.raise_for_status()
        if "charset" not in response.headers.get("Content-Type", "").lower():
            response.encoding = response.apparent_encoding
        return response.text

    return fetch


def crawl(site, fetch: Callable[[str], str], start_url: str, limit: int | None = None):
    """Повертає (товари, помилки). Помилка на одній картці не зупиняє весь збір."""
    products: list[Product] = []
    errors: list[tuple[str, str]] = []
    page: str | None = start_url
    seen_pages: set[str] = set()

    while page and page not in seen_pages:
        seen_pages.add(page)
        try:
            links, next_page = site.parse_listing(fetch(page), page)
        except (requests.RequestException, ValueError) as error:
            errors.append((page, str(error)))
            break
        for link in links:
            if limit is not None and len(products) >= limit:
                return products, errors
            try:
                products.append(site.parse_product(fetch(link), link))
                log.info("%d. %s", len(products), products[-1].name)
            except (requests.RequestException, ValueError) as error:
                errors.append((link, str(error)))
                log.warning("Пропущено %s: %s", link, error)
        page = next_page
    return products, errors
