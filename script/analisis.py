"""Skrip Analisis Probabilitas & Statistika Tugas Besar Modul 06."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from scipy import stats
import statsmodels.api as sm
from statsmodels.formula.api import ols
from statsmodels.stats.anova import anova_lm

sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "dataset.csv"
OUTPUT_DIR = BASE_DIR / "output"
EXCEL_PATH = OUTPUT_DIR / "hasil_analisis.xlsx"

ALPHA = 0.05
SIGMA0 = 5.0  # 5% dari rentang 0–100 °C, sama dengan batas RMSE
TOLERANSI = 2.0
# Uji t ulang pada subsampel: ambil 1 data tiap 50 s (setiap data ke-5) agar data lebih saling bebas.
LANGKAH_SUBSAMPEL = 5
TRANSIEN_MAX_T = 40
K_KELAS = 8
RENTANG_SKALA = 100.0

COL_WAKTU = "Waktu (s)"
COL_STD = "DS18B20 standar (°C)"
RANGKAIAN_META = [
    ("Rangkaian I", "Rangkaian I (°C)", "Error I (°C)", "e1", "#1f77b4"),
    ("Rangkaian II", "Rangkaian II (°C)", "Error II (°C)", "e2", "#ff7f0e"),
    ("Rangkaian III", "Rangkaian III (°C)", "Error III (°C)", "e3", "#2ca02c"),
]
COLOR_STD = "#222222"


def format_uji_hipotesis(
    objek: str,
    h0: str,
    h1: str,
    stat_uji: float,
    nilai_kritis: str | float,
    nilai_p: float,
    keputusan: str,
    interpretasi: str,
) -> dict[str, Any]:
    """Membuat baris terstandar untuk ringkasan uji hipotesis."""
    kritis_fmt = (
        round(float(nilai_kritis), 4)
        if isinstance(nilai_kritis, (int, float, np.floating, np.integer))
        else nilai_kritis
    )
    return {
        "Objek/Uji": objek,
        "H0": h0,
        "H1": h1,
        "Statistik Uji": round(float(stat_uji), 4),
        "Nilai Kritis": kritis_fmt,
        "Nilai p": round(float(nilai_p), 4),
        "Keputusan": keputusan,
        "Interpretasi": interpretasi,
    }


def round_df(df: pd.DataFrame, decimals: int = 4) -> pd.DataFrame:
    """Membulatkan kolom numerik pada DataFrame tanpa mengubah kolom integer."""
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_float_dtype(out[col]):
            out[col] = out[col].round(decimals)
    return out


def print_section(title: str) -> None:
    """Mencetak pembatas bagian ke console."""
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def print_table(subtitle: str, df: pd.DataFrame) -> None:
    """Mencetak subjudul dan isi DataFrame ke console."""
    print(f"\n--- {subtitle} ---")
    print(round_df(df).to_string(index=False))


def load_and_prepare_data() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Tahap 0: Membaca dataset, memvalidasi, menambah fase & rentang suhu, serta cek z-score."""
    df = pd.read_csv(DATA_PATH, skiprows=3, thousands=",")
    if len(df) != 120:
        raise ValueError(f"Jumlah baris harus 120, ditemukan {len(df)}.")

    for nama, col_r, col_err_csv, col_e, _ in RANGKAIAN_META:
        df[col_e] = df[col_r] - df[COL_STD]
        max_diff = np.max(np.abs(df[col_e] - df[col_err_csv]))
        if max_diff >= 1e-9:
            raise ValueError(
                f"Selisih error terhitung vs CSV pada {nama} sebesar {max_diff} (>= 1e-9)."
            )

    df["fase"] = np.where(df[COL_WAKTU] <= TRANSIEN_MAX_T, "transien", "tunak")
    df_tunak = df[df["fase"] == "tunak"].copy()
    median_std_tunak = float(df_tunak[COL_STD].median())
    df_tunak["rentang_suhu"] = np.where(
        df_tunak[COL_STD] <= median_std_tunak, "rendah", "tinggi"
    )
    df["rentang_suhu"] = "-"
    df.loc[df["fase"] == "tunak", "rentang_suhu"] = df_tunak["rentang_suhu"]

    # z dihitung dengan dua basis: data penuh (s ikut membesar oleh titik transien) dan data tunak saja.
    outlier_rows = []
    for basis, df_basis in (("Penuh n=120", df), ("Tunak n=115", df_tunak)):
        for nama, _, _, col_e, _ in RANGKAIAN_META:
            s = df[col_e]
            z = (s - df_basis[col_e].mean()) / df_basis[col_e].std(ddof=1)
            mask = z.abs() > 3.0
            for idx in df.index[mask]:
                outlier_rows.append(
                    {
                        "Basis Mean/SD": basis,
                        "Waktu (s)": int(df.loc[idx, COL_WAKTU]),
                        "Rangkaian": nama,
                        "Error (°C)": round(float(df.loc[idx, col_e]), 4),
                        "Skor-z": round(float(z.loc[idx]), 4),
                        "Fase": df.loc[idx, "fase"],
                    }
                )
    df_outliers = pd.DataFrame(outlier_rows)
    if not df_outliers.empty:
        df_outliers = df_outliers.sort_values(["Basis Mean/SD", "Rangkaian", "Waktu (s)"]).reset_index(drop=True)

    df_ringkas_prep = pd.DataFrame(
        [
            {
                "Keterangan": "Total Observasi (Penuh)",
                "Nilai": len(df),
                "Detail": f"Waktu {int(df[COL_WAKTU].min())}–{int(df[COL_WAKTU].max())} s",
            },
            {
                "Keterangan": "Fase Transien",
                "Nilai": int((df["fase"] == "transien").sum()),
                "Detail": f"Waktu <= {TRANSIEN_MAX_T} s",
            },
            {
                "Keterangan": "Fase Tunak (Utama)",
                "Nilai": len(df_tunak),
                "Detail": f"Waktu > {TRANSIEN_MAX_T} s",
            },
            {
                "Keterangan": "Median Suhu Standar Tunak (°C)",
                "Nilai": round(median_std_tunak, 4),
                "Detail": "Batas pemisah rendah (<= median) vs tinggi (> median)",
            },
            {
                "Keterangan": "Rentang Suhu Rendah (Tunak)",
                "Nilai": int((df_tunak["rentang_suhu"] == "rendah").sum()),
                "Detail": f"Suhu standar <= {median_std_tunak:.4f} °C",
            },
            {
                "Keterangan": "Rentang Suhu Tinggi (Tunak)",
                "Nilai": int((df_tunak["rentang_suhu"] == "tinggi").sum()),
                "Detail": f"Suhu standar > {median_std_tunak:.4f} °C",
            },
        ]
    )

    info = {
        "median_std_tunak": median_std_tunak,
        "df_ringkas_prep": df_ringkas_prep,
        "df_outliers": df_outliers,
    }
    return df, df_tunak, info


def compute_descriptive(df_subset: pd.DataFrame) -> pd.DataFrame:
    """Menghitung metrik statistik deskriptif per rangkaian."""
    rows = []
    for nama, _, _, col_e, _ in RANGKAIAN_META:
        s = df_subset[col_e]
        rmse = float(np.sqrt(np.mean(s**2)))
        r1 = float(s.autocorr(lag=1))
        q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
        rows.append(
            {
                "Rangkaian": nama,
                "n": int(len(s)),
                "Mean Error (°C)": float(s.mean()),
                "Median Error (°C)": float(s.median()),
                "Q1 (°C)": q1,
                "Q3 (°C)": q3,
                "IQR (°C)": q3 - q1,
                "Simpangan Baku (°C)": float(s.std(ddof=1)),
                "Min (°C)": float(s.min()),
                "Maks (°C)": float(s.max()),
                "|e| Maks (°C)": float(s.abs().max()),
                "RMSE (°C)": rmse,
                "RMSE (% rentang 100 °C)": (rmse / RENTANG_SKALA) * 100.0,
                "Porsi Bias ē²/RMSE² (%)": float(s.mean() ** 2 / rmse**2 * 100.0),
                "Autokorelasi Lag-1": r1,
            }
        )
    return pd.DataFrame(rows)


