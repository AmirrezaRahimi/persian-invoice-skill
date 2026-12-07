# ساخت فاکتور و پیش‌فاکتور فارسی (PDF)

<div dir="rtl">

یک اسکریپت پایتون و یک **مهارت (Skill) برای Claude** که از روی یک فایل JSON، فاکتور فروش یا پیش‌فاکتور فارسی به شکل PDF می‌سازد. قالب سند همان قالب رایج نرم‌افزارهای حسابداری ایرانی است:

- نام شرکت و عنوان سند (فاکتور فروش یا پیش‌فاکتور)
- شماره، ارجاع و تاریخ شمسی
- کادر فروشنده و خریدار (شناسه ملی، کد اقتصادی، شماره ثبت، نشانی، کدپستی، تلفن)
- جدول اقلام با تعداد، واحد، مبلغ واحد، تخفیف و مالیات
- جمع کل، مبلغ به حروف و توضیحات (مثل شماره شبا)
- مهر و امضا (اختیاری)

اعداد با رقم فارسی چاپ می‌شوند. فونت وزیرمتن همراه مخزن است.

## نصب به‌عنوان مهارت Claude

**Claude Code:**

</div>

```bash
git clone https://github.com/AmirrezaRahimi/persian-invoice-skill ~/.claude/skills/persian-invoice
```

<div dir="rtl">

بعد از آن کافی است به Claude بگویید «یک پیش‌فاکتور برای شرکت … بساز». Claude اطلاعات لازم را می‌پرسد، فایل JSON را می‌سازد و PDF را تحویل می‌دهد.

**Claude.ai یا اپ دسکتاپ Claude:** از دکمه‌ی سبز **Code → Download ZIP** فایل ZIP مخزن را بگیرید و در بخش تنظیمات، قسمت Skills، بارگذاری کنید.

## استفاده‌ی مستقیم، بدون Claude

۱. یک بار بسته‌ها را نصب کنید (پایتون ۳.۹ یا بالاتر):

</div>

```bash
pip install fpdf2 uharfbuzz jdatetime pillow
```

<div dir="rtl">

۲. از `example.json` یک نسخه بگیرید و اطلاعات خودتان را در آن بنویسید.

۳. اجرا کنید:

</div>

```bash
python make_invoice.py my-invoice.json -o my-invoice.pdf
```

<div dir="rtl">

اگر فیلدی جا افتاده یا اشتباه باشد، همه‌ی خطاها با هم نمایش داده می‌شوند و فایلی ساخته نمی‌شود.

## فیلدهای فایل JSON

| فیلد | توضیح |
|---|---|
| `type` | `"proforma"` برای پیش‌فاکتور، `"invoice"` برای فاکتور فروش |
| `number` | شماره‌ی سند؛ بهتر است فقط رقم باشد، مثل `"1405001"` |
| `date` | شمسی (`"1405/09/16"`) یا میلادی (`"2026-12-07"`)؛ خالی = امروز |
| `reference` | شماره‌ی ارجاع (اختیاری) |
| `currency` | واحد پول؛ پیش‌فرض `"ریال"` |
| `vat_percent` | درصد مالیات بر ارزش افزوده؛ پیش‌فرض ۱۰، برای معاف ۰ |
| `seller` / `buyer` | `name`، `kind` (`"company"` یا `"individual"`)، `national_id`، `economic_code`، `registration_number`، `address`، `postal_code`، `phone` |
| `items` | فهرست اقلام: `description`، `quantity`، `unit`، `unit_price`، `discount`؛ و در صورت نیاز `vat` برای مبلغ مالیات ثابت |
| `notes` | فهرست خط‌های توضیحی زیر جمع کل |
| `stamp` / `signature` | مسیر تصویر PNG مهر و امضا، نسبت به خود فایل JSON (اختیاری) |
| `signatory` / `signatory_title` | نام و سمت امضاکننده (اختیاری) |

مالیات هر قلم این‌طور حساب می‌شود: (تعداد × مبلغ واحد − تخفیف) × درصد مالیات ÷ ۱۰۰.

## مجوز

کد با مجوز MIT منتشر شده است. فونت وزیرمتن (فایل‌های `Vazirmatn-FD-*.ttf`) مجوز جداگانه‌ی SIL Open Font License 1.1 دارد؛ متن آن در `OFL.txt` آمده است.

</div>

---

**English:** A Python script and Claude skill that turns a JSON file into a Persian invoice (فاکتور فروش) or pro-forma invoice (پیش‌فاکتور) PDF, with Jalali date, Persian digits, VAT, total in Persian words, and optional stamp and signature. Install as a Claude Code skill with the `git clone` command above, or run `make_invoice.py` directly. See `example.json` and `SKILL.md`.
