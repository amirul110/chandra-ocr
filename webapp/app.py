"""Flask web app: pencatatan keuangan + scan struk via Chandra OCR."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename

from webapp import db
from webapp.ocr_service import get_service
from webapp.receipt_parser import parse_receipt

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
ALLOWED_EXT = {"png", "jpg", "jpeg", "webp", "gif", "bmp", "tiff", "pdf"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    UPLOAD_DIR.mkdir(exist_ok=True)
    db.init_db()

    # ---------- pages ----------
    @app.route("/")
    def index():
        return render_template(
            "index.html",
            transactions=db.list_transactions(),
            summary=db.summary(),
            ocr_method=os.getenv("CHANDRA_OCR_METHOD", "mock"),
        )

    # ---------- transactions API ----------
    @app.post("/transactions")
    def create_transaction():
        form = request.form
        try:
            amount = float(str(form.get("amount", "")).replace(",", "."))
        except ValueError:
            abort(400, "amount harus angka")

        type_ = form.get("type", "expense")
        description = form.get("description", "").strip()
        category = form.get("category", "lainnya").strip() or "lainnya"
        occurred_at = form.get("occurred_at") or None
        receipt_path = form.get("receipt_path") or None
        ocr_raw = form.get("ocr_raw") or None

        try:
            db.insert_transaction(
                type_=type_,
                amount=amount,
                description=description,
                category=category,
                occurred_at=occurred_at,
                receipt_path=receipt_path,
                ocr_raw=ocr_raw,
            )
        except ValueError as e:
            abort(400, str(e))
        return redirect(url_for("index"))

    @app.post("/transactions/<int:tx_id>/delete")
    def delete_tx(tx_id: int):
        db.delete_transaction(tx_id)
        return redirect(url_for("index"))

    # ---------- OCR ----------
    @app.post("/ocr")
    def ocr():
        if "receipt" not in request.files:
            return jsonify(error="Tidak ada file 'receipt'"), 400
        f = request.files["receipt"]
        if not f.filename:
            return jsonify(error="Nama file kosong"), 400

        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        if ext not in ALLOWED_EXT:
            return jsonify(error=f"Ekstensi .{ext} tidak didukung"), 400

        # Simpan file dengan nama random untuk hindari tabrakan.
        safe = secure_filename(f.filename)
        unique = f"{secrets.token_hex(6)}_{safe}"
        save_path = UPLOAD_DIR / unique
        f.save(save_path)

        try:
            with open(save_path, "rb") as fh:
                text = get_service().extract_text(fh.read())
        except Exception as e:  # tampilkan error agar user tahu mode mock vs real
            return (
                jsonify(
                    error=f"OCR gagal: {e}",
                    receipt_path=f"uploads/{unique}",
                ),
                500,
            )

        parsed = parse_receipt(text)
        parsed["receipt_path"] = f"uploads/{unique}"
        return jsonify(parsed)

    @app.get("/uploads/<path:filename>")
    def serve_upload(filename: str):
        return send_from_directory(UPLOAD_DIR, filename)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=True)
