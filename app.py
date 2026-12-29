"""Aplikasi visualisasi harga bahan pokok Jawa Timur (SISKAPERBAPO).

Pengguna: pedagang atau pembeli bahan pokok yang memutuskan beli di pasar
mana dan kapan. Data: harga harian 12 komoditas inti di 121 pasar pada
38 kabupaten/kota, jendela 7 hari akhir tiap bulan, Januari 2025 sampai
Desember 2026, dari SISKAPERBAPO Disperindag Jawa Timur.
"""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

FOLDER_DATA = Path(__file__).resolve().parent / "data"
KOMODITAS_BAWAAN = "Beras Premium"

HIJAU = "#2e6b34"
HIJAU_MUDA = "#8fbf7f"
KUNYIT = "#d98e04"
MERAH_BATA = "#b3402a"
TINTA = "#33302a"
KERTAS = "#faf6ec"


def muat_data() -> pd.DataFrame:
    """Baca berkas CSV bagian terurut nama, atau CSV utuh bila bagian tidak ada."""
    bagian = sorted(FOLDER_DATA.glob("harga_bahan_pokok_*.csv"))
    berkas = bagian if bagian else [FOLDER_DATA / "harga_bahan_pokok.csv"]
    rangka = [pd.read_csv(b, parse_dates=["tanggal"]) for b in berkas]
    return pd.concat(rangka, ignore_index=True)


