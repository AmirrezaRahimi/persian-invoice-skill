#!/usr/bin/env python3
"""Persian invoice / pro-forma PDF generator (فاکتور فروش و پیش‌فاکتور).

Usage:
    python make_invoice.py invoice.json            # writes the PDF next to the JSON
    python make_invoice.py invoice.json -o out.pdf

The JSON format is documented in README.md; example.json is a filled sample.
Amounts are integers in the document currency (Rial by default).

Requires: pip install fpdf2 uharfbuzz jdatetime pillow
The Vazirmatn font (SIL OFL) ships next to this script.
"""
import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Optional

try:
    import jdatetime
    from fpdf import FPDF
except ImportError:
    sys.exit("Missing packages. Run:  pip install fpdf2 uharfbuzz jdatetime pillow")

HERE = Path(__file__).resolve().parent
FONT = "Vazirmatn"
FONT_REGULAR = HERE / "Vazirmatn-FD-Regular.ttf"
FONT_BOLD = HERE / "Vazirmatn-FD-Bold.ttf"

PAGE_W, PAGE_H = 297, 210  # landscape A4
MARGIN = 10
GREY = (230, 230, 230)
SIDE_W = 9

TITLES = {"invoice": "فاکتور فروش", "proforma": "پیش فاکتور"}


# ─── Persian numbers and words ──────────────────────────────────────────────

_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_EN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def fa_digits(value) -> str:
    return str(value).translate(_FA)


def fa_amount(value: int) -> str:
    return fa_digits(f"{int(value):,}".replace(",", "٬"))


