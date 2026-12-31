# Warung Kita

Aplikasi pertokoan sederhana dengan Python, Flask, SQLite, HTML, dan CSS.

## Fitur
- Daftar dan pencarian produk
- Saldo awal Rp10.000 per pembeli (satu sesi browser)
- Keranjang belanja dan checkout
- Riwayat transaksi

## Cara menjalankan
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Di Linux/macOS gunakan `source venv/bin/activate`. Buka http://127.0.0.1:5000

## Skenario pengujian
Klik "Mulai sebagai pembeli baru" sebelum tiap kasus.

| Kasus | Langkah | Hasil |
|---|---|---|
| Berhasil | Beli 2 Air Mineral | Total Rp6.000, saldo Rp4.000 |
| Saldo kurang | Beli 1 Payung Lipat | Ditolak, saldo Rp10.000 |
| Stok kurang | Beli 2 Cokelat Batang | Ditolak, saldo tetap |

Untuk mengembalikan stok awal, hentikan aplikasi lalu hapus `toko.db`.
