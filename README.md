# TIRIZ DSS — Modern dashboard

## Menjalankan di VS Code (Windows PowerShell)
Salin file `app3.py`, `tiriz_core.py`, `style.css`, `requirements.txt` dan folder `.streamlit` ke folder project lama. Cadangkan versi lama terlebih dahulu. Pertahankan `logo_tiriz.png` dan `Database_ModelBase_SPK_Tiriz_Revisi_Dosen_v3.xlsx` (tidak disertakan dalam paket ini). Nama file Excel bawaan dapat diubah pada variabel `DEFAULT` di app3.py. Tanpa file bawaan, unggah Excel lewat sidebar.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app3.py
```

Buka http://localhost:8501. Jika belum punya `.venv`, jalankan `python -m venv .venv` terlebih dahulu.

## Deploy
Uji lokal dahulu. Untuk mempertahankan URL Streamlit lama, commit file baru dan `.streamlit/config.toml` ke repository yang sama, dengan main file tetap `app3.py`. Jangan upload `.venv`, data rahasia atau kredensial. Pastikan `tiriz_core.py` dan `style.css` satu folder dengan app3.py. Restart aplikasi Cloud jika diperlukan.

## Fitur
Ringkasan, kalkulator interaktif, rekomendasi min(Q,X), peringatan kapasitas/anggaran, grafik interaktif, filter rentang, SMA3, sensitivitas harga, tabel dan ekspor CSV, panduan model. Tema terang dengan sidebar terang berteks navy. Pengunggahan Excel menggunakan BytesIO dan validasi struktur. Parameter simulasi otomatis kembali ke default data baru saat isi file berubah. Tombol contoh 35 L untuk presentasi; input D=25, P=2, S=15, C=70, H=13000 menghasilkan 35 L dan Rp455.000.

## Batasan
Database dan logo asli tidak tersedia pada paket ini; gunakan file yang sudah dimiliki. Tidak ada sinkronisasi permanen antar pengguna. Tidak menghitung ulang pergerakan stok dari transaksi atau memeriksa kelayakan batch otomatis. Validasi lintas sheet adalah peringatan, bukan koreksi otomatis. Forecast menggunakan tiga catatan sebelumnya (kebutuhan, bukan hanya pemakaian terpenuhi), dengan asumsi awal 25 L/hari. Periode normal dua hari. Anggaran hanya peringatan. Kapasitas dan anggaran adalah asumsi proyek. Uji dengan workbook asli sebelum mengganti aplikasi publik.
