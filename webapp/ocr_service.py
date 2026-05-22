"""Wrapper OCR backend.

Mendukung empat mode (pilih lewat env CHANDRA_OCR_METHOD):

- 'mock'      : tanpa model, hasil dummy untuk dev / testing UI.
- 'tesseract' : Tesseract OCR di CPU. Ringan, cocok untuk struk cetak.
                Butuh binary `tesseract` + bahasa (mis. `ind`).
- 'hf'        : Chandra OCR via HuggingFace (butuh GPU ~16GB VRAM).
- 'vllm'      : Chandra OCR via server vLLM (produksi, butuh GPU + Docker).
"""
from __future__ import annotations

import os
from io import BytesIO
from typing import Optional

from PIL import Image, ImageOps


_MOCK_TEXT = """\
TOKO SEMBAKO MAJU
Jl. Merdeka No. 12

Beras 5kg         75.000
Minyak Goreng 2L  38.500
Gula 1kg          17.000
Telur 1kg         28.500

Subtotal         159.000
PPN 11%           17.490
TOTAL            176.490

Tanggal: 22/05/2026
Terima kasih
"""


class OCRService:
    """Lazy-load Chandra OCR. Hanya inisialisasi saat dibutuhkan."""

    def __init__(self, method: Optional[str] = None) -> None:
        self.method = (method or os.getenv("CHANDRA_OCR_METHOD", "mock")).lower()
        self._manager = None  # lazy

    # ---------- public API ----------
    def extract_text(self, image_bytes: bytes) -> str:
        """Terima bytes gambar struk, kembalikan teks (markdown atau plain)."""
        if self.method == "mock":
            return _MOCK_TEXT

        if self.method == "tesseract":
            return self._tesseract_ocr(image_bytes)

        # HF / vLLM (Chandra) path
        image = Image.open(BytesIO(image_bytes)).convert("RGB")
        manager = self._get_manager()

        # Import di sini agar mode lain tidak butuh chandra terpasang.
        from chandra.model.schema import BatchInputItem

        batch = [BatchInputItem(image=image, prompt_type="ocr_layout")]
        results = manager.generate(
            batch,
            include_images=False,
            include_headers_footers=False,
        )
        if not results:
            return ""
        return results[0].markdown or ""

    # ---------- tesseract ----------
    def _tesseract_ocr(self, image_bytes: bytes) -> str:
        """OCR pakai Tesseract di CPU. Tidak butuh GPU.

        Butuh binary `tesseract` di PATH. Bahasa default 'ind' (Indonesia),
        bisa dioverride lewat env CHANDRA_OCR_TESSERACT_LANG (mis. 'ind+eng').
        """
        try:
            import pytesseract
        except ImportError as e:  # pragma: no cover
            raise RuntimeError(
                "pytesseract belum terinstall. Jalankan: "
                "pip install pytesseract"
            ) from e

        # Allow custom binary path via env (Windows users often need this).
        binary = os.getenv("CHANDRA_OCR_TESSERACT_CMD")
        if binary:
            pytesseract.pytesseract.tesseract_cmd = binary

        lang = os.getenv("CHANDRA_OCR_TESSERACT_LANG", "ind+eng")

        image = Image.open(BytesIO(image_bytes))
        image = self._preprocess_for_tesseract(image)

        try:
            # PSM 6 = "Assume a single uniform block of text" -- cocok untuk struk.
            text = pytesseract.image_to_string(image, lang=lang, config="--psm 6")
        except pytesseract.TesseractNotFoundError as e:
            raise RuntimeError(
                "Binary 'tesseract' tidak ditemukan. Install dulu:\n"
                "  - Ubuntu/Debian: sudo apt install tesseract-ocr tesseract-ocr-ind\n"
                "  - macOS:        brew install tesseract tesseract-lang\n"
                "  - Windows:      https://github.com/UB-Mannheim/tesseract/wiki\n"
                "                  lalu set env CHANDRA_OCR_TESSERACT_CMD ke path tesseract.exe"
            ) from e
        except pytesseract.TesseractError as e:
            # Biasanya: bahasa belum di-download.
            msg = str(e)
            if "Failed loading language" in msg or "tessdata" in msg.lower():
                raise RuntimeError(
                    f"Bahasa Tesseract '{lang}' belum ter-install.\n"
                    "  - Ubuntu: sudo apt install tesseract-ocr-ind tesseract-ocr-eng\n"
                    "  - macOS:  brew install tesseract-lang  (semua bahasa)\n"
                    "Atau set env CHANDRA_OCR_TESSERACT_LANG=eng untuk pakai English saja."
                ) from e
            raise

        return text.strip()

    @staticmethod
    def _preprocess_for_tesseract(image: Image.Image) -> Image.Image:
        """Preprocessing ringan agar Tesseract lebih akurat di struk.

        - Auto-orient (EXIF)
        - Convert ke grayscale
        - Auto-contrast
        - Upscale kalau gambar kecil (Tesseract suka ~300 DPI)
        """
        image = ImageOps.exif_transpose(image)
        image = image.convert("L")  # grayscale
        image = ImageOps.autocontrast(image, cutoff=2)

        # Upscale kalau dimensi kecil
        w, h = image.size
        target_min = 1000
        if min(w, h) < target_min:
            scale = target_min / min(w, h)
            new_size = (int(w * scale), int(h * scale))
            image = image.resize(new_size, Image.LANCZOS)
        return image

    # ---------- internal ----------
    def _get_manager(self):
        if self._manager is not None:
            return self._manager
        if self.method not in ("hf", "vllm"):
            raise RuntimeError(
                f"Unknown CHANDRA_OCR_METHOD={self.method!r}. "
                "Use 'mock', 'tesseract', 'hf', or 'vllm'."
            )
        from chandra.model import InferenceManager  # heavy import

        self._manager = InferenceManager(method=self.method)
        return self._manager


# singleton
_service: OCRService | None = None


def get_service() -> OCRService:
    global _service
    if _service is None:
        _service = OCRService()
    return _service
