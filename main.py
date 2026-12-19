"""Запуск: python main.py --limit 20 --rate 55 --markup 25"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import prom
from crawler import crawl, make_fetcher
from sites import books_toscrape as site


def positive(value: str) -> float:
    number = float(value.replace(",", "."))
    if number <= 0:
        raise argparse.ArgumentTypeError("має бути більше нуля")
    return number


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Парсер товарів постачальника у файл імпорту Prom.ua")
    p.add_argument("--url", default=site.START_URL, help="сторінка каталогу, з якої почати")
    p.add_argument("--limit", type=int, default=20, help="скільки товарів зібрати (0 — усі)")
    p.add_argument("--rate", type=positive, default=1.0, help="курс валюти постачальника до гривні")
    p.add_argument("--markup", type=float, default=0.0, help="націнка у відсотках")
    p.add_argument("--delay", type=float, default=0.5, help="пауза між запитами, секунд")
    p.add_argument("--translations", help="CSV із перекладами назв і описів")
    p.add_argument("-o", "--output", default="prom_import.xlsx", help="файл результату")
    return p.parse_args(argv)


def main(argv: list[str] | None = None, fetch=None) -> int:
    args = parse_args(argv)
    try:
        translations = prom.load_translations(args.translations) if args.translations else None
    except OSError as error:
        print(f"Не вдалося прочитати файл перекладів: {error}")
        return 1

    products, errors = crawl(site, fetch or make_fetcher(args.delay), args.url, args.limit or None)
    if not products:
        print("Не зібрано жодного товару.")
        for url, error in errors[:5]:
            print(f"  {url}: {error}")
        return 1

    workbook = prom.build_workbook(products, rate=args.rate, markup=args.markup, translations=translations)
    output = Path(args.output)
    try:
        workbook.save(output)
    except PermissionError:
        print(f"Не вдалося записати {output}: закрийте цей файл в Excel і запустіть ще раз.")
        return 1

    incomplete = [(p, prom.problems(p)) for p in products if prom.problems(p)]
    print(f"\nГотово: {len(products)} товарів -> {output.resolve()}")
    print(f"Пропущено сторінок через помилки: {len(errors)}")
    print(f"Товарів із незаповненими полями: {len(incomplete)}")
    for product, found in incomplete[:10]:
        print(f"  {product.name}: {', '.join(found)}")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
