#!/usr/bin/env python3
"""Ambil data harga bahan pokok SISKAPERBAPO untuk Final Project.

Sumber: https://siskaperbapo.jatimprov.go.id/harga-komoditas
(Sistem Informasi Ketersediaan dan Perkembangan Harga Bahan Pokok
di Jawa Timur, Disperindag Jatim).

Cakupan: 12 komoditas inti, jendela 7 hari pada akhir tiap bulan,
Januari 2025 sampai Desember 2026 (24 bulan x 12 komoditas =
288 permintaan POST). Antarpermintaan diberi jeda minimal 0,7
detik. Bila server menolak (misalnya 403/429) atau respons tidak
berisi tabel harga, skrip berhenti dan tidak memaksa.

Hasil: data/harga_bahan_pokok.csv dengan kolom tanggal, komoditas,
satuan, kabupaten_kota, pasar, harga, rata_rata_provinsi. Satu
baris per pasar per hari per komoditas; harga kosong bila sumber
menampilkan "-". Rata-rata provinsi pada tanggal dan komoditas
yang sama diisi pada tiap baris.

Jalankan dari folder aplikasi:
    python3 scripts/ambil_data.py
"""

import calendar
import csv
import re
import sys
import time
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import requests

URL = "https://siskaperbapo.jatimprov.go.id/harga-komoditas"
USER_AGENT = (
    "Mozilla/5.0 (pengambilan data tugas kuliah Final Project "
    "Visualisasi Data Lanjut, Magister Informatika Telkom University; "
    "288 permintaan berjeda untuk 12 komoditas, 2025-2026)"
)
JEDA_DETIK = 0.7
TAHUN_AWAL, TAHUN_AKHIR = 2025, 2026

# Nama komoditas yang diputuskan kelompok, dipetakan ke label persis
# pada opsi formulir SISKAPERBAPO. Dua nama tidak tersedia persis di
# portal, jadi dipakai label terdekat:
#   Bawang Putih Sinco/Honan -> Bawang Putih / kg
#   Terigu Protein Sedang    -> Tepung Terigu / kg
KOMODITAS = [
    "Beras Premium / kg",
    "Beras Medium / kg",
    "Gula Kristal Putih / kg",
    "Minyak Goreng Curah / kg",
    "Daging Sapi Paha Belakang / kg",
    "Daging Ayam Ras / kg",
    "Telur Ayam Ras / kg",
    "Cabe Merah Besar / kg",
    "Cabe Rawit Merah / kg",
    "Bawang Merah / kg",
    "Bawang Putih / kg",
    "Tepung Terigu / kg",
]

BULAN = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "Mei": 5, "Jun": 6,
    "Jul": 7, "Agu": 8, "Sep": 9, "Okt": 10, "Nov": 11, "Des": 12,
}

KOLOM = [
    "tanggal", "komoditas", "satuan", "kabupaten_kota", "pasar",
    "harga", "rata_rata_provinsi",
]


