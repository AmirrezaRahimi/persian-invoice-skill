---
name: persian-invoice
description: Create Persian (Farsi) invoices and pro-forma invoices as PDF — فاکتور فروش و پیش‌فاکتور — with seller/buyer boxes, item table, VAT, discount, total in Persian words, Jalali date, and optional stamp and signature. Use when the user asks for a فاکتور, پیش‌فاکتور, پیش فاکتور, invoice, or proforma in Persian / for an Iranian company.
---

# Persian invoice / pro-forma (فاکتور و پیش‌فاکتور)

This skill builds a landscape-A4 PDF in the layout Iranian accounting software prints:
company name and title on top, number and Jalali date, a seller box and a buyer box,
one table row per item, totals with VAT, the total in Persian words, notes, and an
optional stamp-and-signature box.

## Steps

1. **Collect the data from the user.** Ask only for what is missing. Required:
   - document type: `proforma` (پیش‌فاکتور) or `invoice` (فاکتور فروش)
   - document number (digits only works best, e.g. `1405001`)
   - seller: name, and for a company national ID (شناسه ملی), economic code (کد اقتصادی),
     registration number (شماره ثبت), address, postal code, phone
   - buyer: the same fields (for a person, `kind: "individual"` and the national code)
   - items: description, quantity, unit, unit price, discount
   Optional: date (default today), VAT percent (default 10), currency (default «ریال»;
   use «تومان» only if the user asks), notes (bank account, validity), stamp and
   signature PNG files, signatory name and title.
   Never invent IDs, account numbers or prices. If the user gives prices in Toman but
   wants a Rial document, multiply by 10 and say so.

2. **Write a JSON file** with that data, following `example.json` in this skill's folder
   (field reference in `README.md`). Put it in the user's working folder, not in the skill
   folder. Image paths are relative to the JSON file.

3. **Install the packages once** if they are missing:
   ```bash
   pip install fpdf2 uharfbuzz jdatetime pillow
   ```

4. **Run the generator** (the fonts sit next to the script, so call it by its path):
   ```bash
   python <skill-folder>/make_invoice.py invoice.json -o <output>.pdf
   ```
   It validates the input and prints every problem in one go; fix them and run again.

5. **Check the result before handing it over.** Re-add the totals yourself
   (amount − discount + VAT per row) and compare with the printed total. If you can view
   the PDF, look at it. Then give the user the PDF path and the total.

## Notes

- VAT is computed per item as `(quantity × unit_price − discount) × vat_percent / 100`.
  To print a fixed VAT amount for an item, set `"vat"` on that item.
- A very long description is shortened with «…» to keep the table on one line per item.
- Many items flow onto a second page automatically.
- Stamp and signature images are cropped to their ink automatically; PNG with a
  transparent or white background works best.
