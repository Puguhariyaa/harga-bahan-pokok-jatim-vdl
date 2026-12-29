"""Verifikasi lima kunci jawaban dari fungsi agregasi aplikasi.

Jalankan dari folder aplikasi: python scripts/verifikasi_kunci.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app


def main() -> None:
    mentah = app.muat_data()
    data, jumlah_ekstrem = app.saring_ekstrem(mentah)
    tanggal = app.hari_terakhir(data)
    assert str(tanggal.date()) == "2026-12-29", tanggal
    print(f"Baris mentah {len(mentah)}, harga ekstrem disaring {jumlah_ekstrem}")

    # 1. Ikhtisar: pasar termurah Beras Premium hari terakhir.
    termurah = app.pasar_termurah(data, "Beras Premium", tanggal)
    assert termurah["pasar"] == "Pasar Sukorejo", termurah["pasar"]
    assert termurah["kabupaten_kota"] == "Kabupaten Pasuruan"
    assert termurah["harga"] == 14000, termurah["harga"]
    assert termurah["rata_rata_provinsi"] == 15218
    print("1 Ikhtisar lolos: Pasar Sukorejo, Kabupaten Pasuruan, Rp14.000, provinsi Rp15.218")

    # 2. Perbandingan: kabupaten/kota median Beras Premium termurah.
    median_kab = app.median_per_kabupaten(data, "Beras Premium", tanggal)
    assert median_kab.index[0] == "Kabupaten Trenggalek", median_kab.index[0]
    assert median_kab.iloc[0] == 14450, median_kab.iloc[0]
    print("2 Perbandingan lolos: Kabupaten Trenggalek, median Rp14.450")

    # 3. Tren: rata-rata provinsi Beras Premium Jan 2025 ke Des 2026.
    tren = app.tren_bulanan(data, "Beras Premium")
    awal, akhir = tren.iloc[0], tren.iloc[-1]
    perubahan = round((akhir / awal - 1) * 100, 1)
    assert round(awal) == 14274, awal
    assert round(akhir) == 15187, akhir
    assert perubahan == 6.4, perubahan
    print("3 Tren lolos: Rp14.274 ke Rp15.187, naik 6,4%")

    # 4. Hubungan: sebaran antar pasar terlebar.
    sebaran = app.sebaran_per_komoditas(data, tanggal)
    assert sebaran.index[0] == "Bawang Merah", sebaran.index[0]
    assert round(sebaran.iloc[0], 1) == 15.6, sebaran.iloc[0]
    print("4 Hubungan lolos: Bawang Merah, sebaran 15,6%")

    # 5. Rincian: selisih Pasar Sukorejo dari rata-rata provinsi.
    selisih = termurah["rata_rata_provinsi"] - termurah["harga"]
    selisih_persen = round(selisih / termurah["rata_rata_provinsi"] * 100, 1)
    assert selisih == 1218, selisih
    assert selisih_persen == 8.0, selisih_persen
    print("5 Rincian lolos: Rp1.218 atau 8,0% di bawah rata-rata provinsi")

    print("Kelima kunci lolos.")


if __name__ == "__main__":
    main()
