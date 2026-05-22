"""Wrapper untuk Chandra OCR.

Mendukung tiga mode:
- 'hf'   : pakai HuggingFace (butuh GPU + extras [hf]).
- 'vllm' : panggil vLLM server (butuh `chandra_vllm` running).
- 'mock' : tanpa model, hasil dummy untuk dev/testing UI.

Mode dipilih lewat env var CHANDRA_OCR_METHOD (default: 'mock').
"""
from __future__ import annotations

import os
from io import BytesIO
from typing import Optional

from PIL import Image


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
        """Terima bytes gambar struk, kembalikan teks (markdown)."""
        if self.method == "mock":
            return _MOCK_TEXT

        image = Image.open(BytesIO(image_bytes)).convert("RGB")
        manager = self._get_manager()

        # Import di sini agar 'mock' mode tidak butuh chandra terpasang.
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

    # ---------- internal ----------
    def _get_manager(self):
        if self._manager is not None:
            return self._manager
        if self.method not in ("hf", "vllm"):
            raise RuntimeError(
                f"Unknown CHANDRA_OCR_METHOD={self.method!r}. "
                "Use 'hf', 'vllm', or 'mock'."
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
