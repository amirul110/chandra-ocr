// Catatan Keuangan + OCR Struk
const ocrForm = document.getElementById("ocr-form");
const ocrStatus = document.getElementById("ocr-status");
const ocrResult = document.getElementById("ocr-result");
const receiptPreview = document.getElementById("receipt-preview");
const ocrText = document.getElementById("ocr-text");

const txForm = document.getElementById("tx-form");
const fAmount = document.getElementById("amount");
const fDesc = document.getElementById("description");
const fDate = document.getElementById("occurred_at");
const fType = document.getElementById("type");
const fReceiptPath = document.getElementById("receipt_path");
const fOcrRaw = document.getElementById("ocr_raw");

// Default tanggal hari ini
if (fDate && !fDate.value) {
  fDate.value = new Date().toISOString().slice(0, 10);
}

function showStatus(message, kind) {
  ocrStatus.textContent = message;
  ocrStatus.className = `status ${kind}`;
  ocrStatus.classList.remove("hidden");
}

ocrForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const fileInput = document.getElementById("receipt");
  if (!fileInput.files[0]) return;

  const file = fileInput.files[0];

  // Pratinjau gambar (hanya untuk image, bukan PDF)
  if (file.type.startsWith("image/")) {
    receiptPreview.src = URL.createObjectURL(file);
    receiptPreview.classList.remove("hidden");
  } else {
    receiptPreview.classList.add("hidden");
  }

  showStatus("Mengirim ke OCR... (bisa makan beberapa detik)", "loading");
  ocrResult.classList.add("hidden");

  const fd = new FormData();
  fd.append("receipt", file);

  try {
    const resp = await fetch("/ocr", { method: "POST", body: fd });
    const data = await resp.json();

    if (!resp.ok) {
      showStatus(data.error || `Gagal (HTTP ${resp.status})`, "error");
      return;
    }

    // Tampilkan teks
    ocrText.textContent = data.raw_text || "(kosong)";
    ocrResult.classList.remove("hidden");

    // Auto-fill form pengeluaran
    fType.value = "expense";
    if (data.total != null) fAmount.value = data.total;
    if (data.merchant) fDesc.value = data.merchant;
    if (data.date) fDate.value = data.date;
    if (data.receipt_path) fReceiptPath.value = data.receipt_path;
    fOcrRaw.value = data.raw_text || "";

    const found = [];
    if (data.merchant) found.push(`merchant: ${data.merchant}`);
    if (data.total != null) found.push(`total: Rp ${data.total.toLocaleString("id-ID")}`);
    if (data.date) found.push(`tanggal: ${data.date}`);
    showStatus(
      "Selesai. " + (found.length ? "Auto-fill: " + found.join(", ") : "Form tidak otomatis terisi, silakan cek teks OCR di bawah."),
      "success"
    );
  } catch (err) {
    showStatus("Error: " + err.message, "error");
  }
});
