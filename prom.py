"""Формування файлу імпорту Prom.ua (XLSX, дві вкладки).

Назви колонок і ліміти — з довідки Prom.ua «Імпорт через Excel»:
https://support.prom.ua/hc/uk/articles/360004960817
"""

from __future__ import annotations

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from product import Product

PRODUCT_HEADERS = [
    "Код_товару",
    "Назва_позиції",
    "Назва_позиції_укр",
    "Опис",
    "Опис_укр",
    "Тип_товару",
    "Ціна",
    "Валюта",
    "Одиниця_виміру",
    "Посилання_зображення",
    "Наявність",
    "Кількість",
    "Номер_групи",
    "Назва_групи",
    "Ідентифікатор_товару",
]
CHARACTERISTIC_HEADERS = ["Назва_Характеристики", "Одиниця_виміру_Характеристики", "Значення_Характеристики"]
GROUP_HEADERS = ["Номер_групи", "Назва_групи", "Назва_групи_укр"]

MAX_SKU, MAX_NAME_RU, MAX_NAME_UK, MAX_DESCRIPTION, MAX_GROUP = 25, 110, 130, 12160, 100


def load_translations(path: str | Path) -> dict[str, dict[str, str]]:
    """CSV з колонками sku;name_uk;description_uk;name_ru;description_ru (порожні можна пропускати)."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        return {row["sku"]: row for row in csv.DictReader(file, delimiter=";") if row.get("sku")}


def final_price(price: float | None, rate: float = 1.0, markup: float = 0.0) -> float | None:
    """Ціна постачальника -> ціна для магазину: курс і націнка у відсотках."""
    if price is None:
        return None
    return round(price * rate * (1 + markup / 100), 2)


def problems(product: Product) -> list[str]:
    """Чого бракує, щоб Prom прийняв товар коректно."""
    result = []
    if not product.sku:
        result.append("немає ідентифікатора")
    if not product.name:
        result.append("немає назви")
    if not product.description:
        result.append("немає опису")
    if not product.price or product.price <= 0:
        result.append("немає ціни")
    if not product.images:
        result.append("немає фото")
    return result


def _clean(text: str, limit: int) -> str:
    return ILLEGAL_CHARACTERS_RE.sub("", text).strip()[:limit]


def _append(sheet, values: list) -> None:
    sheet.append(values)
    for cell in sheet[sheet.max_row]:
        # Текст із чужого сайту, що починається з «=», не має ставати формулою.
        if isinstance(cell.value, str) and cell.value.startswith("="):
            cell.data_type = "s"


def build_workbook(
    products: list[Product],
    *,
    rate: float = 1.0,
    markup: float = 0.0,
    translations: dict[str, dict[str, str]] | None = None,
) -> Workbook:
    """rate — курс валюти постачальника до гривні; якщо rate=1, валюта джерела зберігається."""
    translations = translations or {}
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Export Products Sheet"
    groups_sheet = wb.create_sheet("Export Groups Sheet")

    max_chars = max((len(p.characteristics) for p in products), default=0)
    _append(sheet, PRODUCT_HEADERS + CHARACTERISTIC_HEADERS * max_chars)
    _append(groups_sheet, GROUP_HEADERS)

    groups: dict[str, int] = {}
    for product in products:
        group_number = None
        if product.category:
            if product.category not in groups:
                groups[product.category] = len(groups) + 1
                name = _clean(product.category, MAX_GROUP)
                _append(groups_sheet, [groups[product.category], name, name])
            group_number = groups[product.category]

        text = translations.get(product.sku, {})
        name_ru = text.get("name_ru") or product.name
        name_uk = text.get("name_uk") or product.name
        description_ru = text.get("description_ru") or product.description
        description_uk = text.get("description_uk") or product.description

        row = [
            _clean(product.sku, MAX_SKU),
            _clean(name_ru, MAX_NAME_RU),
            _clean(name_uk, MAX_NAME_UK),
            _clean(description_ru, MAX_DESCRIPTION),
            _clean(description_uk, MAX_DESCRIPTION),
            "r",
            final_price(product.price, rate, markup),
            "UAH" if rate != 1.0 else product.currency,
            "шт.",
            ", ".join(product.images),
            "+" if product.in_stock else "-",
            product.quantity,
            group_number,
            _clean(product.category, MAX_GROUP),
            product.sku,
        ]
        for key, value in product.characteristics.items():
            row += [key, "", value]
        _append(sheet, row)

    sheet.freeze_panes = "A2"
    for column, width in zip("ABCDEFGHIJ", [20, 40, 40, 50, 50, 12, 10, 8, 10, 50]):
        sheet.column_dimensions[column].width = width
    groups_sheet.column_dimensions["B"].width = groups_sheet.column_dimensions["C"].width = 30
    return wb
