"""Parsing teks hasil OCR struk Indonesia menjadi field terstruktur.

Tujuan sederhana: ambil total, tanggal, dan nama merchant untuk auto-fill form.
Heuristic-based, mudah disesuaikan tanpa training.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

# Kata kunci untuk total. Urutan penting: yang paling spesifik dulu.
TOTAL_KEYWORDS = [
    r"grand\s*total",
    r"total\s*bayar",
    r"total\s*harga",
    r"total",
    r"jumlah\s*bayar",
    r"jumlah",
]

# Pola angka rupiah: 1.234.567 / 1,234,567 / 1234567 / 176.490,00
NUMBER_PATTERN = re.compile(
    r"(?:Rp\.?\s*)?(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)"
)


def _parse_amount(raw: str) -> Optional[float]:
    """Konversi '176.490', '1,234,567.89', '17.490,00' -> float."""
    raw = raw.strip().replace("Rp", "").replace("rp", "").strip()
    if not raw:
        return None

    has_dot = "." in raw
    has_comma = "," in raw

    if has_dot and has_comma:
        # Format paling kanan adalah desimal.
        if raw.rfind(",") > raw.rfind("."):
            # 17.490,00 -> indonesian
            raw = raw.replace(".", "").replace(",", ".")
        else:
            # 1,234,567.89 -> english
            raw = raw.replace(",", "")
    elif has_comma:
        # 17,000  atau  1,50
        # Heuristic: jika setelah koma cuma 1-2 digit -> desimal, selain itu thousand.
        last = raw.rsplit(",", 1)[-1]
        if len(last) == 3:
            raw = raw.replace(",", "")
        else:
            raw = raw.replace(",", ".")
    elif has_dot:
        # 17.000 indonesian thousand vs 17.50 desimal
        last = raw.rsplit(".", 1)[-1]
        if len(last) == 3:
            raw = raw.replace(".", "")
        # else biarkan, sudah desimal
    try:
        return float(raw)
    except ValueError:
        return None


def extract_total(text: str) -> Optional[float]:
    """Cari total di teks. Return float (Rupiah) atau None."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    candidates: list[float] = []

    # 1) Cari baris dengan kata kunci total
    for kw in TOTAL_KEYWORDS:
        kw_re = re.compile(rf"\b{kw}\b", re.IGNORECASE)
        for ln in lines:
            if kw_re.search(ln):
                # Hindari subtotal kalau bukan kata kunci 'subtotal'
                if "sub" in ln.lower() and "total" in kw and "sub" not in kw:
                    continue
                nums = NUMBER_PATTERN.findall(ln)
                if nums:
                    val = _parse_amount(nums[-1])
                    if val is not None:
                        candidates.append(val)
        if candidates:
            return max(candidates)

    # 2) Fallback: angka terbesar di teks
    nums = NUMBER_PATTERN.findall(text)
    parsed = [v for v in (_parse_amount(n) for n in nums) if v is not None]
    if parsed:
        # Buang yang terlalu kecil (kemungkinan PPN persen, qty)
        big = [v for v in parsed if v >= 1000]
        return max(big) if big else max(parsed)
    return None


# Format tanggal yang sering muncul
_DATE_PATTERNS = [
    ("%d/%m/%Y", re.compile(r"\b(\d{1,2}/\d{1,2}/\d{4})\b")),
    ("%d-%m-%Y", re.compile(r"\b(\d{1,2}-\d{1,2}-\d{4})\b")),
    ("%Y-%m-%d", re.compile(r"\b(\d{4}-\d{1,2}-\d{1,2})\b")),
    ("%d/%m/%y", re.compile(r"\b(\d{1,2}/\d{1,2}/\d{2})\b")),
    ("%d.%m.%Y", re.compile(r"\b(\d{1,2}\.\d{1,2}\.\d{4})\b")),
]


def extract_date(text: str) -> Optional[str]:
    """Return tanggal sebagai 'YYYY-MM-DD' atau None."""
    for fmt, pat in _DATE_PATTERNS:
        m = pat.search(text)
        if m:
            try:
                dt = datetime.strptime(m.group(1), fmt)
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                continue
    return None


def extract_merchant(text: str) -> Optional[str]:
    """Tebakan: baris non-kosong pertama yang bukan tanggal/angka."""
    for ln in text.splitlines():
        ln = ln.strip(" #*-_=")
        if not ln or len(ln) < 3:
            continue
        if NUMBER_PATTERN.fullmatch(ln.replace(" ", "")):
            continue
        if any(p.search(ln) for _, p in _DATE_PATTERNS):
            continue
        # Buang prefix markdown heading
        ln = re.sub(r"^#+\s*", "", ln)
        return ln[:80]
    return None


def parse_receipt(text: str) -> dict:
    """Parse semua field sekaligus."""
    return {
        "merchant": extract_merchant(text),
        "total": extract_total(text),
        "date": extract_date(text),
        "raw_text": text,
    }
