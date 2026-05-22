# Webapp Catatan Keuangan + OCR Struk

Web aplikasi sederhana berbasis Flask + SQLite untuk:

- Mencatat **uang masuk** dan **uang keluar**
- **Scan struk pembayaran** dengan OCR menggunakan model
  [Chandra OCR](../README.md) — lalu auto-fill jumlah, tanggal, dan merchant
  ke form pengeluaran

> **Tidak perlu training data!** Chandra OCR adalah model pre-trained.
> Cukup pilih mode inference (`hf`, `vllm`, atau `mock`) lewat environment variable.

## Struktur

```
webapp/
├── app.py              # Flask app & route
├── db.py               # SQLite (transactions table)
├── ocr_service.py      # Wrapper Chandra OCR (mock | hf | vllm)
├── receipt_parser.py   # Heuristic parser: total, tanggal, merchant
├── templates/index.html
├── static/{style.css, app.js}
├── requirements.txt
└── README.md
```

## Mode OCR

Pilih lewat env var `CHANDRA_OCR_METHOD`:

| Mode | Kebutuhan | Untuk apa |
|------|-----------|-----------|
| `mock` (default) | tidak ada | Develop / coba UI. OCR mengembalikan struk contoh. |
| `tesseract` | binary `tesseract` + bahasa `ind` | **Struk cetak di CPU. Tanpa GPU. Rekomendasi untuk laptop.** |
| `hf` | GPU + `pip install chandra-ocr[hf]` | Chandra OCR via HuggingFace. |
| `vllm` | Server vLLM aktif (`chandra_vllm`) | Chandra OCR via vLLM (produksi). |

> **Catatan hardware:**
> - Chandra (`hf` / `vllm`) butuh **GPU NVIDIA ~16 GB VRAM**. Tidak realistis di
>   GPU 4 GB seperti RTX 3050 4GB — bahkan versi 4-bit pun akan kepenuhan
>   begitu vision encoder menambahkan image embeddings.
> - **Pakai `tesseract` kalau hardware terbatas.** Cukup CPU. Untuk struk
>   cetak rapi, akurasinya sudah memadai.

### Install Tesseract per OS

| OS | Perintah |
|----|----------|
| Ubuntu/Debian | `sudo apt install tesseract-ocr tesseract-ocr-ind tesseract-ocr-eng` |
| macOS (Homebrew) | `brew install tesseract tesseract-lang` |
| Windows | Download installer dari [UB-Mannheim Tesseract](https://github.com/UB-Mannheim/tesseract/wiki). Centang **Indonesian** saat install. Lalu set env `CHANDRA_OCR_TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` |

Verifikasi:

```bash
tesseract --version
tesseract --list-langs   # harus muncul 'ind' dan 'eng'
```

Optional env:

| Env | Default | Fungsi |
|-----|---------|--------|
| `CHANDRA_OCR_TESSERACT_LANG` | `ind+eng` | Bahasa OCR. Bisa `eng`, `ind`, atau gabungan |
| `CHANDRA_OCR_TESSERACT_CMD`  | (auto)  | Path absolut ke `tesseract.exe` (Windows) |

## Cara menjalankan

Dari root repository:

### 1. Mode `mock` (cepat, tanpa GPU — untuk develop UI)

```bash
pip install -r webapp/requirements.txt
python -m webapp.app
```

Buka <http://localhost:5000>. OCR endpoint akan mengembalikan teks contoh
(`TOKO SEMBAKO MAJU ... TOTAL 176.490 ...`) supaya alur auto-fill bisa diuji
tanpa model nyata.

### 2. Mode `tesseract` (CPU — rekomendasi untuk laptop tanpa GPU besar)

Install binary tesseract dulu (lihat tabel di atas), lalu:

```bash
pip install -r webapp/requirements.txt
CHANDRA_OCR_METHOD=tesseract python -m webapp.app
```

Untuk Windows PowerShell:

```powershell
$env:CHANDRA_OCR_METHOD="tesseract"
$env:CHANDRA_OCR_TESSERACT_CMD="C:\Program Files\Tesseract-OCR\tesseract.exe"
python -m webapp.app
```

### 3. Mode `hf` (HuggingFace, butuh GPU)

```bash
pip install -e .[hf]
pip install -r webapp/requirements.txt
CHANDRA_OCR_METHOD=hf python -m webapp.app
```

Saat OCR pertama kali dipanggil, model `datalab-to/chandra-ocr-2` akan
auto-download dari HuggingFace.

### 4. Mode `vllm` (server vLLM)

Terminal 1 — start server vLLM (butuh Docker + GPU):

```bash
chandra_vllm
```

Terminal 2 — jalankan webapp:

```bash
pip install -e .
pip install -r webapp/requirements.txt
CHANDRA_OCR_METHOD=vllm python -m webapp.app
```

## Endpoint

| Method | Path                              | Fungsi |
|-------:|-----------------------------------|--------|
| GET    | `/`                               | Halaman utama (form + tabel) |
| POST   | `/transactions`                   | Tambah transaksi (form-encoded) |
| POST   | `/transactions/<id>/delete`       | Hapus transaksi |
| POST   | `/ocr`                            | Upload file `receipt`, return JSON `{merchant, total, date, raw_text, receipt_path}` |
| GET    | `/uploads/<filename>`             | Akses file struk yang sudah diupload |

## Field yang diekstrak parser

`receipt_parser.py` memakai heuristic regex (cocok untuk struk Indonesia):

- **total**: cari kata kunci `Grand Total / Total Bayar / Total / Jumlah Bayar / Jumlah`,
  ambil angka terakhir di baris itu. Fallback: angka terbesar di teks.
- **date**: format `dd/mm/yyyy`, `dd-mm-yyyy`, `yyyy-mm-dd`, `dd/mm/yy`,
  `dd.mm.yyyy`.
- **merchant**: baris non-kosong pertama yang bukan tanggal/angka.

Mudah disesuaikan tanpa training — edit `TOTAL_KEYWORDS` atau `_DATE_PATTERNS`.

## Database

SQLite single-file di `webapp/finance.db` (otomatis dibuat saat startup).
Tabel `transactions`:

| kolom        | tipe  | catatan |
|--------------|-------|---------|
| id           | int   | PK auto |
| type         | text  | `income` / `expense` |
| amount       | real  | rupiah |
| description  | text  | bebas |
| category     | text  | makanan, transport, dst |
| occurred_at  | text  | `YYYY-MM-DD` |
| receipt_path | text  | relatif: `uploads/xxx.png` |
| ocr_raw      | text  | teks OCR mentah |
| created_at   | text  | timestamp |

Reset cepat: hapus file `webapp/finance.db`.
