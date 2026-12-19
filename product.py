"""Товар у вигляді, не залежному від сайту-джерела."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Product:
    sku: str
    name: str
    url: str
    price: float | None = None
    currency: str = "UAH"
    description: str = ""
    category: str = ""
    images: list[str] = field(default_factory=list)
    in_stock: bool = False
    quantity: int | None = None
    characteristics: dict[str, str] = field(default_factory=dict)