_ONES = ["", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه"]
_TEENS = ["ده", "یازده", "دوازده", "سیزده", "چهارده", "پانزده", "شانزده", "هفده", "هجده", "نوزده"]
_TENS = ["", "", "بیست", "سی", "چهل", "پنجاه", "شصت", "هفتاد", "هشتاد", "نود"]
_HUNDREDS = ["", "یکصد", "دویست", "سیصد", "چهارصد", "پانصد", "ششصد", "هفتصد", "هشتصد", "نهصد"]
_SCALES = ["", "هزار", "میلیون", "میلیارد", "هزار میلیارد"]


def _below_thousand(n: int) -> str:
    parts = []
    if n >= 100:
        parts.append(_HUNDREDS[n // 100])
        n %= 100
    if 10 <= n < 20:
        parts.append(_TEENS[n - 10])
    else:
        if n >= 20:
            parts.append(_TENS[n // 10])
            n %= 10
        if n:
            parts.append(_ONES[n])
    return " و ".join(parts)


def fa_words(value: int) -> str:
    """53900000 -> «پنجاه و سه میلیون و نهصد هزار»."""
    n = int(value)
    if n == 0:
        return "صفر"
    if n < 0:
        return "منفی " + fa_words(-n)
    groups, scale = [], 0
    while n:
        n, chunk = divmod(n, 1000)
        if chunk:
            groups.append(f"{_below_thousand(chunk)} {_SCALES[scale]}".strip())
        scale += 1
    return " و ".join(reversed(groups))


# ─── Data ───────────────────────────────────────────────────────────────────

@dataclass
class Party:
    name: str
    kind: str = "company"  # "company" | "individual"
    national_id: str = ""
    economic_code: str = ""
    registration_number: str = ""
    address: str = ""
    postal_code: str = ""
    phone: str = ""


@dataclass
class Item:
    description: str
    quantity: float = 1
    unit: str = "عدد"
    unit_price: int = 0
    discount: int = 0
    vat: int = 0

    @property
    def amount(self) -> int:
        return round(self.quantity * self.unit_price)

    @property
    def total(self) -> int:
        return self.amount - self.discount + self.vat


@dataclass
class Document:
    kind: str
    number: str
    jalali_date: str
    seller: Party
    buyer: Party
    items: list
    currency: str = "ریال"
    reference: str = ""
    notes: list = field(default_factory=list)
    stamp: Optional[Path] = None
    signature: Optional[Path] = None
    signatory: str = ""
    signatory_title: str = ""

    @property
    def subtotal(self) -> int:
        return sum(i.amount for i in self.items)

    @property
    def discount(self) -> int:
        return sum(i.discount for i in self.items)

    @property
    def vat(self) -> int:
        return sum(i.vat for i in self.items)

    @property
    def gross(self) -> int:
        return sum(i.total for i in self.items)


# ─── Drawing ────────────────────────────────────────────────────────────────

class _Pdf(FPDF):
    def __init__(self):
        super().__init__(orientation="L", unit="mm", format="A4")
        self.set_margins(MARGIN, MARGIN, MARGIN)
        self.set_auto_page_break(auto=False)
        self.add_font(FONT, "", str(FONT_REGULAR))
        self.add_font(FONT, "B", str(FONT_BOLD))
        self.set_text_shaping(use_shaping_engine=True, direction="rtl", script="arab", language="fas")
        self.set_draw_color(40, 40, 40)
        self.set_line_width(0.25)

    @property
    def right(self) -> float:
        return PAGE_W - MARGIN

    @property
    def inner_w(self) -> float:
        return PAGE_W - 2 * MARGIN

    def fit(self, text: str, w: float) -> str:
        """Shorten text with … so it never runs into the next field."""
        while self.get_string_width(text) > w - 2 and len(text) > 4:
            text = text[:-2].rstrip() + "…"
        return text

    def text_at(self, x_right, y, w, h, text, bold=False, size=9, align="R", border=0, fill=False):
        """A cell whose RIGHT edge sits at x_right (the natural anchor for RTL)."""
        self.set_font(FONT, "B" if bold else "", size)
        self.set_xy(x_right - w, y)
        self.cell(w, h, text, border=border, align=align, fill=fill)

    def pair(self, x_right, y, w, h, label, value):
        """'label: value' in a slot of width w; returns the next slot's right edge."""
        self.set_font(FONT, "", 8.5)
        label_text = f"{label}:"
        lw = self.get_string_width(label_text) + 1.5
        self.text_at(x_right, y, lw, h, label_text, size=8.5)
        self.set_font(FONT, "B", 8.5)
        self.text_at(x_right - lw, y, w - lw, h, self.fit(value, w - lw), bold=True, size=8.5)
        return x_right - w


def _party_box(pdf: _Pdf, y: float, title: str, p: Party) -> float:
    company = p.kind == "company"
    row_h = 6
    top = y + 1
    x0 = pdf.right - SIDE_W - 2
    body_w = pdf.inner_w - SIDE_W - 4
    right_w, mid_w = body_w * 0.5, body_w * 0.25
    left_w = body_w - right_w - mid_w

    x = pdf.pair(x0, top, right_w, row_h, title, p.name or "—")
    x = pdf.pair(x, top, mid_w, row_h, "کد اقتصادی", fa_digits(p.economic_code or "—"))
    if company:
        pdf.pair(x, top, left_w, row_h, "شماره ثبت", fa_digits(p.registration_number or "—"))
    y2 = top + row_h
    x = pdf.pair(x0 - right_w, y2, mid_w, row_h, "کدپستی", fa_digits(p.postal_code or "—"))
    pdf.pair(x, y2, left_w, row_h, "شناسه ملی" if company else "کد ملی",
             fa_digits(p.national_id or "—"))
    y3 = y2 + row_h
    pdf.set_font(FONT, "", 8.5)
    label = "آدرس:"
    lw = pdf.get_string_width(label) + 1.5
    pdf.text_at(x0, y3, lw, row_h, label, size=8.5)
    address = p.address or "—"
    if p.phone:
        address = f"{address} - تلفن: {fa_digits(p.phone)}"
    pdf.set_font(FONT, "B", 8.5)
    pdf.set_xy(pdf.right - SIDE_W - 2 - body_w, y3 + 0.5)
    pdf.multi_cell(body_w - lw, 5, address, align="R", max_line_height=5,
                   new_x="LMARGIN", new_y="NEXT")
    bottom = max(y3 + row_h, pdf.get_y()) + 1

    pdf.rect(MARGIN, y, pdf.inner_w, bottom - y, style="D", round_corners=True, corner_radius=2)
    pdf.set_fill_color(*GREY)
    pdf.rect(pdf.right - SIDE_W, y, SIDE_W, bottom - y, style="DF")
    pdf.set_font(FONT, "B", 10)
    with pdf.rotation(90, x=pdf.right - SIDE_W / 2, y=y + (bottom - y) / 2):
        pdf.set_xy(pdf.right - SIDE_W / 2 - 15, y + (bottom - y) / 2 - 3)
        pdf.cell(30, 6, title, align="C")
    return bottom


def _columns(currency: str):
    c = f"({currency})"
    return [
        ("#", 9), ("شرح", None), ("تعداد", 16), ("واحد", 15),
        (f"مبلغ واحد\n{c}", 30), (f"مبلغ\n{c}", 30), (f"تخفیف\n{c}", 26),
        (f"مالیات\n{c}", 26), (f"مبلغ کل\n{c}", 30),
    ]


def _table_head(pdf: _Pdf, y: float, columns, widths) -> float:
    head_h = 11
    pdf.set_fill_color(*GREY)
    x = pdf.right
    for (title, _), w in zip(columns, widths):
        pdf.set_font(FONT, "B", 8.5)
        pdf.set_xy(x - w, y)
        lines = title.count("\n") + 1
        pdf.multi_cell(w, head_h / lines, title, border=1, align="C", fill=True,
                       max_line_height=head_h / lines, new_x="RIGHT", new_y="TOP")
        x -= w
    return y + head_h


def _items(pdf: _Pdf, y: float, doc: Document) -> float:
    columns = _columns(doc.currency)
    fixed = sum(w for _, w in columns if w)
    widths = [w if w else pdf.inner_w - fixed for _, w in columns]
    row_h = 8
    y = _table_head(pdf, y, columns, widths)
    for n, it in enumerate(doc.items, start=1):
        if y + row_h > PAGE_H - MARGIN:
            pdf.add_page()
            y = _table_head(pdf, MARGIN, columns, widths)
        qty = int(it.quantity) if float(it.quantity).is_integer() else it.quantity
        pdf.set_font(FONT, "", 8.5)
        values = [fa_digits(n), pdf.fit(it.description, widths[1] - 2), fa_digits(qty), it.unit,
                  fa_amount(it.unit_price), fa_amount(it.amount), fa_amount(it.discount),
                  fa_amount(it.vat), fa_amount(it.total)]
        x = pdf.right
        for i, (value, w) in enumerate(zip(values, widths)):
            pdf.text_at(x, y, w, row_h, value, size=8.5, align="R" if i == 1 else "C", border=1)
            x -= w
        y += row_h
    return y


def _totals(pdf: _Pdf, y: float, doc: Document) -> float:
    need = 40 + 6 * len(doc.notes)
    if y + need > PAGE_H - MARGIN:
        pdf.add_page()
        y = MARGIN
    y += 3
    cur = doc.currency
    box_w, row_h = 80, 6.5
    left_x = MARGIN + box_w
    rows = [("مجموع", doc.subtotal)]
    if doc.discount:
        rows.append(("تخفیف", doc.discount))
    rows.append(("مالیات", doc.vat))
    yy = y
    for label, value in rows:
        pdf.text_at(left_x, yy, 30, row_h, label, size=9)
        pdf.text_at(left_x - 30, yy, box_w - 30, row_h, f"{fa_amount(value)} {cur}",
                    bold=True, size=9, align="L")
        yy += row_h
    pdf.line(MARGIN, yy + 0.5, left_x, yy + 0.5)
    pdf.text_at(left_x, yy + 1, 30, 8, "مبلغ کل", bold=True, size=11)
    pdf.text_at(left_x - 30, yy + 1, box_w - 30, 8, f"{fa_amount(doc.gross)} {cur}",
                bold=True, size=11, align="L")
    pdf.line(MARGIN, yy + 9.5, left_x, yy + 9.5)
    pdf.line(MARGIN, yy + 10.2, left_x, yy + 10.2)

    words_w = pdf.inner_w - box_w - 10
    pdf.text_at(pdf.right, y, words_w, 7, f"مبلغ کل: {fa_words(doc.gross)} {cur}", bold=True, size=9.5)
    ny = y + 8
    for note in doc.notes:
        pdf.set_font(FONT, "", 8.5)
        pdf.set_xy(pdf.right - words_w, ny)
        pdf.multi_cell(words_w, 5, note, align="R", max_line_height=5,
                       new_x="LMARGIN", new_y="NEXT")
        ny = pdf.get_y() + 1
    return max(yy + 12, ny)


def _trimmed(path: Path):
    """Crop an image to its ink so a stamp on a large empty canvas prints at full size."""
    from PIL import Image, ImageChops

    img = Image.open(path)
    img.load()
    if img.mode in ("RGBA", "LA") or "transparency" in img.info:
        img = img.convert("RGBA")
        box = img.getchannel("A").point(lambda a: 255 if a > 16 else 0).getbbox()
    else:
        img = img.convert("RGB")
        diff = ImageChops.difference(img, Image.new("RGB", img.size, (255, 255, 255)))
        box = diff.convert("L").point(lambda v: 255 if v > 24 else 0).getbbox()
    if box:
        img = img.crop(box)
    out = BytesIO()
    img.save(out, format="PNG")
    out.seek(0)
    return out, (img.width / img.height if img.height else 1.0)


def _signatures(pdf: _Pdf, y: float, doc: Document) -> None:
    if not (doc.stamp or doc.signature or doc.signatory):
        return
    if y + 30 > PAGE_H - MARGIN:
        pdf.add_page()
        y = MARGIN
    box_w = 110
    box_h = max(30, min(46, PAGE_H - MARGIN - y))
    x0 = PAGE_W - MARGIN - box_w
    pdf.set_draw_color(150, 150, 150)
    pdf.rect(x0, y, box_w, box_h, style="D", round_corners=True, corner_radius=2)
    pdf.text_at(x0 + box_w, y + 1, box_w, 6, "مهر و امضای فروشنده", bold=True, size=9.5, align="C")
    pdf.set_draw_color(40, 40, 40)

    inner_top, inner_h = y + 8, box_h - 10
    centre = x0 + box_w / 2
    stamp = _trimmed(doc.stamp) if doc.stamp else None
    sig = _trimmed(doc.signature) if doc.signature else None
    named = bool(doc.signatory)
    name_h = 9 if named else 0
    stamp_w = inner_h * stamp[1] if stamp else 0
    sig_w = min((inner_h - name_h) * sig[1], box_w * 0.5) if sig else 0
    if named:
        sig_w = max(sig_w, 38)
    overlap = -5 if (sig and stamp) else 0
    left = centre - (stamp_w + sig_w - overlap) / 2
    if sig:
        sig_h = min(sig_w / sig[1], inner_h - name_h - 2)
        drawn = sig_h * sig[1]
        pdf.image(sig[0], x=left + (sig_w - drawn) / 2, y=inner_top + 1, h=sig_h)
    if named:
        name_y = inner_top + inner_h - name_h
        pdf.text_at(left + sig_w, name_y, sig_w, 4.5, doc.signatory, bold=True, size=9, align="C")
        if doc.signatory_title:
            pdf.text_at(left + sig_w, name_y + 4.5, sig_w, 4, doc.signatory_title, size=8, align="C")
    if stamp:
        pdf.image(stamp[0], x=left + sig_w - overlap, y=inner_top, h=inner_h)


def render(doc: Document) -> bytes:
    pdf = _Pdf()
    title = TITLES[doc.kind]
    pdf.set_title(f"{title} {doc.number}")
    pdf.add_page()
    y = MARGIN
    pdf.text_at(pdf.right, y, pdf.inner_w, 8, doc.seller.name, bold=True, size=13, align="C")
    pdf.text_at(pdf.right, y + 9, pdf.inner_w, 8, title, bold=True, size=13, align="C")
    meta = [("شماره", fa_digits(doc.number))]
    if doc.reference:
        meta.append(("ارجاع", fa_digits(doc.reference)))
    meta.append(("تاریخ", fa_digits(doc.jalali_date)))
    for i, (label, value) in enumerate(meta):
        pdf.pair(MARGIN + 70, y + i * 5.5, 70, 5.5, label, value)
    y += 22
    y = _party_box(pdf, y, "فروشنده", doc.seller) + 2
    y = _party_box(pdf, y, "خریدار", doc.buyer) + 2
    y = _items(pdf, y, doc)
    y = _totals(pdf, y, doc)
    _signatures(pdf, y + 2, doc)
    return bytes(pdf.output())


# ─── Input ──────────────────────────────────────────────────────────────────

def _jalali(value) -> str:
    """Accepts '1405/09/16' (Jalali), '2026-12-07' (Gregorian) or empty (today)."""
    if not value:
        return jdatetime.date.today().strftime("%Y/%m/%d")
    text = str(value).translate(_EN).strip().replace("-", "/")
    y, m, d = (int(p) for p in text.split("/"))
    if y < 1700:
        return jdatetime.date(y, m, d).strftime("%Y/%m/%d")
    return jdatetime.date.fromgregorian(date=date(y, m, d)).strftime("%Y/%m/%d")


def _int(value) -> int:
    return int(str(value).translate(_EN).replace(",", "").replace("٬", "").strip() or 0)


def load(path: Path) -> Document:
    data = json.loads(path.read_text(encoding="utf-8"))
    errors = []
    kind = data.get("type", "proforma")
    if kind not in TITLES:
        errors.append('"type" must be "invoice" or "proforma".')
    for key in ("number", "seller", "buyer", "items"):
        if not data.get(key):
            errors.append(f'"{key}" is missing or empty.')
    for side in ("seller", "buyer"):
        if data.get(side) and not data[side].get("name"):
            errors.append(f'"{side}.name" is empty.')
    vat_percent = float(data.get("vat_percent", 10))
    items = []
    for n, raw in enumerate(data.get("items") or [], start=1):
        if not raw.get("description"):
            errors.append(f"item {n}: description is empty.")
        it = Item(
            description=raw.get("description", ""),
            quantity=float(str(raw.get("quantity", 1)).translate(_EN)),
            unit=raw.get("unit", "عدد"),
            unit_price=_int(raw.get("unit_price", 0)),
            discount=_int(raw.get("discount", 0)),
        )
        if it.unit_price <= 0:
            errors.append(f"item {n}: unit_price must be greater than zero.")
        if it.discount > it.amount:
            errors.append(f"item {n}: discount is larger than the amount.")
        it.vat = _int(raw["vat"]) if "vat" in raw else round((it.amount - it.discount) * vat_percent / 100)
        items.append(it)

    def image(key):
        name = data.get(key)
        if not name:
            return None
        p = (path.parent / name).resolve()
        if not p.exists():
            errors.append(f'"{key}" file not found: {p}')
        return p

    stamp, signature = image("stamp"), image("signature")
    for f in (FONT_REGULAR, FONT_BOLD):
        if not f.exists():
            errors.append(f"font file not found: {f}")
    try:
        jalali_date = _jalali(data.get("date"))
    except Exception:  # noqa: BLE001
        errors.append('"date" must look like 1405/09/16 or 2026-12-07.')
        jalali_date = ""
    if errors:
        sys.exit("Cannot build the document:\n  - " + "\n  - ".join(errors))

    party_keys = Party.__dataclass_fields__.keys()
    return Document(
        kind=kind,
        number=str(data["number"]),
        jalali_date=jalali_date,
        seller=Party(**{k: str(v) for k, v in data["seller"].items() if k in party_keys}),
        buyer=Party(**{k: str(v) for k, v in data["buyer"].items() if k in party_keys}),
        items=items,
        currency=data.get("currency", "ریال"),
        reference=str(data.get("reference", "")),
        notes=list(data.get("notes", [])),
        stamp=stamp,
        signature=signature,
        signatory=data.get("signatory", ""),
        signatory_title=data.get("signatory_title", ""),
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Build a Persian invoice or pro-forma PDF from JSON.")
    ap.add_argument("input", type=Path, help="the JSON file")
    ap.add_argument("-o", "--output", type=Path, help="output PDF path")
    args = ap.parse_args()
    doc = load(args.input)
    title = TITLES[doc.kind].replace(" ", "-")
    out = args.output or args.input.with_name(f"{title}-{doc.number}.pdf")
    out.write_bytes(render(doc))
    print(f"Created: {out}")
    print(f"Total: {doc.gross:,} ({doc.currency})")


if __name__ == "__main__":
    main()