class PenguraiHalaman(HTMLParser):
    """Ambil token CSRF, opsi komoditas, dan baris tabel harga."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.csrf_token = None
        self.opsi = {}          # label -> nilai formulir
        self.baris_tabel = []   # daftar baris, tiap baris daftar sel
        self._dalam_opsi = None
        self._dalam_tabel = False
        self._baris = None
        self._sel = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "input" and a.get("name") == "csrf_token":
            self.csrf_token = a.get("value")
        elif tag == "option":
            self._dalam_opsi = [a.get("value"), ""]
        elif tag == "table":
            self._dalam_tabel = True
        elif self._dalam_tabel and tag == "tr":
            self._baris = []
        elif self._dalam_tabel and tag in ("td", "th"):
            self._sel = ""

    def handle_endtag(self, tag):
        if tag == "option" and self._dalam_opsi is not None:
            nilai, label = self._dalam_opsi
            label = " ".join(label.split())
            if nilai and label:
                self.opsi[label] = nilai
            self._dalam_opsi = None
        elif tag == "table":
            self._dalam_tabel = False
        elif self._dalam_tabel and tag in ("td", "th") and self._sel is not None:
            self._baris.append(" ".join(self._sel.split()))
            self._sel = None
        elif self._dalam_tabel and tag == "tr" and self._baris is not None:
            if self._baris:
                self.baris_tabel.append(self._baris)
            self._baris = None

    def handle_data(self, data):
        if self._dalam_opsi is not None:
            self._dalam_opsi[1] += data
        if self._sel is not None:
            self._sel += data


def urai_halaman(html):
    p = PenguraiHalaman()
    p.feed(html)
    return p


def urai_harga(teks):
    """'15.218' -> 15218; '-' atau kosong -> None."""
    teks = teks.strip()
    if teks in ("", "-"):
        return None
    # Format Indonesia: titik pemisah ribuan, koma desimal.
    nilai = float(teks.replace(".", "").replace(",", "."))
    return int(nilai) if nilai == int(nilai) else nilai


def urai_tanggal_kepala(teks):
    """'29 Des 2026' -> date(2026, 12, 29)."""
    m = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})", teks.strip())
    if not m or m.group(2) not in BULAN:
        raise ValueError(f"Kepala tanggal tidak dikenal: {teks!r}")
    return date(int(m.group(3)), BULAN[m.group(2)], int(m.group(1)))


def pisah_label(label):
    """'Beras Premium / kg' -> ('Beras Premium', 'kg')."""
    if " / " in label:
        nama, satuan = label.rsplit(" / ", 1)
        return nama.strip(), satuan.strip()
    return label.strip(), ""


def baris_dari_respons(html, label_komoditas, tanggal_akhir):
    """Ubah satu respons tabel 7 hari menjadi baris-baris CSV."""
    halaman = urai_halaman(html)
    if not halaman.baris_tabel:
        raise RuntimeError(
            f"Tidak ada tabel harga pada respons {label_komoditas} "
            f"{tanggal_akhir}. Berhenti, tidak memaksa."
        )
    kepala = halaman.baris_tabel[0]
    tanggal_kolom = [urai_tanggal_kepala(s) for s in kepala[2:]]
    # Jendela normalnya 7 hari sampai tanggal_akhir. Untuk bulan
    # berjalan yang belum berakhir, situs hanya mengembalikan hari
    # yang sudah tersedia, misalnya 25-29 Desember 2026 untuk
    # permintaan tanggal_akhir 31 Desember 2026. Itu diterima apa
    # adanya dan dicatat sebagai jendela terpotong.
    from datetime import timedelta
    if (
        not 1 <= len(tanggal_kolom) <= 7
        or tanggal_kolom[0] != tanggal_akhir - timedelta(days=6)
        or tanggal_kolom[-1] > tanggal_akhir
        or tanggal_kolom != sorted(tanggal_kolom)
    ):
        raise RuntimeError(
            f"Rentang tanggal respons tidak sesuai permintaan: "
            f"{tanggal_kolom} untuk tanggal_akhir={tanggal_akhir}."
        )

    komoditas, satuan = pisah_label(label_komoditas)
    rata_rata = [None] * 7
    kabupaten_kota = None
    hasil = []
    for baris in halaman.baris_tabel[1:]:
        nomor, lokasi, sel_harga = baris[0], baris[1], baris[2:9]
        if nomor == "#":  # baris rata-rata provinsi
            rata_rata = [urai_harga(s) for s in sel_harga]
        elif re.fullmatch(r"\d+", nomor):  # judul kabupaten/kota
            kabupaten_kota = lokasi
        elif re.fullmatch(r"\d+\.\d+", nomor):  # baris pasar
            if kabupaten_kota is None:
                raise RuntimeError(f"Pasar {lokasi} tanpa kabupaten/kota.")
            for i, tanggal in enumerate(tanggal_kolom):
                hasil.append({
                    "tanggal": tanggal.isoformat(),
                    "komoditas": komoditas,
                    "satuan": satuan,
                    "kabupaten_kota": kabupaten_kota,
                    "pasar": lokasi,
                    "harga": urai_harga(sel_harga[i]),
                    "rata_rata_provinsi": rata_rata[i],
                })
        else:
            raise RuntimeError(f"Baris tabel tidak dikenal: {baris!r}")
    if not hasil:
        raise RuntimeError(
            f"Tidak ada baris pasar pada respons {label_komoditas} "
            f"{tanggal_akhir}. Berhenti, tidak memaksa."
        )
    return hasil, halaman.csrf_token


def akhir_bulan(tahun, bulan):
    return date(tahun, bulan, calendar.monthrange(tahun, bulan)[1])


def main():
    folder_data = Path(__file__).resolve().parent.parent / "data"
    folder_data.mkdir(parents=True, exist_ok=True)
    berkas_hasil = folder_data / "harga_bahan_pokok.csv"
    berkas_sebagian = folder_data / "harga_bahan_pokok.csv.sebagian"

    sesi = requests.Session()
    sesi.headers.update({"User-Agent": USER_AGENT, "Referer": URL})

    respons = sesi.get(URL, timeout=60)
    respons.raise_for_status()
    halaman = urai_halaman(respons.text)
    if not halaman.csrf_token:
        raise RuntimeError("Token CSRF tidak ditemukan pada halaman formulir.")
    token = halaman.csrf_token

    nilai_komoditas = {}
    for label in KOMODITAS:
        if label not in halaman.opsi:
            raise RuntimeError(
                f"Komoditas {label!r} tidak ada pada opsi formulir. "
                f"Opsi tersedia: {sorted(halaman.opsi)}"
            )
        nilai_komoditas[label] = halaman.opsi[label]

    jadwal = [
        (label, akhir_bulan(tahun, bulan))
        for tahun in range(TAHUN_AWAL, TAHUN_AKHIR + 1)
        for bulan in range(1, 13)
        for label in KOMODITAS
    ]
    # Lanjutkan dari berkas sebagian bila ada, agar permintaan yang
    # sudah berhasil tidak diulang ke server. Satu jendela dikenali
    # dari pasangan komoditas dan bulan tanggalnya, karena jendela
    # akhir bulan selalu mulai tanggal 22 atau sesudahnya pada bulan
    # yang sama.
    selesai = set()
    total_baris = 0
    if berkas_sebagian.exists() and berkas_sebagian.stat().st_size > 0:
        with open(berkas_sebagian, newline="", encoding="utf-8") as f:
            baris_lama = list(csv.DictReader(f))
        tanggal_per_jendela = {}
        for b in baris_lama:
            kunci = (b["komoditas"], b["tanggal"][:7])
            tanggal_per_jendela.setdefault(kunci, set()).add(b["tanggal"])
        # Jendela bulan berjalan yang terpotong (kurang dari 7 hari)
        # tidak dianggap selesai: barisnya dibuang dan jendelanya
        # diambil ulang, agar pengambilan setelah bulan berakhir
        # memperoleh ketujuh harinya.
        selesai = {
            kunci for kunci, tanggal in tanggal_per_jendela.items()
            if len(tanggal) == 7
        }
        baris_lama = [
            b for b in baris_lama
            if (b["komoditas"], b["tanggal"][:7]) in selesai
        ]
        total_baris = len(baris_lama)
        with open(berkas_sebagian, "w", newline="", encoding="utf-8") as f:
            penulis_lama = csv.DictWriter(f, fieldnames=KOLOM)
            penulis_lama.writeheader()
            penulis_lama.writerows(baris_lama)
    if selesai:
        jadwal = [
            (label, t) for label, t in jadwal
            if (pisah_label(label)[0], t.isoformat()[:7]) not in selesai
        ]
        print(
            f"Melanjutkan: {len(selesai)} jendela sudah ada "
            f"({total_baris} baris), tersisa {len(jadwal)} permintaan.",
            flush=True,
        )
    print(f"Total permintaan kali ini: {len(jadwal)}", flush=True)

    mode = "a" if total_baris else "w"
    with open(berkas_sebagian, mode, newline="", encoding="utf-8") as f:
        penulis = csv.DictWriter(f, fieldnames=KOLOM)
        if mode == "w":
            penulis.writeheader()
        for i, (label, tanggal_akhir) in enumerate(jadwal, start=1):
            data_formulir = {
                "csrf_token": token,
                "tanggal_akhir": tanggal_akhir.isoformat(),
                "komoditas": nilai_komoditas[label],
            }
            try:
                respons = sesi.post(URL, data=data_formulir, timeout=90)
            except requests.Timeout:
                # Satu percobaan ulang setelah jeda panjang. Bila
                # tetap timeout, berhenti dan tidak memaksa.
                print(
                    f"Timeout pada permintaan ke-{i} ({label}, "
                    f"{tanggal_akhir}); menunggu 15 detik lalu "
                    f"mencoba sekali lagi.",
                    flush=True,
                )
                time.sleep(15)
                respons = sesi.post(URL, data=data_formulir, timeout=90)
            if respons.status_code != 200:
                raise RuntimeError(
                    f"Server menjawab HTTP {respons.status_code} pada "
                    f"permintaan ke-{i} ({label}, {tanggal_akhir}). "
                    f"Berhenti, tidak memaksa. Baris yang sudah "
                    f"terambil ada di {berkas_sebagian}."
                )
            baris, token_baru = baris_dari_respons(
                respons.text, label, tanggal_akhir
            )
            if token_baru:
                token = token_baru
            for b in baris:
                penulis.writerow({
                    k: ("" if b[k] is None else b[k]) for k in KOLOM
                })
            f.flush()
            total_baris += len(baris)
            if i % 12 == 0 or i == len(jadwal):
                print(
                    f"{i}/{len(jadwal)} permintaan, "
                    f"{total_baris} baris, terakhir {label} "
                    f"sampai {tanggal_akhir}",
                    flush=True,
                )
            if i < len(jadwal):
                # Jeda penuh antarpermintaan, di luar waktu respons.
                time.sleep(JEDA_DETIK)

    berkas_sebagian.replace(berkas_hasil)
    print(f"Selesai: {total_baris} baris ditulis ke {berkas_hasil}")


if __name__ == "__main__":
    try:
        main()
    except Exception as galat:
        print(f"GAGAL: {galat}", file=sys.stderr)
        sys.exit(1)
