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
| `mock` (default) | tidak ada | Develop / coba UI tanpa GPU. OCR mengembalikan struk contoh. |
| `hf` | GPU + `pip install chandra-ocr[hf]` | Jalan langsung di proses Python (HuggingFace). |
| `vllm` | Server vLLM aktif (`chandra_vllm`) | Produksi / batch processing. |

> **Catatan hardware:** Chandra OCR adalah Vision Language Model.
> Mode `hf` atau `vllm` praktis butuh GPU NVIDIA dengan VRAM ~16 GB+.
> Mode `mock` cukup CPU.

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

### 2. Mode `hf` (HuggingFace, butuh GPU)

```bash
pip install -e .[hf]
pip install -r webapp/requirements.txt
CHANDRA_OCR_METHOD=hf python -m webapp.app
```

Saat OCR pertama kali dipanggil, model `datalab-to/chandra-ocr-2` akan
auto-download dari HuggingFace.

### 3. Mode `vllm` (server vLLM)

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
