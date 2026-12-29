"""Pecah CSV utuh menjadi bagian di bawah 2 MB untuk repo GitHub.

Jalankan dari folder aplikasi: python scripts/pecah_data.py
Membaca data/harga_bahan_pokok.csv dan menulis
data/harga_bahan_pokok_01.csv, _02.csv, dan seterusnya.
Aplikasi membaca semua berkas bagian terurut nama dan menggabungkannya.
"""

import csv
from pathlib import Path

BARIS_PER_BAGIAN = 20_000
FOLDER_DATA = Path(__file__).resolve().parent.parent / "data"


def main() -> None:
    sumber = FOLDER_DATA / "harga_bahan_pokok.csv"
    for lama in FOLDER_DATA.glob("harga_bahan_pokok_*.csv"):
        lama.unlink()

    with sumber.open(newline="", encoding="utf-8") as berkas:
        pembaca = csv.reader(berkas)
        kepala = next(pembaca)
        bagian = 0
        penulis = None
        keluaran = None
        for i, baris in enumerate(pembaca):
            if i % BARIS_PER_BAGIAN == 0:
                if keluaran:
                    keluaran.close()
                bagian += 1
                keluaran = (FOLDER_DATA / f"harga_bahan_pokok_{bagian:02d}.csv").open(
                    "w", newline="", encoding="utf-8"
                )
                penulis = csv.writer(keluaran)
                penulis.writerow(kepala)
            penulis.writerow(baris)
        if keluaran:
            keluaran.close()

    for berkas in sorted(FOLDER_DATA.glob("harga_bahan_pokok_*.csv")):
        print(berkas.name, berkas.stat().st_size, "byte")


if __name__ == "__main__":
    main()
