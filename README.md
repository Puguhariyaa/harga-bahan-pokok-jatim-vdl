# Harga Bahan Pokok Jawa Timur

Aplikasi visualisasi interaktif untuk pedagang dan pembeli bahan pokok:
pasar mana yang termurah hari ini, kabupaten/kota mana yang murah, bagaimana
tren harganya, komoditas apa yang paling menentukan pilihan pasar, dan berapa
rincian harga tiap pasar dibanding rata-rata provinsi.

## Data

Sumber: SISKAPERBAPO, Sistem Informasi Ketersediaan dan Perkembangan Harga
Bahan Pokok di Jawa Timur, dikelola Disperindag Jawa Timur.
Alamat: https://siskaperbapo.jatimprov.go.id/harga-komoditas

Cakupan: 12 komoditas inti (Beras Premium, Beras Medium, Gula Kristal Putih,
Minyak Goreng Curah, Daging Sapi Paha Belakang, Daging Ayam Ras, Telur Ayam
Ras, Cabe Merah Besar, Cabe Rawit Merah, Bawang Merah, Bawang Putih, Tepung
Terigu), 121 pasar di 38 kabupaten/kota, jendela 7 hari akhir tiap bulan
Januari 2025 sampai Desember 2026, total 241.032 baris. Hari terakhir data
29 Desember 2026 karena bulan berjalan belum berakhir saat data diambil.

Mengambil ulang data:

```
python scripts/ambil_data.py
python scripts/pecah_data.py
```

Skrip pertama mengambil tabel harga dari formulir situs dengan jeda
antarpermintaan dan menulis `data/harga_bahan_pokok.csv`. Berkas utuh itu
18 MB, terlalu besar untuk repo, jadi skrip kedua memecahnya menjadi berkas
bagian di bawah 2 MB bernama `data/harga_bahan_pokok_01.csv` dan seterusnya.
Aplikasi membaca semua berkas bagian terurut nama dan menggabungkannya.
Berkas utuh tidak ikut repo.

## Keputusan data

- Harga ekstrem di bawah 0,5 kali atau di atas 2 kali rata-rata provinsi hari
  itu disaring dari semua panel. Jumlahnya 164 sel, contohnya cabe rawit
  Rp4 per kg yang hampir pasti salah ketik di sumber. Jumlah ini dinyatakan
  di aplikasi.
- Nilai hilang 2.016 sel (0,84%) dibiarkan hilang, tidak diisi nol. Sebagian
  bersifat struktural: pasangan pasar dan komoditas tertentu tidak pernah
  dilaporkan.
- Nama komoditas mengikuti portal sumber. Bawang Putih dan Tepung Terigu
  adalah label portalnya.
- Identitas pasar memakai pasangan kabupaten/kota dan nama pasar karena lima
  nama pasar dipakai di lebih dari satu wilayah.
- Harga pasar cenderung tetap selama jendela 7 hari, jadi perubahan di dalam
  jendela lebih mencerminkan pelaporan daripada pasar yang bergerak tiap hari.

## Lima pertanyaan pengguna

1. Ikhtisar: pasar mana yang termurah untuk Beras Premium pada hari terakhir
   data? Pasar Sukorejo, Kabupaten Pasuruan, Rp14.000 per kg, rata-rata
   provinsi Rp15.218.
2. Perbandingan: kabupaten/kota mana median harga Beras Premiumnya termurah?
   Kabupaten Trenggalek, Rp14.450 per kg.
3. Tren: Beras Premium naik berapa persen dari Januari 2025 ke Desember 2026?
   Naik 6,4%, dari Rp14.274 ke Rp15.187 per kg.
4. Hubungan: komoditas mana sebaran harga antar pasarnya paling lebar?
   Bawang Merah, rentang antarkuartil 15,6% dari median pada 29 Desember 2026.
5. Rincian: berapa harga Beras Premium di Pasar Sukorejo dan selisihnya dari
   rata-rata provinsi? Rp14.000 per kg, Rp1.218 atau 8,0% lebih murah.

Kelima kunci diperiksa oleh `python scripts/verifikasi_kunci.py`.

## Menjalankan

```
pip install -r requirements.txt
streamlit run app.py
```

Interaksi terkoordinasi: klik batang kabupaten/kota pada panel perbandingan
menyaring garis tren pembanding dan tabel pasar ke kabupaten/kota itu.