def saring_ekstrem(data: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Buang harga di bawah 0,5x atau di atas 2x rata-rata provinsi hari itu.

    Nilai seperti cabe rawit Rp4 per kg hampir pasti salah ketik di sumber.
    Nilai hilang dibiarkan hilang, tidak diisi nol.
    """
    ekstrem = data["harga"].notna() & (
        (data["harga"] < 0.5 * data["rata_rata_provinsi"])
        | (data["harga"] > 2 * data["rata_rata_provinsi"])
    )
    return data[~ekstrem].copy(), int(ekstrem.sum())


def hari_terakhir(data: pd.DataFrame) -> pd.Timestamp:
    return data["tanggal"].max()


def pasar_termurah(data: pd.DataFrame, komoditas: str, tanggal) -> pd.Series:
    sub = data[
        (data["komoditas"] == komoditas) & (data["tanggal"] == tanggal)
    ].dropna(subset=["harga"])
    return sub.loc[sub["harga"].idxmin()]


def median_per_kabupaten(data: pd.DataFrame, komoditas: str, tanggal) -> pd.Series:
    sub = data[
        (data["komoditas"] == komoditas) & (data["tanggal"] == tanggal)
    ].dropna(subset=["harga"])
    return sub.groupby("kabupaten_kota")["harga"].median().sort_values()


def tren_bulanan(data: pd.DataFrame, komoditas: str) -> pd.Series:
    """Rata-rata provinsi per bulan dari jendela 7 hari akhir bulan."""
    sub = data[data["komoditas"] == komoditas].drop_duplicates("tanggal")
    return sub.set_index("tanggal")["rata_rata_provinsi"].resample("ME").mean()


def tren_kabupaten(data: pd.DataFrame, komoditas: str, kabupaten: str) -> pd.Series:
    """Median harga pasar satu kabupaten/kota per bulan."""
    sub = data[
        (data["komoditas"] == komoditas) & (data["kabupaten_kota"] == kabupaten)
    ].dropna(subset=["harga"])
    return sub.groupby(sub["tanggal"].dt.to_period("M"))["harga"].median()


def sebaran_per_komoditas(data: pd.DataFrame, tanggal) -> pd.Series:
    """Rentang antarkuartil harga antar pasar dibagi median, dalam persen."""
    sub = data[data["tanggal"] == tanggal].dropna(subset=["harga"])
    hasil = {}
    for komoditas, kelompok in sub.groupby("komoditas"):
        q1, median, q3 = kelompok["harga"].quantile([0.25, 0.5, 0.75])
        hasil[komoditas] = (q3 - q1) / median * 100
    return pd.Series(hasil).sort_values(ascending=False)


BULAN = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


def tanggal_indonesia(tanggal) -> str:
    return f"{tanggal.day} {BULAN[tanggal.month - 1]} {tanggal.year}"


def bulan_indonesia(tanggal) -> str:
    return f"{BULAN[tanggal.month - 1]} {tanggal.year}"


def rupiah(nilai: float) -> str:
    return "Rp" + f"{nilai:,.0f}".replace(",", ".")


def persen(nilai: float) -> str:
    return f"{nilai:.1f}".replace(".", ",") + "%"


def gaya_grafik(fig: go.Figure, tinggi: int) -> go.Figure:
    fig.update_layout(
        height=tinggi,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TINTA, size=12),
        showlegend=False,
    )
    return fig


@st.cache_data(show_spinner=False)
def data_bersih() -> tuple[pd.DataFrame, int, int]:
    mentah = muat_data()
    bersih, jumlah_ekstrem = saring_ekstrem(mentah)
    return bersih, jumlah_ekstrem, int(mentah["harga"].isna().sum())


def main() -> None:
    st.set_page_config(
        page_title="Harga Bahan Pokok Jawa Timur",
        layout="wide",
    )
    st.markdown(
        f"""
        <style>
        .stApp {{ background-color: {KERTAS}; }}
        h1, h2, h3 {{ font-family: Georgia, 'Times New Roman', serif; color: {TINTA}; }}
        .ikhtisar {{
            background-color: #fffdf6; border: 1px solid #e3d9c2;
            border-left: 6px solid {HIJAU}; border-radius: 8px;
            padding: 16px 20px; margin-bottom: 8px;
        }}
        .ikhtisar .besar {{ font-size: 1.6rem; font-weight: 700; color: {HIJAU}; }}
        </style>
        """,
        unsafe_allow_html=True,
    )

    data, jumlah_ekstrem, jumlah_hilang = data_bersih()
    tanggal = hari_terakhir(data)
    tanggal_teks = tanggal_indonesia(tanggal)

    st.title("Harga Bahan Pokok Jawa Timur")
    st.caption(
        "Untuk pedagang dan pembeli bahan pokok: pasar mana yang termurah hari ini, "
        "wilayah mana yang murah, dan bagaimana trennya. Data SISKAPERBAPO "
        "Disperindag Jawa Timur, 12 komoditas inti, 121 pasar, 38 kabupaten/kota, "
        "jendela 7 hari akhir tiap bulan Januari 2025 sampai Desember 2026. "
        f"Hari terakhir data: {tanggal_teks}."
    )

    daftar_komoditas = sorted(data["komoditas"].unique())
    daftar_kabupaten = ["Semua kabupaten/kota"] + sorted(data["kabupaten_kota"].unique())
    if "kabupaten_pilihan" not in st.session_state:
        st.session_state["kabupaten_pilihan"] = "Semua kabupaten/kota"

    kolom1, kolom2 = st.columns(2)
    with kolom1:
        komoditas = st.selectbox(
            "Komoditas",
            daftar_komoditas,
            index=daftar_komoditas.index(KOMODITAS_BAWAAN),
        )
    with kolom2:
        kabupaten = st.selectbox(
            "Kabupaten/kota (atau klik batang pada panel perbandingan)",
            daftar_kabupaten,
            key="kabupaten_pilihan",
        )
    kabupaten_terpilih = None if kabupaten == "Semua kabupaten/kota" else kabupaten

    # Panel 1: ikhtisar pasar termurah dengan pembanding provinsi.
    termurah = pasar_termurah(data, komoditas, tanggal)
    provinsi = float(termurah["rata_rata_provinsi"])
    selisih = provinsi - float(termurah["harga"])
    selisih_persen = selisih / provinsi * 100
    st.subheader(f"Pasar termurah {komoditas} pada {tanggal_teks}")
    st.markdown(
        f"""
        <div class="ikhtisar">
        <span class="besar">{termurah['pasar']}, {termurah['kabupaten_kota']}: {rupiah(termurah['harga'])}/kg</span><br>
        Rata-rata provinsi {rupiah(provinsi)}/kg, jadi pasar ini {rupiah(selisih)} atau
        {persen(selisih_persen)} lebih murah dari rata-rata provinsi.
        </div>
        """,
        unsafe_allow_html=True,
    )

    kolom_kiri, kolom_kanan = st.columns(2)

    # Panel 2: perbandingan median per kabupaten/kota, dapat diklik.
    with kolom_kiri:
        st.subheader("Median harga per kabupaten/kota")
        st.caption(
            f"{komoditas}, {tanggal_teks}. Klik satu batang untuk menyaring "
            "panel tren dan tabel pasar ke kabupaten/kota itu."
        )
        median_kab = median_per_kabupaten(data, komoditas, tanggal)
        warna = [
            KUNYIT if nama == kabupaten_terpilih else HIJAU
            for nama in median_kab.index
        ]
        fig = go.Figure(
            go.Bar(
                x=median_kab.values,
                y=median_kab.index,
                orientation="h",
                marker_color=warna,
                text=[rupiah(v) for v in median_kab.values],
                textposition="outside",
                customdata=median_kab.index,
                hovertemplate="%{y}: Rp%{x:,.0f}/kg<extra></extra>",
            )
        )
        fig.update_xaxes(
            title_text="Median harga (Rp/kg)",
            tickformat=",.0f",
            range=[0, median_kab.max() * 1.18],
        )
        fig.update_yaxes(autorange="reversed", tickfont=dict(size=10))
        pilihan = st.plotly_chart(
            gaya_grafik(fig, 760),
            width="stretch",
            on_select="rerun",
            key="batang_kabupaten",
        )
        titik = []
        if pilihan is not None:
            try:
                titik = pilihan["selection"]["points"]
            except (KeyError, TypeError):
                titik = []
        if titik:
            diklik = titik[0].get("customdata")
            if diklik and diklik != st.session_state["kabupaten_pilihan"]:
                st.session_state["kabupaten_pilihan"] = diklik
                st.rerun()
        nama_termurah = median_kab.index[0]
        st.caption(
            f"Termurah: {nama_termurah}, median {rupiah(median_kab.iloc[0])}/kg. "
            f"Termahal: {median_kab.index[-1]}, median {rupiah(median_kab.iloc[-1])}/kg."
        )

    with kolom_kanan:
        # Panel 3: tren bulanan rata-rata provinsi, plus kabupaten terpilih.
        st.subheader("Tren harga bulanan")
        tren = tren_bulanan(data, komoditas)
        awal, akhir = tren.iloc[0], tren.iloc[-1]
        perubahan = (akhir / awal - 1) * 100
        arah = "naik" if perubahan >= 0 else "turun"
        st.caption(
            f"Rata-rata provinsi {komoditas} {arah} {persen(abs(perubahan))} dari "
            f"{bulan_indonesia(tren.index[0])} ({rupiah(awal)}/kg) ke "
            f"{bulan_indonesia(tren.index[-1])} ({rupiah(akhir)}/kg). "
            "Tiap titik adalah rata-rata jendela 7 hari akhir bulan."
        )
        fig = go.Figure(
            go.Scatter(
                x=tren.index,
                y=tren.values,
                mode="lines+markers",
                line=dict(color=HIJAU, width=2.5),
                marker=dict(size=5),
                name="Rata-rata provinsi",
                hovertemplate="%{x|%b %Y}: Rp%{y:,.0f}/kg<extra></extra>",
            )
        )
        if kabupaten_terpilih:
            tren_kab = tren_kabupaten(data, komoditas, kabupaten_terpilih)
            fig.add_trace(
                go.Scatter(
                    x=tren_kab.index.to_timestamp("M"),
                    y=tren_kab.values,
                    mode="lines+markers",
                    line=dict(color=KUNYIT, width=2.5),
                    marker=dict(size=5),
                    name=f"Median {kabupaten_terpilih}",
                    hovertemplate="%{x|%b %Y}: Rp%{y:,.0f}/kg<extra></extra>",
                )
            )
            fig.update_layout(showlegend=True, legend=dict(orientation="h", y=1.12))
        fig.update_yaxes(title_text="Harga (Rp/kg)", tickformat=",.0f")
        st.plotly_chart(gaya_grafik(fig, 340), width="stretch")

        # Panel 4: hubungan, sebaran antar pasar per komoditas.
        st.subheader("Sebaran harga antar pasar per komoditas")
        sebaran = sebaran_per_komoditas(data, tanggal)
        st.caption(
            f"Rentang antarkuartil dibagi median pada {tanggal_teks}. Makin besar, "
            "makin menentukan pilihan pasar. "
            f"Terlebar: {sebaran.index[0]} {persen(sebaran.iloc[0])}. "
            f"Tersempit: {sebaran.index[-1]} {persen(sebaran.iloc[-1])}."
        )
        warna_sebaran = [
            KUNYIT if nama == komoditas else HIJAU_MUDA for nama in sebaran.index
        ]
        fig = go.Figure(
            go.Bar(
                x=sebaran.values,
                y=sebaran.index,
                orientation="h",
                marker_color=warna_sebaran,
                hovertemplate="%{y}: %{x:.1f}%<extra></extra>",
            )
        )
        fig.update_xaxes(title_text="Sebaran (% dari median)")
        fig.update_yaxes(autorange="reversed", tickfont=dict(size=11))
        st.plotly_chart(gaya_grafik(fig, 360), width="stretch")

    # Panel 5: rincian tabel pasar terurut harga.
    judul_tabel = f"Rincian harga {komoditas} per pasar pada {tanggal_teks}"
    if kabupaten_terpilih:
        judul_tabel += f", {kabupaten_terpilih}"
    st.subheader(judul_tabel)
    tabel = data[
        (data["komoditas"] == komoditas) & (data["tanggal"] == tanggal)
    ].dropna(subset=["harga"])
    if kabupaten_terpilih:
        tabel = tabel[tabel["kabupaten_kota"] == kabupaten_terpilih]
    tabel = tabel.sort_values("harga").copy()
    tabel["Selisih dari provinsi (Rp/kg)"] = (
        tabel["harga"] - tabel["rata_rata_provinsi"]
    ).astype(int)
    tabel["Selisih dari provinsi (%)"] = (
        (tabel["harga"] / tabel["rata_rata_provinsi"] - 1) * 100
    ).round(1)
    tampil = tabel.rename(
        columns={
            "pasar": "Pasar",
            "kabupaten_kota": "Kabupaten/kota",
            "harga": "Harga (Rp/kg)",
            "rata_rata_provinsi": "Rata-rata provinsi (Rp/kg)",
        }
    )[
        [
            "Pasar",
            "Kabupaten/kota",
            "Harga (Rp/kg)",
            "Rata-rata provinsi (Rp/kg)",
            "Selisih dari provinsi (Rp/kg)",
            "Selisih dari provinsi (%)",
        ]
    ]
    st.dataframe(tampil, width="stretch", hide_index=True, height=420)

    st.caption(
        f"Catatan data: {jumlah_ekstrem} harga ekstrem di bawah 0,5 kali atau di atas "
        "2 kali rata-rata provinsi hari itu disaring dari semua panel karena hampir "
        f"pasti salah ketik di sumber. {jumlah_hilang} sel harga hilang dibiarkan "
        "hilang, tidak diisi nol. Harga pasar cenderung tetap selama jendela 7 hari, "
        "jadi perubahan di dalam jendela lebih mencerminkan pelaporan. Sumber: "
        "SISKAPERBAPO Disperindag Jawa Timur, "
        "https://siskaperbapo.jatimprov.go.id/harga-komoditas"
    )


if __name__ == "__main__":
    main()