def tahap_1_deskriptif(df_tunak: pd.DataFrame, df_penuh: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Tahap 1: Statistik deskriptif (tunak n=115 & penuh n=120) dan matriks korelasi."""
    df_desc_tunak = compute_descriptive(df_tunak)
    df_desc_penuh = compute_descriptive(df_penuh)

    err_cols = [m[3] for m in RANGKAIAN_META]
    corr_raw = df_tunak[err_cols].corr()
    names = [m[0] for m in RANGKAIAN_META]
    corr_raw.index = names
    corr_raw.columns = names
    df_corr = corr_raw.reset_index().rename(columns={"index": "Rangkaian"})

    return {
        "df_desc_tunak": df_desc_tunak,
        "df_desc_penuh": df_desc_penuh,
        "df_corr": df_corr,
    }


def tahap_2_normalitas(df_tunak: pd.DataFrame) -> dict[str, Any]:
    """Tahap 2: Uji normalitas chi-square goodness of fit (k=8 kelas berpeluang sama)."""
    n = len(df_tunak)
    expected = n / K_KELAS
    df_dof = K_KELAS - 1 - 2  # 2 parameter (mean, std) diestimasi dari data
    chi2_crit = float(stats.chi2.isf(ALPHA, df=df_dof))

    kelas_rows = []
    uji_rows = []
    normal_status: dict[str, dict[str, Any]] = {}

    probs = np.linspace(0.0, 1.0, K_KELAS + 1)
    for nama, _, _, col_e, _ in RANGKAIAN_META:
        s = df_tunak[col_e].to_numpy()
        mean_val = float(np.mean(s))
        std_val = float(np.std(s, ddof=1))

        bounds = np.empty(K_KELAS + 1, dtype=float)
        bounds[0] = -np.inf
        bounds[-1] = np.inf
        bounds[1:-1] = stats.norm.ppf(probs[1:-1], loc=mean_val, scale=std_val)

        obs, _ = np.histogram(s, bins=bounds)
        if int(np.sum(obs)) != n:
            raise AssertionError(f"Jumlah O_i ({np.sum(obs)}) != {n} untuk {nama}.")

        chi2_terms = ((obs - expected) ** 2) / expected
        chi2_stat = float(np.sum(chi2_terms))
        p_val = float(stats.chi2.sf(chi2_stat, df=df_dof))
        tolak = p_val < ALPHA
        keputusan = "Tolak H0" if tolak else "Terima H0"
        interpretasi = (
            f"Pada α={ALPHA}, error {nama} tidak berdistribusi normal (χ²={chi2_stat:.4f}, p={p_val:.4f})."
            if tolak
            else f"Pada α={ALPHA}, tidak ada cukup bukti menolak distribusi normal untuk error {nama} (χ²={chi2_stat:.4f}, p={p_val:.4f})."
        )

        for i in range(K_KELAS):
            b_bawah = "-inf" if np.isneginf(bounds[i]) else f"{bounds[i]:.4f}"
            b_atas = "+inf" if np.isposinf(bounds[i + 1]) else f"{bounds[i + 1]:.4f}"
            kelas_rows.append(
                {
                    "Rangkaian": nama,
                    "Kelas (1..8)": i + 1,
                    "Batas Bawah (°C)": b_bawah,
                    "Batas Atas (°C)": b_atas,
                    "Frekuensi Teramati (O_i)": int(obs[i]),
                    "Frekuensi Ekspektasi (E_i)": expected,
                    "Kontribusi Chi2 ((O_i - E_i)^2 / E_i)": float(chi2_terms[i]),
                }
            )
        kontribusi = sum(r["Kontribusi Chi2 ((O_i - E_i)^2 / E_i)"] for r in kelas_rows[-K_KELAS:])
        assert abs(kontribusi - chi2_stat) < 1e-10, f"Jumlah kontribusi χ² {nama} != statistik uji"

        uji_rows.append(
            format_uji_hipotesis(
                objek=f"{nama} (ν={df_dof})",
                h0="Data error berdistribusi Normal",
                h1="Data error tidak berdistribusi Normal",
                stat_uji=chi2_stat,
                nilai_kritis=chi2_crit,
                nilai_p=p_val,
                keputusan=keputusan,
                interpretasi=interpretasi,
            )
        )
        normal_status[nama] = {
            "chi2_stat": chi2_stat,
            "p_val": p_val,
            "keputusan": keputusan,
            "normal": not tolak,
        }

    df_catatan = pd.DataFrame(
        [
            {
                "Catatan Metodologis": (
                    f"Rumus dasar derajat kebebasan uji χ² adalah ν = k - 1 (= {K_KELAS - 1}) "
                    "apabila parameter distribusi diketahui sebelumnya. Karena μ (rata-rata) dan "
                    f"σ (simpangan baku) diestimasi dari data sampel (p = 2 parameter), maka "
                    f"ν = k - 1 - 2 = {K_KELAS} - 1 - 2 = {df_dof}, dengan E_i = {n}/{K_KELAS} = {expected:.3f} >= 5."
                )
            }
        ]
    )

    return {
        "df_kelas": pd.DataFrame(kelas_rows),
        "df_uji": pd.DataFrame(uji_rows),
        "df_catatan": df_catatan,
        "status": normal_status,
    }


def tahap_3_akurasi(df_tunak: pd.DataFrame) -> dict[str, Any]:
    """Tahap 3: CI 95% bias dan uji t berpasangan (manual + verifikasi scipy.stats.ttest_rel)."""
    n = len(df_tunak)
    df_dof = n - 1
    t_crit = float(stats.t.isf(ALPHA / 2.0, df=df_dof))

    ci_rows = []
    uji_rows = []
    akurasi_status: dict[str, dict[str, Any]] = {}

    for nama, col_r, _, col_e, _ in RANGKAIAN_META:
        d = df_tunak[col_e].to_numpy()
        d_bar = float(np.mean(d))
        s_d = float(np.std(d, ddof=1))
        se = s_d / np.sqrt(n)
        margin = t_crit * se
        ci_low = d_bar - margin
        ci_high = d_bar + margin

        t_stat = d_bar / se
        p_val = float(2.0 * stats.t.sf(abs(t_stat), df=df_dof))

        res_scipy = stats.ttest_rel(df_tunak[col_r], df_tunak[COL_STD])
        diff_t = abs(t_stat - float(res_scipy.statistic))
        diff_p = abs(p_val - float(res_scipy.pvalue))
        if diff_t >= 1e-10 or diff_p >= 1e-10:
            raise AssertionError(
                f"Verifikasi ttest_rel gagal pada {nama}: diff_t={diff_t}, diff_p={diff_p}"
            )

        tolak = p_val < ALPHA
        keputusan = "Tolak H0" if tolak else "Terima H0"
        interpretasi = (
            f"Pada α={ALPHA}, terdapat bias sistematis yang signifikan pada {nama} terhadap standar (rata-rata error {d_bar:.4f} °C)."
            if tolak
            else f"Pada α={ALPHA}, tidak terdapat bukti bias sistematis signifikan pada {nama} terhadap standar (rata-rata error {d_bar:.4f} °C)."
        )

        ci_rows.append(
            {
                "Rangkaian": nama,
                "n": n,
                "Mean Bias (°C)": d_bar,
                "SE (°C)": se,
                "Margin Error 95% (°C)": margin,
                "CI 95% Bawah (°C)": ci_low,
                "CI 95% Atas (°C)": ci_high,
                "t hitung": t_stat,
                "Nilai p": p_val,
                "Selisih Verifikasi t (ttest_rel)": diff_t,
                "Selisih Verifikasi p (ttest_rel)": diff_p,
            }
        )
        uji_rows.append(
            format_uji_hipotesis(
                objek=f"{nama} (df={df_dof})",
                h0="μ_D = 0 (tidak ada bias)",
                h1="μ_D != 0 (terdapat bias)",
                stat_uji=t_stat,
                nilai_kritis=f"±{t_crit:.4f}",
                nilai_p=p_val,
                keputusan=keputusan,
                interpretasi=interpretasi,
            )
        )
        akurasi_status[nama] = {
            "mean": d_bar,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "margin": margin,
            "t_stat": t_stat,
            "p_val": p_val,
            "keputusan": keputusan,
            "berbias": tolak,
        }

    df_sub, df_sub_rentang = uji_t_subsampel(df_tunak)
    return {
        "df_ci": pd.DataFrame(ci_rows),
        "df_uji": pd.DataFrame(uji_rows),
        "df_subsampel": df_sub,
        "df_subsampel_rentang": df_sub_rentang,
        "status": akurasi_status,
    }


def uji_t_subsampel(df_tunak: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Uji t berpasangan ulang pada subsampel 1 data tiap 50 s (setiap data ke-5).

    Data berurutan waktu saling berkorelasi (autokorelasi), sehingga uji t pada n = 115 cenderung
    memberi p terlalu kecil. Dengan mengambil data yang berjarak 50 s, korelasi antar-data melemah.
    Titik awal utama adalah data tunak pertama (t = 50 s); kelima titik awal lain dilaporkan untuk
    menunjukkan seberapa stabil hasilnya.
    """
    rows = []
    for awal in range(LANGKAH_SUBSAMPEL):
        sub = df_tunak.iloc[awal::LANGKAH_SUBSAMPEL]
        n_sub = len(sub)
        t_crit = float(stats.t.isf(ALPHA / 2.0, df=n_sub - 1))
        for nama, col_r, _, col_e, _ in RANGKAIAN_META:
            d = sub[col_e].to_numpy()
            d_bar = float(np.mean(d))
            se = float(np.std(d, ddof=1)) / np.sqrt(n_sub)
            t_stat = d_bar / se
            p_val = float(2.0 * stats.t.sf(abs(t_stat), df=n_sub - 1))
            res_scipy = stats.ttest_rel(sub[col_r], sub[COL_STD])
            if abs(t_stat - float(res_scipy.statistic)) >= 1e-10 or abs(p_val - float(res_scipy.pvalue)) >= 1e-10:
                raise AssertionError(f"Verifikasi ttest_rel subsampel gagal pada {nama}, awal={awal}")
            rows.append(
                {
                    "Titik Awal": f"t = {int(sub[COL_WAKTU].iloc[0])} s" + (" (utama)" if awal == 0 else ""),
                    "Rangkaian": nama,
                    "n": n_sub,
                    "Mean Bias (°C)": d_bar,
                    "SE (°C)": se,
                    "CI 95% Bawah (°C)": d_bar - t_crit * se,
                    "CI 95% Atas (°C)": d_bar + t_crit * se,
                    "t hitung": t_stat,
                    "t kritis (±)": t_crit,
                    "Nilai p": p_val,
                    "Keputusan": "Tolak H0" if p_val < ALPHA else "Terima H0",
                }
            )
    df_sub = pd.DataFrame(rows)
    rentang_rows = []
    for nama, *_ in RANGKAIAN_META:
        p_all = df_sub.loc[df_sub["Rangkaian"] == nama, "Nilai p"]
        p_utama = float(p_all.iloc[0])
        rentang_rows.append(
            {
                "Rangkaian": nama,
                "Nilai p (titik awal utama)": p_utama,
                "Nilai p Terkecil (5 titik awal)": float(p_all.min()),
                "Nilai p Terbesar (5 titik awal)": float(p_all.max()),
                "Kesimpulan": (
                    "Bias signifikan pada semua titik awal" if (p_all < ALPHA).all()
                    else "Bias tidak signifikan pada semua titik awal" if (p_all >= ALPHA).all()
                    else "Hasil bergantung pada titik awal"
                ),
            }
        )
    return df_sub, pd.DataFrame(rentang_rows)


def rmse_vs_batas(df_tunak: pd.DataFrame) -> pd.DataFrame:
    """Membandingkan RMSE titik (dalam % rentang skala 100 °C) langsung dengan batas 5%."""
    batas_rmse = SIGMA0 / RENTANG_SKALA * 100.0
    rows = []
    for nama, _, _, col_e, _ in RANGKAIAN_META:
        e = df_tunak[col_e].to_numpy()
        rmse_c = float(np.sqrt(np.mean(e**2)))
        rmse_pct = rmse_c / RENTANG_SKALA * 100.0
        rows.append(
            {
                "Rangkaian": nama,
                "n": int(len(e)),
                "RMSE (°C)": rmse_c,
                "RMSE (% rentang 100 °C)": rmse_pct,
                "Batas (%)": batas_rmse,
                "Kesimpulan RMSE <= 5%": (
                    f"Memenuhi ({rmse_pct:.2f}% <= {batas_rmse:g}%)" if rmse_pct <= batas_rmse
                    else f"Tidak memenuhi ({rmse_pct:.2f}% > {batas_rmse:g}%)"
                ),
            }
        )
    return pd.DataFrame(rows)


N_BOOT = 10_000
SEED_BOOT = 42
PANJANG_BLOK = 5  # 5 data = 50 s, sama dengan jarak subsampel Tahap 3


def rmse_ketidakpastian(df_tunak: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """SK 95% RMSE (bootstrap biasa & moving block bootstrap) dan uji t satu sampel e² vs MSE0 = 25 °C²."""
    mse0 = SIGMA0**2
    batas_pct = SIGMA0 / RENTANG_SKALA * 100.0
    ke_pct = 100.0 / RENTANG_SKALA  # °C -> % rentang skala
    boot_rows, t_rows = [], []
    for nama, _, _, col_e, _ in RANGKAIAN_META:
        e2 = df_tunak[col_e].to_numpy() ** 2
        n = len(e2)
        rmse = float(np.sqrt(e2.mean()))

        rng = np.random.default_rng(SEED_BOOT)
        idx = rng.integers(0, n, size=(N_BOOT, n))
        rmse_iid = np.sqrt(e2[idx].mean(axis=1))

        # Moving block bootstrap: blok tumpang tindih sepanjang L, disambung lalu dipotong ke n data.
        rng = np.random.default_rng(SEED_BOOT)
        n_blok = -(-n // PANJANG_BLOK)
        awal = rng.integers(0, n - PANJANG_BLOK + 1, size=(N_BOOT, n_blok))
        idx_mbb = (awal[:, :, None] + np.arange(PANJANG_BLOK)).reshape(N_BOOT, -1)[:, :n]
        rmse_mbb = np.sqrt(e2[idx_mbb].mean(axis=1))

        for metode, sampel in (("Bootstrap standar", rmse_iid), (f"Moving block bootstrap (L={PANJANG_BLOK})", rmse_mbb)):
            lo, hi = (float(v) * ke_pct for v in np.percentile(sampel, [2.5, 97.5]))
            boot_rows.append(
                {
                    "Rangkaian": nama,
                    "Metode": metode,
                    "Jumlah Resampling": N_BOOT,
                    "RMSE (%)": rmse * ke_pct,
                    "SK 95% Bawah (%)": lo,
                    "SK 95% Atas (%)": hi,
                    "Batas 5% di dalam SK": "Ya" if lo <= batas_pct <= hi else "Tidak",
                }
            )

        m, s = float(e2.mean()), float(e2.std(ddof=1))
        se = s / np.sqrt(n)
        t_stat = (m - mse0) / se
        p_dua = float(2.0 * stats.t.sf(abs(t_stat), df=n - 1))
        p_kiri = float(stats.t.cdf(t_stat, df=n - 1))
        res = stats.ttest_1samp(e2, mse0)
        assert abs(t_stat - res.statistic) < 1e-10 and abs(p_dua - res.pvalue) < 1e-10, f"ttest_1samp e² {nama}"
        t_crit = float(stats.t.isf(ALPHA / 2.0, df=n - 1))
        ci_lo, ci_hi = m - t_crit * se, m + t_crit * se
        rmse_lo = float(np.sqrt(max(ci_lo, 0.0))) * ke_pct
        rmse_hi = float(np.sqrt(ci_hi)) * ke_pct
        t_rows.append(
            {
                "Rangkaian": nama,
                "n": n,
                "Rata-rata e² (°C²)": m,
                "s e² (°C²)": s,
                "SE e² (°C²)": se,
                "MSE0 (°C²)": mse0,
                "t hitung": t_stat,
                "db": n - 1,
                "p dua sisi (H0: μ=25)": p_dua,
                "p satu sisi kiri (H1: μ<25)": p_kiri,
                "SK 95% e² Bawah (°C²)": ci_lo,
                "SK 95% e² Atas (°C²)": ci_hi,
                "SK 95% RMSE Bawah (%)": rmse_lo,
                "SK 95% RMSE Atas (%)": rmse_hi,
                "Batas 5% di dalam SK": "Ya" if rmse_lo <= batas_pct <= rmse_hi else "Tidak",
                "Keputusan Satu Sisi": "Tolak H0 (RMSE < 5%)" if p_kiri < ALPHA else "Terima H0 (belum terbukti < 5%)",
            }
        )
    return pd.DataFrame(boot_rows), pd.DataFrame(t_rows)


def tahap_4_presisi(df_tunak: pd.DataFrame) -> dict[str, Any]:
    """Tahap 4: CI 95% variansi & SD, uji chi-square satu sisi σ², dan uji F dua sisi."""
    n = len(df_tunak)
    df_dof = n - 1
    chi2_upper_ci = float(stats.chi2.isf(ALPHA / 2.0, df=df_dof))
    chi2_lower_ci = float(stats.chi2.ppf(ALPHA / 2.0, df=df_dof))
    # Uji sisi kiri: H1 σ < σ0 adalah klaim "presisi memenuhi spesifikasi", jadi ini yang harus dibuktikan.
    chi2_crit_one = float(stats.chi2.ppf(ALPHA, df=df_dof))

    ci_rows = []
    uji_chi2_rows = []
    presisi_status: dict[str, dict[str, Any]] = {}
    vars_dict: dict[str, float] = {}

    for nama, _, _, col_e, _ in RANGKAIAN_META:
        s = df_tunak[col_e].to_numpy()
        s2 = float(np.var(s, ddof=1))
        sd = float(np.sqrt(s2))
        vars_dict[nama] = s2

        var_low = (df_dof * s2) / chi2_upper_ci
        var_high = (df_dof * s2) / chi2_lower_ci
        sd_low = float(np.sqrt(var_low))
        sd_high = float(np.sqrt(var_high))

        chi2_stat = (df_dof * s2) / (SIGMA0**2)
        p_val = float(stats.chi2.cdf(chi2_stat, df=df_dof))
        tolak = p_val < ALPHA
        keputusan = "Tolak H0" if tolak else "Terima H0"
        interpretasi = (
            f"Pada α={ALPHA}, terbukti σ error {nama} (s={sd:.4f} °C) lebih kecil dari batas σ0={SIGMA0:.1f} °C."
            if tolak
            else f"Pada α={ALPHA}, belum terbukti σ error {nama} (s={sd:.4f} °C) lebih kecil dari batas σ0={SIGMA0:.1f} °C."
        )

        ci_rows.append(
            {
                "Rangkaian": nama,
                "n": n,
                "Variansi s² (°C²)": s2,
                "CI 95% σ² Bawah": var_low,
                "CI 95% σ² Atas": var_high,
                "Simpangan Baku s (°C)": sd,
                "CI 95% σ Bawah": sd_low,
                "CI 95% σ Atas": sd_high,
            }
        )
        uji_chi2_rows.append(
            format_uji_hipotesis(
                objek=f"{nama} (df={df_dof})",
                h0=f"σ² >= {SIGMA0**2:.1f}",
                h1=f"σ² < {SIGMA0**2:.1f}",
                stat_uji=chi2_stat,
                nilai_kritis=chi2_crit_one,
                nilai_p=p_val,
                keputusan=keputusan,
                interpretasi=interpretasi,
            )
        )
        presisi_status[nama] = {
            "var": s2,
            "sd": sd,
            "sd_low": sd_low,
            "sd_high": sd_high,
            "chi2_stat": chi2_stat,
            "p_val": p_val,
            "keputusan": keputusan,
            "presisi_ok": tolak,
        }

    # Uji F dua sisi antar-pasangan
    f_crit_low = float(stats.f.ppf(ALPHA / 2.0, df_dof, df_dof))
    f_crit_high = float(stats.f.isf(ALPHA / 2.0, df_dof, df_dof))
    pasangan = [
        ("Rangkaian I", "Rangkaian II", "I–II"),
        ("Rangkaian I", "Rangkaian III", "I–III"),
        ("Rangkaian II", "Rangkaian III", "II–III"),
    ]
    uji_f_rows = []
    rasio_rows = []
    f_ringkas_per_rangkaian: dict[str, list[str]] = {m[0]: [] for m in RANGKAIAN_META}
    short_label = {"Rangkaian I": "I", "Rangkaian II": "II", "Rangkaian III": "III"}
    for r_a, r_b, label in pasangan:
        f_stat = vars_dict[r_a] / vars_dict[r_b]
        p_two = float(2.0 * min(stats.f.cdf(f_stat, df_dof, df_dof), stats.f.sf(f_stat, df_dof, df_dof)))
        p_two = min(p_two, 1.0)
        tolak = p_two < ALPHA
        keputusan = "Tolak H0" if tolak else "Terima H0"
        interpretasi = (
            f"Secara indikatif pada α={ALPHA}, variansi error {r_a} dan {r_b} berbeda signifikan (F={f_stat:.4f})."
            if tolak
            else f"Secara indikatif pada α={ALPHA}, tidak ada perbedaan variansi error signifikan antara {r_a} dan {r_b} (F={f_stat:.4f})."
        )
        uji_f_rows.append(
            format_uji_hipotesis(
                objek=f"Pasangan {label} (df1={df_dof}, df2={df_dof})",
                h0="σ_a² = σ_b²",
                h1="σ_a² != σ_b²",
                stat_uji=f_stat,
                nilai_kritis=f"[{f_crit_low:.4f}, {f_crit_high:.4f}]",
                nilai_p=p_two,
                keputusan=keputusan,
                interpretasi=interpretasi,
            )
        )
        f_ringkas_per_rangkaian[r_a].append(f"{keputusan} vs {short_label[r_b]} (p={p_two:.4f})")
        f_ringkas_per_rangkaian[r_b].append(f"{keputusan} vs {short_label[r_a]} (p={p_two:.4f})")
        # f_crit_high = F_0,025 (ekor kanan), f_crit_low = F_0,975
        rasio_lo, rasio_hi = f_stat / f_crit_high, f_stat / f_crit_low
        rasio_rows.append(
            {
                "Pasangan": f"{short_label[r_a]} / {short_label[r_b]}",
                "s1² (°C²)": vars_dict[r_a],
                "s2² (°C²)": vars_dict[r_b],
                "s1²/s2²": f_stat,
                "F_0,025 (114,114)": f_crit_high,
                "F_0,975 (114,114)": f_crit_low,
                "SK 95% σ1²/σ2² Bawah": rasio_lo,
                "SK 95% σ1²/σ2² Atas": rasio_hi,
                "SK 95% σ1/σ2 Bawah": float(np.sqrt(rasio_lo)),
                "SK 95% σ1/σ2 Atas": float(np.sqrt(rasio_hi)),
                "Memuat 1": "Ya" if rasio_lo <= 1.0 <= rasio_hi else "Tidak",
            }
        )

    f_status_summary = {k: "; ".join(v) for k, v in f_ringkas_per_rangkaian.items()}
    df_rmse_boot, df_rmse_t = rmse_ketidakpastian(df_tunak)

    df_catatan = pd.DataFrame(
        [
            {
                "Catatan Metodologis": (
                    "Uji F dua sisi mengasumsikan kedua sampel saling independen. "
                    "Karena data error Rangkaian I, II, dan III diukur berpasangan pada titik waktu "
                    "dan suhu standar yang sama (sehingga berpotensi berkorelasi), hasil uji F di atas "
                    "bersifat indikatif."
                )
            }
        ]
    )

    return {
        "df_ci": pd.DataFrame(ci_rows),
        "df_uji_chi2": pd.DataFrame(uji_chi2_rows),
        "df_uji_f": pd.DataFrame(uji_f_rows),
        "df_catatan": df_catatan,
        "status": presisi_status,
        "f_summary": f_status_summary,
        "df_rmse": rmse_vs_batas(df_tunak),
        "df_ci_rasio": pd.DataFrame(rasio_rows),
        "df_rmse_boot": df_rmse_boot,
        "df_rmse_t": df_rmse_t,
    }


def tahap_5_anova(df_tunak: pd.DataFrame) -> dict[str, Any]:
    """Tahap 5: ANOVA dua jalur tanpa pengulangan + verifikasi statsmodels + Tukey HSD manual."""
    err_cols = [m[3] for m in RANGKAIAN_META]
    names = [m[0] for m in RANGKAIAN_META]
    mat = df_tunak[err_cols].to_numpy()  # shape (b, a) = (115, 3)
    b, a = mat.shape
    grand_mean = float(np.mean(mat))

    ss_total = float(np.sum((mat - grand_mean) ** 2))
    mean_a = np.mean(mat, axis=0)
    mean_b = np.mean(mat, axis=1)
    ss_a = float(b * np.sum((mean_a - grand_mean) ** 2))
    ss_b = float(a * np.sum((mean_b - grand_mean) ** 2))
    ss_err = float(ss_total - ss_a - ss_b)

    df_a = a - 1
    df_b = b - 1
    df_err = (a - 1) * (b - 1)
    df_total = a * b - 1

    ms_a = ss_a / df_a
    ms_b = ss_b / df_b
    ms_err = ss_err / df_err

    f_a = ms_a / ms_err
    f_b = ms_b / ms_err
    f_crit_a = float(stats.f.isf(ALPHA, df_a, df_err))
    f_crit_b = float(stats.f.isf(ALPHA, df_b, df_err))
    p_a = float(stats.f.sf(f_a, df_a, df_err))
    p_b = float(stats.f.sf(f_b, df_b, df_err))

    # Verifikasi statsmodels
    df_long = df_tunak[[COL_WAKTU] + err_cols].melt(
        id_vars=[COL_WAKTU],
        value_vars=err_cols,
        var_name="rangkaian",
        value_name="e",
    )
    df_long = df_long.rename(columns={COL_WAKTU: "waktu"})
    model = ols("e ~ C(rangkaian) + C(waktu)", data=df_long).fit()
    aov_sm = anova_lm(model, typ=2)

    checks = [
        abs(ss_a - float(aov_sm.loc["C(rangkaian)", "sum_sq"])),
        abs(ss_b - float(aov_sm.loc["C(waktu)", "sum_sq"])),
        abs(ss_err - float(aov_sm.loc["Residual", "sum_sq"])),
        abs(f_a - float(aov_sm.loc["C(rangkaian)", "F"])),
        abs(f_b - float(aov_sm.loc["C(waktu)", "F"])),
        abs(p_a - float(aov_sm.loc["C(rangkaian)", "PR(>F)"])),
        abs(p_b - float(aov_sm.loc["C(waktu)", "PR(>F)"])),
    ]
    max_diff_sm = max(checks)
    if max_diff_sm >= 1e-8:
        raise AssertionError(f"Verifikasi statsmodels ANOVA gagal: max_diff={max_diff_sm}")

    df_anova = pd.DataFrame(
        [
            {
                "Sumber Variasi": "Rangkaian (Faktor A)",
                "SS": ss_a,
                "df": df_a,
                "MS": ms_a,
                "F": f_a,
                "F_kritis": f_crit_a,
                "Nilai p": p_a,
                "Keputusan": "Tolak H0" if p_a < ALPHA else "Terima H0",
            },
            {
                "Sumber Variasi": "Waktu / Blok (Faktor B)",
                "SS": ss_b,
                "df": df_b,
                "MS": ms_b,
                "F": f_b,
                "F_kritis": f_crit_b,
                "Nilai p": p_b,
                "Keputusan": "Tolak H0" if p_b < ALPHA else "Terima H0",
            },
            {
                "Sumber Variasi": "Galat (Error)",
                "SS": ss_err,
                "df": df_err,
                "MS": ms_err,
                "F": np.nan,
                "F_kritis": np.nan,
                "Nilai p": np.nan,
                "Keputusan": "-",
            },
            {
                "Sumber Variasi": "Total",
                "SS": ss_total,
                "df": df_total,
                "MS": np.nan,
                "F": np.nan,
                "F_kritis": np.nan,
                "Nilai p": np.nan,
                "Keputusan": f"Max diff statsmodels: {max_diff_sm:.2e}",
            },
        ]
    )

    tolak_a = p_a < ALPHA
    tolak_b = p_b < ALPHA
    uji_rows = [
        format_uji_hipotesis(
            objek="Faktor A: Rangkaian",
            h0="μ_I = μ_II = μ_III (mean error semua rangkaian sama)",
            h1="Minimal ada satu pasang mean error rangkaian berbeda",
            stat_uji=f_a,
            nilai_kritis=f_crit_a,
            nilai_p=p_a,
            keputusan="Tolak H0" if tolak_a else "Terima H0",
            interpretasi=(
                f"Pada α={ALPHA}, terdapat perbedaan rata-rata error yang signifikan antar-rangkaian (F={f_a:.4f}, p={p_a:.4f})."
                if tolak_a
                else f"Pada α={ALPHA}, tidak terdapat perbedaan rata-rata error yang signifikan antar-rangkaian."
            ),
        ),
        format_uji_hipotesis(
            objek="Faktor B: Waktu (Blok)",
            h0="Tidak ada efek blok waktu terhadap error",
            h1="Ada efek blok waktu terhadap error",
            stat_uji=f_b,
            nilai_kritis=f_crit_b,
            nilai_p=p_b,
            keputusan="Tolak H0" if tolak_b else "Terima H0",
            interpretasi=(
                f"Pada α={ALPHA}, faktor blok waktu berpengaruh signifikan terhadap error sehingga pemblokan waktu efektif (F={f_b:.4f}, p={p_b:.4f})."
                if tolak_b
                else f"Pada α={ALPHA}, faktor blok waktu tidak berpengaruh signifikan terhadap error."
            ),
        ),
    ]

    tukey_rows = []
    tukey_uji_rows = []
    tukey_per_rangkaian: dict[str, list[str]] = {n: [] for n in names}
    romawi = ["I", "II", "III"]
    if tolak_a:
        q_crit = float(stats.studentized_range.isf(ALPHA, a, df_err))
        se_tukey = float(np.sqrt(ms_err / b))
        hsd = q_crit * se_tukey
        pairs = [(0, 1), (0, 2), (1, 2)]
        for i, j in pairs:
            diff = float(mean_a[i] - mean_a[j])
            q_stat = abs(diff) / se_tukey
            p_tukey = float(stats.studentized_range.sf(q_stat, a, df_err))
            sig = abs(diff) > hsd
            keputusan_pair = "Tolak H0" if sig else "Terima H0"
            interpretasi_pair = (
                f"Pada α={ALPHA}, rata-rata error {names[i]} dan {names[j]} berbeda signifikan (selisih={diff:.4f} °C, q={q_stat:.4f}, p={p_tukey:.4f})."
                if sig
                else f"Pada α={ALPHA}, rata-rata error {names[i]} dan {names[j]} tidak berbeda signifikan (selisih={diff:.4f} °C, q={q_stat:.4f}, p={p_tukey:.4f})."
            )
            tukey_rows.append(
                {
                    "Pasangan": f"{names[i]} - {names[j]}",
                    "Selisih Mean (°C)": diff,
                    "|Selisih| (°C)": abs(diff),
                    "q_hitung": q_stat,
                    "q_kritis": q_crit,
                    "HSD (°C)": hsd,
                    "CI 95% Bawah": diff - hsd,
                    "CI 95% Atas": diff + hsd,
                    "Nilai p": p_tukey,
                    "Keputusan": f"Signifikan ({keputusan_pair})" if sig else f"Tidak Signifikan ({keputusan_pair})",
                }
            )
            tukey_uji_rows.append(
                format_uji_hipotesis(
                    objek=f"{names[i]} - {names[j]} (df_err={df_err})",
                    h0=f"μ_{romawi[i]} = μ_{romawi[j]}",
                    h1=f"μ_{romawi[i]} != μ_{romawi[j]}",
                    stat_uji=q_stat,
                    nilai_kritis=f"q={q_crit:.4f} (HSD={hsd:.4f} °C)",
                    nilai_p=p_tukey,
                    keputusan=keputusan_pair,
                    interpretasi=interpretasi_pair,
                )
            )
            tukey_per_rangkaian[names[i]].append(f"{keputusan_pair} vs {romawi[j]}")
            tukey_per_rangkaian[names[j]].append(f"{keputusan_pair} vs {romawi[i]}")

    tukey_summary = {
        k: ("; ".join(v) if v else "Tidak dilakukan (ANOVA Terima H0)")
        for k, v in tukey_per_rangkaian.items()
    }

    # ANOVA pada e hanya menguji beda bias (rata-rata error bertanda). Akurasi dibandingkan lewat
    # |e| (besar error tanpa tanda) dan e² dengan ANOVA dua jalur yang sama (blok = waktu).
    akurasi_rows = []
    for label, fungsi in (("e (bias)", lambda x: x), ("|e|", np.abs), ("e²", np.square)):
        y = fungsi(mat)
        aov_y = anova_lm(ols("y ~ C(rangkaian) + C(waktu)", data=df_long.assign(y=fungsi(df_long["e"]))).fit(), typ=2)
        p_y = float(aov_y.loc["C(rangkaian)", "PR(>F)"])
        akurasi_rows.append(
            {
                "Metrik": label,
                **{f"Rata-rata {nm}": float(v) for nm, v in zip(names, y.mean(axis=0))},
                "F Rangkaian (ANOVA 2 jalur)": float(aov_y.loc["C(rangkaian)", "F"]),
                "F kritis": f_crit_a,
                "p ANOVA": p_y,
                "Keputusan": "Tolak H0" if p_y < ALPHA else "Terima H0",
            }
        )
    assert abs(akurasi_rows[0]["F Rangkaian (ANOVA 2 jalur)"] - f_a) < 1e-8, "ANOVA e tidak cocok dengan hitungan manual"

    def tabel_anova(y: np.ndarray) -> pd.DataFrame:
        """Tabel ANOVA dua jalur tanpa pengulangan (kolom = rangkaian, baris = blok waktu)."""
        gm = float(np.mean(y))
        sst = float(np.sum((y - gm) ** 2))
        ssa = float(b * np.sum((y.mean(axis=0) - gm) ** 2))
        ssb = float(a * np.sum((y.mean(axis=1) - gm) ** 2))
        sse = sst - ssa - ssb
        mse = sse / df_err
        baris = []
        for sumber, ss, db in (("Rangkaian (faktor A)", ssa, df_a), ("Waktu (blok)", ssb, df_b)):
            f = (ss / db) / mse
            p = float(stats.f.sf(f, db, df_err))
            baris.append(
                {
                    "Sumber Variasi": sumber, "SS": ss, "db": db, "MS": ss / db, "F": f,
                    "F_kritis (alpha=0.05)": float(stats.f.isf(ALPHA, db, df_err)), "p_value": p,
                    "Keputusan": "Tolak H0" if p < ALPHA else "Terima H0",
                }
            )
        baris.append({"Sumber Variasi": "Galat", "SS": sse, "db": df_err, "MS": mse, "Keputusan": "-"})
        baris.append({"Sumber Variasi": "Total", "SS": sst, "db": df_total, "Keputusan": "-"})
        return pd.DataFrame(baris)

    df_anova_abs = tabel_anova(np.abs(mat))
    df_anova_kuadrat = tabel_anova(np.square(mat))
    for tabel, baris_sm in ((df_anova_abs, akurasi_rows[1]), (df_anova_kuadrat, akurasi_rows[2])):
        assert abs(tabel.loc[0, "F"] - baris_sm["F Rangkaian (ANOVA 2 jalur)"]) < 1e-8, "ANOVA manual != statsmodels"
        assert abs(tabel.loc[0, "p_value"] - baris_sm["p ANOVA"]) < 1e-8, "ANOVA manual != statsmodels"

    # Tukey HSD pada |e|: MS_error dan df_error dari ANOVA dua jalur |e| (dihitung manual seperti pada e).
    abs_mat = np.abs(mat)
    gm_abs = float(np.mean(abs_mat))
    mean_abs_a = np.mean(abs_mat, axis=0)
    ss_tot_abs = float(np.sum((abs_mat - gm_abs) ** 2))
    ss_a_abs = float(b * np.sum((mean_abs_a - gm_abs) ** 2))
    ss_b_abs = float(a * np.sum((np.mean(abs_mat, axis=1) - gm_abs) ** 2))
    ms_err_abs = (ss_tot_abs - ss_a_abs - ss_b_abs) / df_err
    f_abs = (ss_a_abs / df_a) / ms_err_abs
    assert abs(f_abs - akurasi_rows[1]["F Rangkaian (ANOVA 2 jalur)"]) < 1e-8, "ANOVA |e| manual tidak cocok dengan statsmodels"
    tukey_abs_rows = []
    tukey_abs_per_rangkaian: dict[str, list[str]] = {n: [] for n in names}
    if akurasi_rows[1]["p ANOVA"] < ALPHA:
        q_crit = float(stats.studentized_range.isf(ALPHA, a, df_err))
        se_abs = float(np.sqrt(ms_err_abs / b))
        hsd_abs = q_crit * se_abs
        for i, j in [(0, 1), (0, 2), (1, 2)]:
            diff = float(mean_abs_a[i] - mean_abs_a[j])
            q_stat = abs(diff) / se_abs
            p_tukey = float(stats.studentized_range.sf(q_stat, a, df_err))
            sig = abs(diff) > hsd_abs
            keputusan_pair = "Tolak H0" if sig else "Terima H0"
            tukey_abs_rows.append(
                {
                    "Pasangan": f"{names[i]} - {names[j]}",
                    "Selisih Rata-rata |e| (°C)": diff,
                    "q_hitung": q_stat,
                    "q_kritis": q_crit,
                    "HSD (°C)": hsd_abs,
                    "CI 95% Bawah": diff - hsd_abs,
                    "CI 95% Atas": diff + hsd_abs,
                    "Nilai p": p_tukey,
                    "Keputusan": f"Signifikan ({keputusan_pair})" if sig else f"Tidak Signifikan ({keputusan_pair})",
                }
            )
            tukey_abs_per_rangkaian[names[i]].append(f"{keputusan_pair} vs {romawi[j]}")
            tukey_abs_per_rangkaian[names[j]].append(f"{keputusan_pair} vs {romawi[i]}")
    tukey_abs_summary = {
        k: ("; ".join(v) if v else "Tidak dilakukan (ANOVA |e| Terima H0)")
        for k, v in tukey_abs_per_rangkaian.items()
    }

    return {
        "df_anova": df_anova,
        "df_uji": pd.DataFrame(uji_rows),
        "df_tukey": pd.DataFrame(tukey_rows),
        "df_tukey_uji": pd.DataFrame(tukey_uji_rows),
        "tukey_summary": tukey_summary,
        "df_akurasi": pd.DataFrame(akurasi_rows),
        "df_anova_abs": df_anova_abs,
        "df_anova_kuadrat": df_anova_kuadrat,
        "df_tukey_abs": pd.DataFrame(tukey_abs_rows),
        "tukey_abs_summary": tukey_abs_summary,
        "tolak_rangkaian": tolak_a,
        "f_a": f_a,
        "p_a": p_a,
    }


def tahap_6_rentang_suhu(df_tunak: pd.DataFrame) -> dict[str, Any]:
    """Tahap 6: Uji t Welch dua sisi antara rentang suhu rendah vs tinggi per rangkaian."""
    desk_rows = []
    uji_rows = []
    welch_status: dict[str, dict[str, Any]] = {}

    for nama, _, _, col_e, _ in RANGKAIAN_META:
        g_low = df_tunak.loc[df_tunak["rentang_suhu"] == "rendah", col_e].to_numpy()
        g_high = df_tunak.loc[df_tunak["rentang_suhu"] == "tinggi", col_e].to_numpy()
        n1, n2 = len(g_low), len(g_high)
        m1, m2 = float(np.mean(g_low)), float(np.mean(g_high))
        v1, v2 = float(np.var(g_low, ddof=1)), float(np.var(g_high, ddof=1))

        se_sq = v1 / n1 + v2 / n2
        se = float(np.sqrt(se_sq))
        t_stat = (m1 - m2) / se
        df_welch = (se_sq**2) / (((v1 / n1) ** 2) / (n1 - 1) + ((v2 / n2) ** 2) / (n2 - 1))
        t_crit = float(stats.t.isf(ALPHA / 2.0, df=df_welch))
        p_val = float(2.0 * stats.t.sf(abs(t_stat), df=df_welch))

        res_scipy = stats.ttest_ind(g_low, g_high, equal_var=False)
        diff_t = abs(t_stat - float(res_scipy.statistic))
        diff_p = abs(p_val - float(res_scipy.pvalue))
        if diff_t >= 1e-10 or diff_p >= 1e-10:
            raise AssertionError(
                f"Verifikasi Welch ttest_ind gagal pada {nama}: diff_t={diff_t}, diff_p={diff_p}"
            )

        tolak = p_val < ALPHA
        keputusan = "Tolak H0" if tolak else "Terima H0"
        interpretasi = (
            f"Pada α={ALPHA}, rata-rata error {nama} berbeda signifikan antara suhu rendah ({m1:.4f} °C) dan tinggi ({m2:.4f} °C)."
            if tolak
            else f"Pada α={ALPHA}, tidak terdapat perbedaan signifikan error {nama} antara suhu rendah ({m1:.4f} °C) dan tinggi ({m2:.4f} °C)."
        )

        desk_rows.append(
            {
                "Rangkaian": nama,
                "n Rendah": n1,
                "Mean Rendah (°C)": m1,
                "SD Rendah (°C)": float(np.sqrt(v1)),
                "n Tinggi": n2,
                "Mean Tinggi (°C)": m2,
                "SD Tinggi (°C)": float(np.sqrt(v2)),
                "df Welch-Satterthwaite": df_welch,
                "Selisih Verifikasi t": diff_t,
                "Selisih Verifikasi p": diff_p,
                "s_rendah (°C)": float(np.sqrt(v1)),
                "s_tinggi (°C)": float(np.sqrt(v2)),
                "var_rendah": v1,
                "var_tinggi": v2,
                "rasio_variansi (F)": v1 / v2,
                "p_value_F_dua_sisi": float(min(1.0, 2.0 * min(
                    stats.f.cdf(v1 / v2, n1 - 1, n2 - 1), stats.f.sf(v1 / v2, n1 - 1, n2 - 1)
                ))),
            }
        )
        uji_rows.append(
            format_uji_hipotesis(
                objek=f"{nama} (df={df_welch:.4f})",
                h0="μ_rendah = μ_tinggi",
                h1="μ_rendah != μ_tinggi",
                stat_uji=t_stat,
                nilai_kritis=f"±{t_crit:.4f}",
                nilai_p=p_val,
                keputusan=keputusan,
                interpretasi=interpretasi,
            )
        )
        welch_status[nama] = {
            "df_welch": df_welch,
            "t_stat": t_stat,
            "p_val": p_val,
            "keputusan": keputusan,
            "berbeda": tolak,
        }

    # Regresi linear biasa (kuadrat terkecil) e terhadap suhu standar S: menguji error gain (kemiringan).
    # Rentang rendah/tinggi identik dengan paruh waktu kedua/pertama, jadi Welch tidak memisahkan suhu dari drift waktu.
    s_std = df_tunak[COL_STD].to_numpy()
    s_c = s_std - s_std.mean()
    reg_rows = []
    for nama, _, _, col_e, _ in RANGKAIAN_META:
        e = df_tunak[col_e].to_numpy()
        lin = sm.OLS(e, sm.add_constant(s_c)).fit()
        kuad = sm.OLS(e, sm.add_constant(np.column_stack([s_c, s_c**2]))).fit()
        assert abs(lin.params[1] - np.polyfit(s_c, e, 1)[0]) < 1e-10, "Slope OLS tidak cocok dengan polyfit"
        b_lo, b_hi = lin.conf_int(alpha=ALPHA)[1]
        reg_rows.append(
            {
                "Rangkaian": nama,
                "Intersep di S rata-rata (°C)": float(lin.params[0]),
                "p Intersep": float(lin.pvalues[0]),
                "Slope de/dS (°C/°C)": float(lin.params[1]),
                "CI 95% Slope Bawah": float(b_lo),
                "CI 95% Slope Atas": float(b_hi),
                "p Slope": float(lin.pvalues[1]),
                "Gain X/S = 1 + slope": float(1.0 + lin.params[1]),
                "R² Linear": float(lin.rsquared),
                "Koef. Kuadrat (°C/°C²)": float(kuad.params[2]),
                "p Kuadrat": float(kuad.pvalues[2]),
                "Keputusan Slope": "Ada error gain (Tolak H0)" if lin.pvalues[1] < ALPHA else "Tidak terbukti (Terima H0)",
            }
        )

    return {
        "df_desk": pd.DataFrame(desk_rows),
        "df_uji": pd.DataFrame(uji_rows),
        "df_regresi": pd.DataFrame(reg_rows),
        "status": welch_status,
    }


def tahap_7_kesesuaian(df_tunak: pd.DataFrame) -> dict[str, Any]:
    """Tahap 7: Proporsi lolos toleransi |e| <= 2.0 °C, CI 95%, dan uji kontingensi 3x2."""
    n = len(df_tunak)
    z_crit = float(stats.norm.isf(ALPHA / 2.0))

    prop_rows = []
    obs_matrix = []
    names = []
    prop_status: dict[str, dict[str, Any]] = {}

    for nama, _, _, col_e, _ in RANGKAIAN_META:
        names.append(nama)
        lolos_mask = df_tunak[col_e].abs() <= TOLERANSI
        k_lolos = int(lolos_mask.sum())
        k_gagal = n - k_lolos
        p_hat = k_lolos / n
        q_hat = 1.0 - p_hat
        se = float(np.sqrt((p_hat * q_hat) / n))
        margin = z_crit * se
        ci_low = p_hat - margin
        ci_high = p_hat + margin

        obs_matrix.append([k_lolos, k_gagal])
        prop_rows.append(
            {
                "Rangkaian": nama,
                "n": n,
                "Lolos (|e| <= 2.0)": k_lolos,
                "Tidak Lolos": k_gagal,
                "Proporsi Lolos (p̂)": p_hat,
                "Persentase Lolos (%)": p_hat * 100.0,
                "CI 95% Bawah": ci_low,
                "CI 95% Atas": ci_high,
            }
        )
        prop_status[nama] = {
            "k_lolos": k_lolos,
            "p_hat": p_hat,
            "ci_low": ci_low,
            "ci_high": ci_high,
        }

    obs_arr = np.array(obs_matrix, dtype=int)
    chi2_stat, p_val, dof, exp_arr = stats.chi2_contingency(obs_arr, correction=False)
    chi2_crit = float(stats.chi2.isf(ALPHA, df=dof))
    tolak = float(p_val) < ALPHA
    keputusan = "Tolak H0" if tolak else "Terima H0"
    interpretasi = (
        f"Pada α={ALPHA}, terdapat perbedaan proporsi kelolosan toleransi ±{TOLERANSI:.1f} °C yang signifikan antar-rangkaian (χ²={chi2_stat:.4f}, p={p_val:.4f})."
        if tolak
        else f"Pada α={ALPHA}, proporsi kelolosan toleransi ±{TOLERANSI:.1f} °C tidak berbeda signifikan antar-rangkaian (χ²={chi2_stat:.4f}, p={p_val:.4f})."
    )

    df_obs = pd.DataFrame(obs_arr, columns=["Lolos (O)", "Tidak Lolos (O)"])
    df_obs.insert(0, "Rangkaian", names)
    df_exp = pd.DataFrame(exp_arr, columns=["Lolos (E)", "Tidak Lolos (E)"])
    df_exp.insert(0, "Rangkaian", names)
    df_kontingensi = pd.merge(df_obs, df_exp, on="Rangkaian")

    df_uji = pd.DataFrame(
        [
            format_uji_hipotesis(
                objek=f"Kontingensi 3×2 (df={dof})",
                h0="Proporsi lolos toleransi sama pada ketiga rangkaian (independen)",
                h1="Proporsi lolos toleransi berbeda minimal pada satu rangkaian",
                stat_uji=float(chi2_stat),
                nilai_kritis=chi2_crit,
                nilai_p=float(p_val),
                keputusan=keputusan,
                interpretasi=interpretasi,
            ),
        ]
    )

    return {
        "df_prop": pd.DataFrame(prop_rows),
        "df_kontingensi": df_kontingensi,
        "df_uji": df_uji,
        "status": prop_status,
        "chi2_stat": float(chi2_stat),
        "p_val": float(p_val),
        "keputusan": keputusan,
    }


def tahap_8_ringkasan(
    t1: dict[str, pd.DataFrame],
    t2: dict[str, Any],
    t3: dict[str, Any],
    t4: dict[str, Any],
    t5: dict[str, Any],
    t6: dict[str, Any],
    t7: dict[str, Any],
) -> dict[str, pd.DataFrame]:
    """Tahap 8: Ringkasan performa tiap rangkaian, urutan deskriptif, dan daftar keterbatasan."""
    desc_map = t1["df_desc_tunak"].set_index("Rangkaian").to_dict(orient="index")

    rows = []
    for nama, _, _, _, _ in RANGKAIAN_META:
        d = desc_map[nama]
        s2 = t2["status"][nama]
        s3 = t3["status"][nama]
        s4 = t4["status"][nama]
        s6 = t6["status"][nama]
        s7 = t7["status"][nama]

        rows.append(
            {
                "Rangkaian": nama,
                "Bias Mean (°C)": s3["mean"],
                "CI 95% Bias": f"[{s3['ci_low']:.4f}, {s3['ci_high']:.4f}]",
                "SD σ (°C)": s4["sd"],
                "CI 95% σ": f"[{s4['sd_low']:.4f}, {s4['sd_high']:.4f}]",
                "RMSE (°C)": d["RMSE (°C)"],
                "RMSE (%)": d["RMSE (% rentang 100 °C)"],
                "RMSE <= 5%": "Memenuhi" if d["RMSE (% rentang 100 °C)"] <= SIGMA0 / RENTANG_SKALA * 100.0 else "Tidak memenuhi",
                "Proporsi Lolos (%)": s7["p_hat"] * 100.0,
                "CI 95% Lolos (%)": f"[{s7['ci_low']*100:.2f}%, {s7['ci_high']*100:.2f}%]",
                "Normalitas χ²": s2["keputusan"],
                "Uji Bias (μ=0)": s3["keputusan"],
                f"Uji Presisi (H1: σ<{SIGMA0:g})": s4["keputusan"],
                "Uji F Presisi (Indikatif)": t4["f_summary"][nama],
                "ANOVA Rangkaian": "Tolak H0" if t5["tolak_rangkaian"] else "Terima H0",
                "Tukey HSD (e)": t5["tukey_summary"][nama],
                "Tukey HSD (|e|)": t5["tukey_abs_summary"][nama],
                "Uji Rentang Suhu": s6["keputusan"],
                "Kontingensi 3×2": t7["keputusan"],
                "_abs_bias": abs(s3["mean"]),
                "_rmse": d["RMSE (°C)"],
                "_sd": s4["sd"],
                "_p_lolos": s7["p_hat"],
                "_tak_berbias": 1 if not s3["berbias"] else 0,
                "_presisi_ok": 1 if s4["presisi_ok"] else 0,
            }
        )

    df_raw = pd.DataFrame(rows)
    # Urutan deskriptif (bukan hasil uji): proporsi lolos hanya dipakai jika uji kontingensi Tahap 7 signifikan.
    # Jika Kontingensi 3x2 Terima H0, urutkan berdasarkan hasil uji signifikan + RMSE, SD, |bias|.
    if t7["p_val"] < ALPHA:
        sort_cols = ["_tak_berbias", "_presisi_ok", "_p_lolos", "_rmse", "_sd", "_abs_bias"]
        sort_asc = [False, False, False, True, True, True]
    else:
        sort_cols = ["_tak_berbias", "_presisi_ok", "_rmse", "_sd", "_abs_bias"]
        sort_asc = [False, False, True, True, True]

    df_ranked = df_raw.sort_values(by=sort_cols, ascending=sort_asc).reset_index(drop=True)
    df_ranked.insert(0, "Urutan", np.arange(1, len(df_ranked) + 1))

    df_ringkas = df_ranked.drop(
        columns=["_abs_bias", "_rmse", "_sd", "_p_lolos", "_tak_berbias", "_presisi_ok"]
    )

    # Keterbatasan secara dinamis dari hasil uji
    keterbatasan_rows = []
    non_normal = [
        f"{nama} (χ²={t2['status'][nama]['chi2_stat']:.4f}, p={t2['status'][nama]['p_val']:.4f})"
        for nama, *_ in RANGKAIAN_META
        if not t2["status"][nama]["normal"]
    ]
    if non_normal:
        keterbatasan_rows.append(
            {
                "Aspek Asumsi": "Normalitas Error (Tahap 2)",
                "Status": "Tidak Terpenuhi Sebagian/Seluruhnya",
                "Detail Hasil Uji": "Tidak berdistribusi normal pada: " + "; ".join(non_normal) + ".",
            }
        )
    else:
        keterbatasan_rows.append(
            {
                "Aspek Asumsi": "Normalitas Error (Tahap 2)",
                "Status": "Terpenuhi",
                "Detail Hasil Uji": "Ketiga rangkaian tidak menolak H0 normalitas pada α=0.05.",
            }
        )

    acf_items = [
        f"{row['Rangkaian']}: r1={row['Autokorelasi Lag-1']:.4f}"
        for _, row in t1["df_desc_tunak"].iterrows()
    ]
    n_tunak = int(t1["df_desc_tunak"]["n"].iloc[0])
    acf_bound = 1.96 / np.sqrt(n_tunak)
    acf_sig = [
        row["Rangkaian"]
        for _, row in t1["df_desc_tunak"].iterrows()
        if abs(row["Autokorelasi Lag-1"]) > acf_bound
    ]
    keterbatasan_rows.append(
        {
            "Aspek Asumsi": "Independensi Observasi / Autokorelasi Lag-1 (Tahap 1)",
            "Status": "Tidak Terpenuhi" if acf_sig else "Terpenuhi",
            "Detail Hasil Uji": (
                f"Deret waktu berurutan memiliki autokorelasi lag-1 ({', '.join(acf_items)}; "
                f"batas signifikan ±{acf_bound:.4f} terlampaui pada {', '.join(acf_sig) if acf_sig else 'tidak ada'}). "
                "Selang kepercayaan dan nilai p di Tahap 3–7 menganggap data saling bebas, sehingga selang "
                "cenderung terlalu sempit dan nilai p terlalu kecil. Pemeriksaan yang dilakukan hanya uji t "
                f"berpasangan ulang pada subsampel 1 data tiap {LANGKAH_SUBSAMPEL * 10} s (Tahap 3)."
            ),
        }
    )

    keterbatasan_rows.append(
        {
            "Aspek Asumsi": "Independensi Antar-Sampel Uji F (Tahap 4)",
            "Status": "Tidak Terpenuhi (Data Berpasangan)",
            "Detail Hasil Uji": (
                "Uji F dua sisi mengasumsikan sampel independen, padahal ketiga rangkaian diukur "
                "secara simultan/berpasangan pada waktu yang sama sehingga hasil uji F bersifat indikatif."
            ),
        }
    )

    keterbatasan_rows.append(
        {
            "Aspek Asumsi": "Urutan Rangkaian berdasarkan RMSE (Tahap 8)",
            "Status": "Deskriptif (Tidak Diuji)",
            "Detail Hasil Uji": (
                "Selisih RMSE antar-rangkaian tidak diuji secara statistik, sehingga urutan pada tabel "
                "ringkasan hanya bersifat deskriptif. Perbandingan akurasi yang diuji adalah ANOVA dan "
                "Tukey HSD pada |e| (Tahap 5)."
            ),
        }
    )

    return {
        "df_ringkas": df_ringkas,
        "df_keterbatasan": pd.DataFrame(keterbatasan_rows),
    }


def style_and_write_sheet(
    writer: pd.ExcelWriter,
    sheet_name: str,
    sections: list[tuple[str, pd.DataFrame]],
) -> None:
    """Menulis beberapa tabel dengan subjudul ke satu sheet Excel dan merapikan lebar kolom."""
    ws = writer.book.create_sheet(title=sheet_name)
    bold_title = Font(bold=True, size=11, color="1F4E78")
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="2F5597", end_color="2F5597", fill_type="solid")

    current_row = 1
    for subtitle, df in sections:
        if df is None or df.empty:
            continue
        df_out = round_df(df)
        title_cell = ws.cell(row=current_row, column=1, value=subtitle)
        title_cell.font = bold_title
        current_row += 1

        # Header
        for col_idx, col_name in enumerate(df_out.columns, start=1):
            c = ws.cell(row=current_row, column=col_idx, value=str(col_name))
            c.font = header_font
            c.fill = header_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        current_row += 1

        # Rows
        for row_vals in df_out.itertuples(index=False, name=None):
            for col_idx, val in enumerate(row_vals, start=1):
                cell_val = None if pd.isna(val) else val
                c = ws.cell(row=current_row, column=col_idx, value=cell_val)
                if isinstance(cell_val, (float, np.floating)):
                    c.number_format = "0.0000"
                c.alignment = Alignment(vertical="center")
            current_row += 1

        current_row += 1  # baris kosong pemisah antar tabel

    # Lebar kolom otomatis (abaikan baris subjudul di kolom 1 agar tidak melebar berlebih)
    for col_idx in range(1, ws.max_column + 1):
        max_len = 0
        for row_idx in range(1, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is None:
                continue
            # Abaikan cell subjudul yang biasanya panjang di kolom A
            if col_idx == 1 and ws.cell(row=row_idx, column=col_idx).font == bold_title:
                continue
            text = f"{val:.4f}" if isinstance(val, float) else str(val)
            max_len = max(max_len, len(text))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 12), 55)


def export_excel(sheets: list[tuple[str, list[tuple[str, pd.DataFrame]]]]) -> None:
    """Mengekspor seluruh sheet hasil analisis ke file Excel."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(EXCEL_PATH, engine="openpyxl") as writer:
        for sheet_name, sections in sheets:
            style_and_write_sheet(writer, sheet_name, sections)
        # Hapus sheet default jika masih ada
        if "Sheet" in writer.book.sheetnames and len(writer.book.sheetnames) > 1:
            del writer.book["Sheet"]


def _format_koma(v: float, _pos: Any = None) -> str:
    """Label sumbu dengan koma desimal (format Indonesia), sama dengan grafik di laporan."""
    return ("%g" % round(v, 6)).replace(".", ",").replace("-", "\u2212")


def koma(fig: plt.Figure, x: bool = True) -> None:
    """Mengganti titik desimal pada label sumbu menjadi koma."""
    for a in fig.axes:
        a.yaxis.set_major_formatter(mticker.FuncFormatter(_format_koma))
        if x:
            a.xaxis.set_major_formatter(mticker.FuncFormatter(_format_koma))


def angka_koma(teks: str) -> str:
    """Mengganti titik desimal menjadi koma pada teks label grafik."""
    return teks.replace(".", ",")


def setup_plot_style() -> None:
    """Mengatur gaya matplotlib yang bersih dan seragam."""
    plt.rcParams.update(
        {
            "figure.dpi": 300,
            "savefig.dpi": 300,
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "legend.fontsize": 9,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "grid.linestyle": "--",
        }
    )


def _plot_ci_anotasi(ax: plt.Axes, means: list[float], margins: list[float], target: float, target_label: str, ylabel: str) -> None:
    """Errorbar rata-rata ± margin SK 95% per rangkaian (gaya fig_04) dengan anotasi angka."""
    names = [m[0] for m in RANGKAIAN_META]
    x_pos = np.arange(len(names))
    ax.axhline(target, color="#222222", linestyle="--", linewidth=1.2, label=target_label)
    for i, (nama, *_, color) in enumerate(RANGKAIAN_META):
        ax.errorbar(x_pos[i], means[i], yerr=margins[i], fmt="o", color=color, ecolor=color,
                    elinewidth=2.0, capsize=6, markersize=7, label=nama)
        ax.annotate(
            angka_koma(f"{means[i]:.3f}\n[{means[i] - margins[i]:.3f}; {means[i] + margins[i]:.3f}]").replace("-", "−"),
            (x_pos[i], means[i]), xytext=(10, 0), textcoords="offset points", va="center", fontsize=8,
        )
    ax.set_xticks(x_pos)
    ax.set_xticklabels(names)
    ax.set_xlim(-0.5, len(names) - 0.1)  # ruang anotasi di kanan titik terakhir
    ax.set_ylabel(ylabel)
    ax.legend(frameon=True, loc="best")


def generate_figures(
    df_penuh: pd.DataFrame,
    df_tunak: pd.DataFrame,
    t3: dict[str, Any],
    t7: dict[str, Any],
) -> list[Path]:
    """Menghasilkan 10 visualisasi PNG 300 dpi di folder output/."""
    setup_plot_style()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    # 1. fig_01_suhu_vs_waktu.png
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ax.axvspan(0, TRANSIEN_MAX_T, color="#cccccc", alpha=0.35, label="Fase transien (0–40 s)")
    ax.plot(
        df_penuh[COL_WAKTU],
        df_penuh[COL_STD],
        color=COLOR_STD,
        linewidth=2.0,
        label="Standar DS18B20",
    )
    for nama, col_r, _, _, color in RANGKAIAN_META:
        ax.plot(df_penuh[COL_WAKTU], df_penuh[col_r], color=color, linewidth=1.4, label=nama)
    ax.set_xlabel("Waktu (s)")
    ax.set_ylabel("Suhu (°C)")
    ax.legend(frameon=True, loc="best")
    fig.tight_layout()
    koma(fig, x=True)
    p1 = OUTPUT_DIR / "fig_01_suhu_vs_waktu.png"
    fig.savefig(p1)
    plt.close(fig)
    generated.append(p1)

    # 2. fig_02_error_vs_waktu.png
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    for nama, _, _, col_e, color in RANGKAIAN_META:
        ax.plot(df_tunak[COL_WAKTU], df_tunak[col_e], color=color, linewidth=1.3, label=nama)
    ax.axhline(0.0, color="#222222", linestyle="-", linewidth=1.1, label="Error = 0 °C")
    ax.axhline(TOLERANSI, color="#d62728", linestyle="--", linewidth=1.1, label=angka_koma(f"Batas toleransi (±{TOLERANSI:.1f} °C)"))
    ax.axhline(-TOLERANSI, color="#d62728", linestyle="--", linewidth=1.1)
    ax.set_xlabel("Waktu (s)")
    ax.set_ylabel("Error Pengukuran (°C)")
    ax.legend(frameon=True, loc="best", ncol=2)
    fig.tight_layout()
    koma(fig, x=True)
    p2 = OUTPUT_DIR / "fig_02_error_vs_waktu.png"
    fig.savefig(p2)
    plt.close(fig)
    generated.append(p2)

    # 3. fig_03_histogram_normal.png
    plt.rcParams.update({"font.size": 16, "axes.labelsize": 16, "legend.fontsize": 13, "xtick.labelsize": 14, "ytick.labelsize": 14})
    fig, axes = plt.subplots(1, 3, figsize=(11.0, 4.2), sharey=True)
    for ax, (nama, _, _, col_e, color) in zip(axes, RANGKAIAN_META):
        vals = df_tunak[col_e].to_numpy()
        mu = float(np.mean(vals))
        sd = float(np.std(vals, ddof=1))
        ax.hist(vals, bins=10, density=True, color=color, alpha=0.65, edgecolor="white")
        x_grid = np.linspace(vals.min() - 0.5 * sd, vals.max() + 0.5 * sd, 200)
        ax.plot(x_grid, stats.norm.pdf(x_grid, loc=mu, scale=sd), color="#222222", linewidth=1.6, label="Kurva Normal")
        ax.set_xlabel(f"Error {nama} (°C)")
        ax.legend(frameon=True, loc="upper left")
    axes[0].set_ylabel("Kepadatan Probabilitas")
    fig.tight_layout()
    koma(fig)
    p3 = OUTPUT_DIR / "fig_03_histogram_normal.png"
    fig.savefig(p3)
    plt.close(fig)
    generated.append(p3)

    # 4. fig_04_ci_bias.png
    setup_plot_style()  # kembali ke ukuran font standar setelah histogram
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    names = [m[0] for m in RANGKAIAN_META]
    colors = [m[4] for m in RANGKAIAN_META]
    means = [t3["status"][n]["mean"] for n in names]
    margins = [t3["status"][n]["margin"] for n in names]
    x_pos = np.arange(len(names))
    ax.axhline(0.0, color="#222222", linestyle="--", linewidth=1.2, label="Target bebas bias (0 °C)")
    for i in range(len(names)):
        ax.errorbar(
            x_pos[i],
            means[i],
            yerr=margins[i],
            fmt="o",
            color=colors[i],
            ecolor=colors[i],
            elinewidth=2.0,
            capsize=6,
            markersize=7,
            label=names[i],
        )
    ax.set_xticks(x_pos)
    ax.set_xticklabels(names)
    ax.set_ylabel("Rata-rata Error dan CI 95% (°C)")
    ax.legend(frameon=True, loc="best")
    fig.tight_layout()
    koma(fig, x=False)
    p4 = OUTPUT_DIR / "fig_04_ci_bias.png"
    fig.savefig(p4)
    plt.close(fig)
    generated.append(p4)

    # 5. fig_05_boxplot_error.png
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    data_box = [df_tunak[m[3]].to_numpy() for m in RANGKAIAN_META]
    bp = ax.boxplot(data_box, tick_labels=names, patch_artist=True, widths=0.5)
    for patch, color in zip(bp["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.65)
    for med in bp["medians"]:
        med.set_color("#222222")
        med.set_linewidth(1.6)
    ax.axhline(0.0, color="#222222", linestyle="--", linewidth=1.0)
    ax.set_ylabel("Error Pengukuran (°C)")
    fig.tight_layout()
    koma(fig, x=False)
    p5 = OUTPUT_DIR / "fig_05_boxplot_error.png"
    fig.savefig(p5)
    plt.close(fig)
    generated.append(p5)

    # 6. fig_06_boxplot_rentang_suhu.png
    median_std = float(df_tunak[COL_STD].median())
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    positions = []
    box_vals = []
    box_colors = []
    tick_positions = []
    for idx, (nama, _, _, col_e, color) in enumerate(RANGKAIAN_META):
        base = idx * 3.0
        v_low = df_tunak.loc[df_tunak["rentang_suhu"] == "rendah", col_e].to_numpy()
        v_high = df_tunak.loc[df_tunak["rentang_suhu"] == "tinggi", col_e].to_numpy()
        positions.extend([base + 0.8, base + 1.8])
        box_vals.extend([v_low, v_high])
        box_colors.extend([(color, 0.45), (color, 0.85)])
        tick_positions.append(base + 1.3)

    bp6 = ax.boxplot(box_vals, positions=positions, patch_artist=True, widths=0.7)
    for patch, (c, alpha_v) in zip(bp6["boxes"], box_colors):
        patch.set_facecolor(c)
        patch.set_alpha(alpha_v)
    for med in bp6["medians"]:
        med.set_color("#222222")
        med.set_linewidth(1.5)
    ax.axhline(0.0, color="#222222", linestyle="--", linewidth=1.0)
    ax.set_xticks(tick_positions)
    ax.set_xticklabels(names)
    ax.set_ylabel("Error Pengukuran (°C)")
    from matplotlib.patches import Patch

    legend_handles = [
        Patch(facecolor="#888888", alpha=0.45, edgecolor="#222222", label=angka_koma(f"Suhu rendah (≤ {median_std:.2f} °C)")),
        Patch(facecolor="#888888", alpha=0.85, edgecolor="#222222", label=angka_koma(f"Suhu tinggi (> {median_std:.2f} °C)")),
    ]
    ax.legend(handles=legend_handles, frameon=True, loc="best")
    fig.tight_layout()
    koma(fig, x=False)
    p6 = OUTPUT_DIR / "fig_06_boxplot_rentang_suhu.png"
    fig.savefig(p6)
    plt.close(fig)
    generated.append(p6)

    # 7. fig_07_proporsi_toleransi.png
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    df_prop = t7["df_prop"]
    props_pct = df_prop["Persentase Lolos (%)"].to_numpy()
    err_low = props_pct - df_prop["CI 95% Bawah"].to_numpy() * 100.0
    err_high = df_prop["CI 95% Atas"].to_numpy() * 100.0 - props_pct
    bars = ax.bar(
        x_pos,
        props_pct,
        yerr=[err_low, err_high],
        color=colors,
        alpha=0.82,
        capsize=6,
        width=0.52,
        edgecolor="#222222",
        linewidth=0.8,
    )
    max_top = float(np.max(props_pct + err_high))
    ylim_top = min(105.0, max_top + 15.0)
    for bar, val, eh in zip(bars, props_pct, err_high):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            min(val + eh + 2.0, ylim_top - 4.0),
            angka_koma(f"{val:.2f}%"),
            ha="center",
            va="bottom",
            fontsize=9,
        )
    ax.set_xticks(x_pos)
    ax.set_xticklabels(names)
    ax.set_ylim(0, ylim_top)
    ax.set_ylabel(angka_koma(f"Proporsi Lolos Toleransi ±{TOLERANSI:.1f} °C (%)"))
    fig.tight_layout()
    koma(fig, x=False)
    p7 = OUTPUT_DIR / "fig_07_proporsi_toleransi.png"
    fig.savefig(p7)
    plt.close(fig)
    generated.append(p7)

    # 8. fig_08_scatter_vs_standar.png
    fig, ax = plt.subplots(figsize=(6.5, 5.8))
    x_std = df_tunak[COL_STD].to_numpy()
    min_v = float(min(x_std.min(), df_tunak[[m[1] for m in RANGKAIAN_META]].min().min()))
    max_v = float(max(x_std.max(), df_tunak[[m[1] for m in RANGKAIAN_META]].max().max()))
    for nama, col_r, _, _, color in RANGKAIAN_META:
        ax.scatter(x_std, df_tunak[col_r], color=color, alpha=0.65, s=24, label=nama)
    ax.plot([min_v, max_v], [min_v, max_v], color=COLOR_STD, linestyle="--", linewidth=1.5, label="Garis y = x")
    ax.set_xlabel("Suhu Standar DS18B20 (°C)")
    ax.set_ylabel("Suhu Terukur Rangkaian (°C)")
    ax.legend(frameon=True, loc="best")
    fig.tight_layout()
    koma(fig, x=True)
    p8 = OUTPUT_DIR / "fig_08_scatter_vs_standar.png"
    fig.savefig(p8)
    plt.close(fig)
    generated.append(p8)

    # 9. fig_09_ci_abs_error.png — rata-rata |e| dan SK 95% (t, db = n - 1)
    n = len(df_tunak)
    t_crit = float(stats.t.isf(ALPHA / 2.0, df=n - 1))
    abs_e = [df_tunak[m[3]].abs().to_numpy() for m in RANGKAIAN_META]
    abs_means = [float(v.mean()) for v in abs_e]
    abs_margins = [t_crit * float(v.std(ddof=1)) / np.sqrt(n) for v in abs_e]
    label_abs = "Rata-rata |e| dan CI 95% (°C)"
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    _plot_ci_anotasi(ax, abs_means, abs_margins, 0.0, "Error nol (0 °C)", label_abs)
    fig.tight_layout()
    koma(fig, x=False)
    p9 = OUTPUT_DIR / "fig_09_ci_abs_error.png"
    fig.savefig(p9)
    plt.close(fig)
    generated.append(p9)

    # 10. fig_10_ci_bias_abs_gabungan.png — panel (a) bias, panel (b) |e|
    fig, (ax_a, ax_b) = plt.subplots(1, 2, figsize=(12.0, 4.6))
    _plot_ci_anotasi(ax_a, means, margins, 0.0, "Target bebas bias (0 °C)", "Rata-rata Error dan CI 95% (°C)")
    ax_a.set_title("(a) Rata-rata Error / Bias (SK 95%)")
    _plot_ci_anotasi(ax_b, abs_means, abs_margins, 0.0, "Error nol (0 °C)", label_abs)
    ax_b.set_title("(b) Rata-rata |Error| / Akurasi (SK 95%)")
    fig.tight_layout()
    koma(fig, x=False)
    p10 = OUTPUT_DIR / "fig_10_ci_bias_abs_gabungan.png"
    fig.savefig(p10)
    plt.close(fig)
    generated.append(p10)

    return generated


def tabel_markdown(judul: str, df: pd.DataFrame, desimal: int = 3) -> None:
    """Mencetak DataFrame sebagai tabel Markdown dengan koma desimal (siap salin ke Google Docs)."""
    def sel(v: Any) -> str:
        if isinstance(v, (float, np.floating)):
            return "-" if pd.isna(v) else f"{v:.{desimal}f}".replace(".", ",").replace("-", "−")
        return str(v).replace(".", ",")  # batas kelas χ² disimpan sebagai teks
    print(f"\n**{judul}**\n")
    print("| " + " | ".join(map(str, df.columns)) + " |")
    print("|" + "---|" * len(df.columns))
    for baris in df.itertuples(index=False, name=None):
        print("| " + " | ".join(sel(v) for v in baris) + " |")


# Angka laporan (commit 70c06f5) yang tidak boleh berubah; dibandingkan pada 4 desimal.
BASELINE = {
    "bias": [0.7665, -3.1666, -2.3727],
    "s": [4.0506, 3.9065, 2.7611],
    "rmse_pct": [4.1052, 5.0155, 3.6314],
    "chi2": [17.8, 11.1217, 11.4],
    "f_anova_e": 42.7918,
    "tukey_q": [12.3705, 9.8735, 2.497],
    "welch_t": [6.083, 1.7258, 2.5923],
    "welch_p": [0.0, 0.0873, 0.0108],
    "f_abs": 4.3424, "p_abs": 0.0141, "f_kuadrat": 5.5732, "p_kuadrat": 0.0043,
}


def regression_check(t2: dict[str, Any], t3: dict[str, Any], t4: dict[str, Any], t5: dict[str, Any], t6: dict[str, Any]) -> None:
    """Memastikan angka baseline laporan tidak berubah oleh tambahan analisis."""
    nm = [m[0] for m in RANGKAIAN_META]
    sekarang = {
        "bias": [t3["status"][n]["mean"] for n in nm],
        "s": [t4["status"][n]["sd"] for n in nm],
        "rmse_pct": t4["df_rmse"]["RMSE (% rentang 100 °C)"].tolist(),
        "chi2": [t2["status"][n]["chi2_stat"] for n in nm],
        "f_anova_e": t5["f_a"],
        "tukey_q": t5["df_tukey"]["q_hitung"].tolist(),
        "welch_t": [t6["status"][n]["t_stat"] for n in nm],
        "welch_p": [t6["status"][n]["p_val"] for n in nm],
        "f_abs": t5["df_anova_abs"].loc[0, "F"], "p_abs": t5["df_anova_abs"].loc[0, "p_value"],
        "f_kuadrat": t5["df_anova_kuadrat"].loc[0, "F"], "p_kuadrat": t5["df_anova_kuadrat"].loc[0, "p_value"],
    }
    gagal = [k for k, v in BASELINE.items() if not np.allclose(np.round(sekarang[k], 4), v, atol=1e-9)]
    if gagal:
        raise AssertionError(f"Regression check gagal pada: {gagal}")
    print(f"Regression check OK: {len(BASELINE)} kelompok angka baseline tidak berubah.")


def main() -> None:
    """Menjalankan seluruh tahapan analisis dan mengekspor laporan Excel serta grafik."""
    print_section("TAHAP 0 — PERSIAPAN & VALIDASI DATA")
    df_penuh, df_tunak, prep_info = load_and_prepare_data()
    print_table("Ringkasan Pembagian Data", prep_info["df_ringkas_prep"])
    print_table("Titik Error dengan |z| > 3 (Basis Data Penuh & Tunak)", prep_info["df_outliers"])

    print_section("TAHAP 1 — STATISTIK DESKRIPTIF")
    t1 = tahap_1_deskriptif(df_tunak, df_penuh)
    print_table("Statistik Deskriptif Data Tunak (Utama, n = 115)", t1["df_desc_tunak"])
    print_table("Statistik Deskriptif Data Penuh (Pembanding, n = 120)", t1["df_desc_penuh"])
    print_table("Matriks Korelasi Error Antar-Rangkaian (n = 115)", t1["df_corr"])

    print_section("TAHAP 2 — UJI NORMALITAS GOODNESS OF FIT χ² (n = 115)")
    t2 = tahap_2_normalitas(df_tunak)
    print_table("Tabel Frekuensi Observasi & Ekspektasi (k = 8 Kelas)", t2["df_kelas"])
    print_table("Ringkasan Uji Normalitas χ²", t2["df_uji"])
    print(f"\nCatatan: {t2['df_catatan'].iloc[0, 0]}")

    print_section("TAHAP 3 — AKURASI / BIAS (n = 115)")
    t3 = tahap_3_akurasi(df_tunak)
    print_table("Interval Kepercayaan 95% Rata-rata Error & Verifikasi ttest_rel", t3["df_ci"])
    print_table("Ringkasan Uji t Berpasangan (H0: μ_D = 0)", t3["df_uji"])
    print_table(f"Uji t Berpasangan Subsampel 1 Data tiap {LANGKAH_SUBSAMPEL * 10} s (5 Titik Awal)", t3["df_subsampel"])
    print_table("Rentang Nilai p Uji t Subsampel", t3["df_subsampel_rentang"])

    print_section("TAHAP 4 — PRESISI (n = 115)")
    t4 = tahap_4_presisi(df_tunak)
    print_table("Interval Kepercayaan 95% Variansi (σ²) dan Simpangan Baku (σ)", t4["df_ci"])
    print_table(f"Uji χ² Satu Sisi Kiri (H0: σ² >= {SIGMA0**2:g}, H1: σ² < {SIGMA0**2:g})", t4["df_uji_chi2"])
    print_table("Uji F Dua Sisi Antar-Pasangan (Indikatif)", t4["df_uji_f"])
    print(f"\nCatatan: {t4['df_catatan'].iloc[0, 0]}")
    print_table("RMSE Dibandingkan Langsung dengan Batas 5% Rentang Skala", t4["df_rmse"])
    print_table("SK 95% RMSE: Bootstrap Standar & Moving Block Bootstrap", t4["df_rmse_boot"])
    print_table("Uji t Satu Sampel e² terhadap MSE0 = 25 °C² (RMSE0 = 5 °C)", t4["df_rmse_t"])
    print_table("SK 95% Rasio Variansi & Rasio Simpangan Baku Antar-Pasangan", t4["df_ci_rasio"])

    print_section("TAHAP 5 — PERBANDINGAN RANGKAIAN: ANOVA DUA JALUR (n = 115)")
    t5 = tahap_5_anova(df_tunak)
    print_table("Tabel ANOVA Dua Jalur Tanpa Pengulangan", t5["df_anova"])
    print_table("Ringkasan Uji Hipotesis ANOVA Dua Jalur", t5["df_uji"])
    if not t5["df_tukey"].empty:
        print_table("Uji Lanjut Tukey HSD Manual (MS_error & df_error ANOVA)", t5["df_tukey"])
        print_table("Ringkasan Uji Hipotesis Tukey HSD (Format Seragam)", t5["df_tukey_uji"])
    print_table("Perbandingan Bias vs Akurasi (e, |e|, e²): ANOVA Dua Jalur", t5["df_akurasi"])
    print_table("Tabel ANOVA Dua Jalur Lengkap untuk |e|", t5["df_anova_abs"])
    print_table("Tabel ANOVA Dua Jalur Lengkap untuk e²", t5["df_anova_kuadrat"])
    if not t5["df_tukey_abs"].empty:
        print_table("Uji Lanjut Tukey HSD pada |e| (Akurasi)", t5["df_tukey_abs"])

    print_section("TAHAP 6 — PENGARUH RENTANG SUHU: UJI WELCH (n = 115)")
    t6 = tahap_6_rentang_suhu(df_tunak)
    print_table("Statistik Rentang Suhu Rendah vs Tinggi & df Welch-Satterthwaite", t6["df_desk"])
    print_table("Ringkasan Uji t Welch Dua Sisi", t6["df_uji"])
    print_table("Regresi Linear Error terhadap Suhu Standar (Kuadrat Terkecil)", t6["df_regresi"])

    print_section("TAHAP 7 — KESESUAIAN TOLERANSI ±2.0 °C (n = 115)")
    t7 = tahap_7_kesesuaian(df_tunak)
    print_table("Proporsi Lolos Toleransi |e| <= 2.0 °C & CI 95%", t7["df_prop"])
    print_table("Tabel Kontingensi 3×2 (Frekuensi Observasi & Ekspektasi)", t7["df_kontingensi"])
    print_table("Uji Kontingensi 3×2", t7["df_uji"])

    print_section("TAHAP 8 — RINGKASAN & URUTAN DESKRIPTIF")
    t8 = tahap_8_ringkasan(t1, t2, t3, t4, t5, t6, t7)
    print_table("Ringkasan Kinerja & Urutan Deskriptif Rangkaian (berdasarkan RMSE, tidak diuji)", t8["df_ringkas"])

    print_section("KETERBATASAN (EVALUASI ASUMSI SECARA DINAMIS)")
    print_table("Daftar Asumsi yang Tidak Terpenuhi / Catatan Metodologis", t8["df_keterbatasan"])

    sheets = [
        (
            "Tahap0_Persiapan",
            [
                ("Ringkasan Pembagian Data", prep_info["df_ringkas_prep"]),
                ("Titik Error dengan |z| > 3 (Basis Data Penuh & Tunak)", prep_info["df_outliers"]),
                ("Dataset Terolah (n = 120)", df_penuh),
            ],
        ),
        (
            "Tahap1_Deskriptif",
            [
                ("Statistik Deskriptif Data Tunak (Utama, n = 115)", t1["df_desc_tunak"]),
                ("Statistik Deskriptif Data Penuh (Pembanding, n = 120)", t1["df_desc_penuh"]),
                ("Matriks Korelasi Error Antar-Rangkaian (n = 115)", t1["df_corr"]),
            ],
        ),
        (
            "Tahap2_Normalitas",
            [
                ("Tabel O_i, E_i, dan Kontribusi χ² (k = 8 Kelas)", t2["df_kelas"]),
                ("Ringkasan Uji Normalitas Goodness of Fit χ²", t2["df_uji"]),
                ("Catatan Derajat Kebebasan", t2["df_catatan"]),
            ],
        ),
        (
            "Tahap3_Akurasi",
            [
                ("CI 95% Rata-rata Error & Verifikasi scipy.stats.ttest_rel", t3["df_ci"]),
                ("Ringkasan Uji t Berpasangan (H0: μ_D = 0)", t3["df_uji"]),
                (f"Uji t Berpasangan Subsampel 1 Data tiap {LANGKAH_SUBSAMPEL * 10} s (5 Titik Awal)", t3["df_subsampel"]),
                ("Rentang Nilai p Uji t Subsampel", t3["df_subsampel_rentang"]),
            ],
        ),
        (
            "Tahap4_Presisi",
            [
                ("CI 95% Variansi (σ²) dan Simpangan Baku (σ)", t4["df_ci"]),
                (f"Uji χ² Satu Sisi Kiri Variansi (H0: σ² >= {SIGMA0**2:g}, H1: σ² < {SIGMA0**2:g})", t4["df_uji_chi2"]),
                ("Uji F Dua Sisi Antar-Pasangan (Indikatif)", t4["df_uji_f"]),
                ("Catatan Asumsi Independensi Uji F", t4["df_catatan"]),
                ("RMSE Dibandingkan Langsung dengan Batas 5% Rentang Skala", t4["df_rmse"]),
                (f"SK 95% RMSE: Bootstrap Standar & Moving Block Bootstrap ({N_BOOT} resampling, seed {SEED_BOOT})", t4["df_rmse_boot"]),
                ("Uji t Satu Sampel e² terhadap MSE0 = 25 °C² (RMSE0 = 5 °C)", t4["df_rmse_t"]),
                ("SK 95% Rasio Variansi σ1²/σ2² & Rasio Simpangan Baku σ1/σ2", t4["df_ci_rasio"]),
            ],
        ),
        (
            "Tahap5_ANOVA",
            [
                ("Tabel ANOVA Dua Jalur Tanpa Pengulangan", t5["df_anova"]),
                ("Ringkasan Uji Hipotesis ANOVA Dua Jalur", t5["df_uji"]),
                ("Uji Lanjut Tukey HSD Manual (Detail Numerik)", t5["df_tukey"]),
                ("Ringkasan Uji Hipotesis Tukey HSD (Format Seragam)", t5["df_tukey_uji"]),
                ("Perbandingan Bias vs Akurasi (e, |e|, e²): ANOVA Dua Jalur", t5["df_akurasi"]),
                ("Tabel ANOVA Dua Jalur Lengkap untuk |e|", t5["df_anova_abs"]),
                ("Tabel ANOVA Dua Jalur Lengkap untuk e²", t5["df_anova_kuadrat"]),
                ("Uji Lanjut Tukey HSD pada |e| (Akurasi)", t5["df_tukey_abs"]),
            ],
        ),
        (
            "Tahap6_RentangSuhu",
            [
                ("Statistik Rentang Suhu & Derajat Kebebasan Welch-Satterthwaite", t6["df_desk"]),
                ("Ringkasan Uji Welch Dua Sisi", t6["df_uji"]),
                ("Regresi Linear Error terhadap Suhu Standar (Kuadrat Terkecil)", t6["df_regresi"]),
            ],
        ),
        (
            "Tahap7_Kesesuaian",
            [
                ("Proporsi Lolos Toleransi ±2.0 °C & CI 95%", t7["df_prop"]),
                ("Tabel Kontingensi 3×2 (O_ij & E_ij)", t7["df_kontingensi"]),
                ("Ringkasan Uji Kontingensi 3×2", t7["df_uji"]),
            ],
        ),
        (
            "Tahap8_Ringkasan",
            [
                ("Ringkasan & Urutan Deskriptif Rangkaian (berdasarkan RMSE, tidak diuji)", t8["df_ringkas"]),
                ("Keterbatasan (Evaluasi Asumsi Dinamis)", t8["df_keterbatasan"]),
            ],
        ),
    ]
    export_excel(sheets)
    figs = generate_figures(df_penuh, df_tunak, t3, t7)

    print_section("EKSPOR SELESAI")
    print(f"Excel : {EXCEL_PATH}")
    for p in figs:
        print(f"Grafik: {p}")

    print_section("RINGKASAN MARKDOWN TAHAP 1 PERBAIKAN (siap salin)")
    tabel_markdown("A1–A2. SK 95% RMSE (bootstrap, 10.000 resampling, seed 42)", t4["df_rmse_boot"].drop(columns="Jumlah Resampling"), 2)
    tabel_markdown(
        "A3. Uji t satu sampel e² vs MSE0 = 25 °C² (db = 114)",
        t4["df_rmse_t"].drop(columns=["n", "MSE0 (°C²)", "db"]),
    )
    tabel_markdown(
        "B. Tabel frekuensi uji normalitas χ² (k = 8)",
        t2["df_kelas"].assign(**{"Frekuensi Teramati (O_i)": t2["df_kelas"]["Frekuensi Teramati (O_i)"].astype(str)}),
    )
    tabel_markdown("B. Jumlah kontribusi χ²", t2["df_kelas"].groupby("Rangkaian", as_index=False)["Kontribusi Chi2 ((O_i - E_i)^2 / E_i)"].sum(), 2)
    tabel_markdown("C1. ANOVA dua jalur |e|", t5["df_anova_abs"])
    tabel_markdown("C2. ANOVA dua jalur e²", t5["df_anova_kuadrat"])
    tabel_markdown(
        "D1. Statistik pelengkap uji Welch",
        t6["df_desk"][["Rangkaian", "s_rendah (°C)", "s_tinggi (°C)", "var_rendah", "var_tinggi", "rasio_variansi (F)", "p_value_F_dua_sisi"]],
    )
    tabel_markdown("D2. SK 95% rasio variansi & rasio simpangan baku (db = 114, 114)", t4["df_ci_rasio"])
    print("\n**E. Gambar baru**\n")
    for p in figs[8:]:
        print(f"- `{p}`")

    print_section("REGRESSION CHECK")
    regression_check(t2, t3, t4, t5, t6)


if __name__ == "__main__":
    main()
