# Analisis Probabilitas & Statistika — Modul 06

Proyek ini berisi skrip dan hasil analisis statistika untuk Tugas Besar Probabilitas & Statistika (Modul 06). Analisis mengevaluasi kinerja tiga rangkaian sensor suhu (`Rangkaian I`, `Rangkaian II`, dan `Rangkaian III`) terhadap sensor acuan `DS18B20 standar` selama 20 menit pendinginan (`120` titik pengukuran dengan interval `10 s`, rentang waktu `0–1190 s`).

Analisis utama difokuskan pada fase tunak (`t > 40 s`, `n = 115`) setelah memisahkan fase transien awal (`t <= 40 s`, `n = 5`), sedangkan data penuh (`n = 120`) disertakan sebagai pembanding pada statistik deskriptif.

## Struktur Direktori

```text
probstat/
├── data/
│   └── dataset.csv              # Dataset mentah 120 pengukuran suhu & error
├── script/
│   ├── analisis.py              # Skrip utama analisis statistika & visualisasi
│   └── requirements.txt         # Daftar dependensi Python langsung
├── output/
│   ├── hasil_analisis.xlsx      # Workbook hasil seluruh tahap (9 sheet)
│   └── fig_01_*.png ... fig_10_*.png  # 10 grafik PNG 300 dpi
├── tahap2.md                    # Prompt revisi laporan Tahap 2 (berisi ringkasan angka Tahap 1)
└── README.md
```

## Konstanta & Parameter Analisis

- `ALPHA = 0.05` (tingkat signifikansi, CI 95%)
- `SIGMA0 = 5.0` °C (batas presisi = 5% rentang 0–100 °C, sama dengan batas RMSE; uji sisi kiri $H_0: \sigma^2 \ge 25$ vs $H_1: \sigma^2 < 25$)
- `LANGKAH_SUBSAMPEL = 5` (uji t berpasangan ulang pada subsampel 1 data tiap 50 s, `n = 23`, dengan 5 pilihan titik awal)
- `TOLERANSI = 2.0` °C (batas kesesuaian pengukuran $|e| \le 2.0\text{ °C}$)
- `TRANSIEN_MAX_T = 40` s (pemisah fase transien `t <= 40 s` dengan `n = 5` dan tunak `t > 40 s` dengan `n = 115`)
- `K_KELAS = 8` (jumlah kelas berpeluang sama pada uji normalitas Goodness of Fit $\chi^2$)
- `RENTANG_SKALA = 100.0` °C (rentang skala acuan untuk perhitungan RMSE relatif)
- `N_BOOT = 10000`, `SEED_BOOT = 42` (resampling bootstrap SK 95% RMSE, `np.random.default_rng(42)`, metode persentil)
- `PANJANG_BLOK = 5` (panjang blok moving block bootstrap = 50 s, sama dengan jarak subsampel Tahap 3)
- Median suhu standar pada fase tunak: `49.55 °C` (rentang `rendah <= 49.55 °C`, `n = 58`; `tinggi > 49.55 °C`, `n = 57`)

## Alur Tahapan Analisis (`script/analisis.py`)

0. **Tahap 0 — Persiapan & Validasi Data (`Tahap0_Persiapan`)**: validasi 120 baris dan kecocokan error terhitung `rangkaian - standar` terhadap kolom CSV, pelabelan `fase` dan `rentang_suhu`, serta pemeriksaan titik `|z| > 3` dengan dua basis mean/SD (data penuh `n = 120` dan data tunak `n = 115`).
1. **Tahap 1 — Statistik Deskriptif (`Tahap1_Deskriptif`)**: mean, median, Q1, Q3, IQR, simpangan baku (`ddof=1`), min, maks, `|e|` maks, RMSE (°C dan % skala), porsi bias $\bar{e}^2/\text{RMSE}^2$, dan autokorelasi lag-1 untuk data tunak (`n = 115`) dan penuh (`n = 120`), serta matriks korelasi 3×3 error (`n = 115`).
2. **Tahap 2 — Uji Normalitas Goodness of Fit $\chi^2$ (`Tahap2_Normalitas`)**: pengujian distribusi normal per rangkaian dengan `k = 8` kelas berpeluang sama ($E_i = 14.375$, derajat kebebasan $\nu = k - 1 - 2 = 5$). Tabel rincian 8 kelas (batas kelas, $O_i$, $E_i$, kontribusi $\chi^2$) ikut diekspor, dan skrip memeriksa bahwa jumlah kontribusinya sama dengan statistik uji.
3. **Tahap 3 — Akurasi / Bias (`Tahap3_Akurasi`)**: CI 95% rata-rata error dan uji t berpasangan dua sisi ($H_0: \mu_D = 0$), terverifikasi dengan `scipy.stats.ttest_rel`, ditambah uji t berpasangan ulang pada subsampel 1 data tiap 50 s (`n = 23`, 5 titik awal) sebagai pemeriksaan pengaruh autokorelasi.
4. **Tahap 4 — Presisi & RMSE (`Tahap4_Presisi`)**: CI 95% variansi ($\sigma^2$) dan simpangan baku ($\sigma$), uji $\chi^2$ satu sisi kiri ($H_0: \sigma^2 \ge 25$, $H_1: \sigma^2 < 25$), uji F dua sisi antar-pasangan (indikatif) beserta SK 95% rasio variansi $\sigma_a^2/\sigma_b^2$ dan rasio simpangan baku $\sigma_a/\sigma_b$, serta perbandingan RMSE dengan batas 5% rentang skala. Ketidakpastian RMSE dihitung dengan tiga cara: SK 95% bootstrap standar, SK 95% moving block bootstrap (`L = 5`, untuk autokorelasi), dan uji t satu sampel pada $e^2$ terhadap $\text{MSE}_0 = 25\text{ °C}^2$ (dua sisi dan satu sisi kiri, SK 95% $\overline{e^2}$ ditransformasi ke skala RMSE).
5. **Tahap 5 — Perbandingan Rangkaian (`Tahap5_ANOVA`)**: ANOVA dua jalur tanpa pengulangan (`rangkaian` sebagai faktor utama, `waktu` sebagai blok), terverifikasi dengan `statsmodels.stats.anova.anova_lm`, dilanjutkan uji Tukey HSD manual berbasis $MS_{\text{error}}$ dan $df_{\text{error}}$. Ditambah perbandingan pada metrik akurasi $|e|$ dan $e^2$ (ANOVA dua jalur) beserta uji Tukey HSD pada $|e|$, karena ANOVA pada $e$ hanya menguji beda bias. Tabel ANOVA lengkap (SS, db, MS, F, F kritis, p) untuk $|e|$ dan $e^2$ dihitung manual dan dicocokkan dengan statsmodels.
6. **Tahap 6 — Pengaruh Rentang Suhu (`Tahap6_RentangSuhu`)**: uji t Welch dua sisi antara suhu `rendah` dan `tinggi` beserta derajat kebebasan Welch–Satterthwaite, terverifikasi dengan `scipy.stats.ttest_ind(..., equal_var=False)`, dilengkapi simpangan baku, variansi, rasio variansi F, dan p uji F dua sisi per rentang suhu, serta regresi linear biasa (kuadrat terkecil) $e$ terhadap suhu standar (linear dan kuadratik) untuk menguji error gain.
7. **Tahap 7 — Kesesuaian Toleransi (`Tahap7_Kesesuaian`)**: proporsi lolos $|e| \le 2.0\text{ °C}$ beserta CI 95% dan uji kontingensi 3×2.
8. **Tahap 8 — Ringkasan & Keterbatasan (`Tahap8_Ringkasan`)**: tabel ringkasan seluruh uji, urutan deskriptif rangkaian berbasis RMSE/SD/|bias| (tidak diuji statistik), serta evaluasi dinamis asumsi yang tidak terpenuhi.

Di akhir eksekusi, skrip mencetak ringkasan tabel Markdown (koma desimal, siap salin ke laporan) untuk tabel tambahan Tahap 2, 4, 5, dan 6, lalu menjalankan *regression check*: bias, s, RMSE, $\chi^2$ normalitas, F ANOVA $e$, q Tukey, t/p Welch, serta F/p ANOVA $|e|$ dan $e^2$ dibandingkan dengan angka laporan (`BASELINE` di skrip). Jika ada yang berubah, skrip berhenti dengan `AssertionError`.

## Daftar Output

- `output/hasil_analisis.xlsx`: 9 sheet (`Tahap0_Persiapan` s.d. `Tahap8_Ringkasan`).
- 10 grafik PNG 300 dpi di `output/`:
  1. `fig_01_suhu_vs_waktu.png` — Suhu standar & 3 rangkaian vs waktu (`n = 120`, area transien diarsir)
  2. `fig_02_error_vs_waktu.png` — Error vs waktu pada fase tunak (`t > 40 s`) beserta batas `±2.0 °C`
  3. `fig_03_histogram_normal.png` — Histogram error tunak per rangkaian dan kurva normal
  4. `fig_04_ci_bias.png` — Interval kepercayaan 95% rata-rata error (bias)
  5. `fig_05_boxplot_error.png` — Boxplot distribusi error per rangkaian (tunak)
  6. `fig_06_boxplot_rentang_suhu.png` — Boxplot error berdasarkan rentang suhu rendah vs tinggi
  7. `fig_07_proporsi_toleransi.png` — Persentase lolos toleransi `±2.0 °C` dan CI 95%
  8. `fig_08_scatter_vs_standar.png` — Sebaran suhu terukur rangkaian terhadap standar dengan garis `y = x`
  9. `fig_09_ci_abs_error.png` — Rata-rata $|e|$ dan SK 95% (distribusi t, `db = 114`) dengan anotasi angka
  10. `fig_10_ci_bias_abs_gabungan.png` — Dua panel: (a) rata-rata error/bias dan (b) rata-rata $|e|$/akurasi, masing-masing dengan SK 95%

## Instalasi & Cara Menjalankan

### Menggunakan `uv` (Disarankan)

```powershell
uv venv
uv pip install -r script/requirements.txt
```

### Menggunakan `pip`

```powershell
python -m venv .venv
.venv\Scripts\pip install -r script/requirements.txt
```

### Eksekusi Skrip

Path di dalam `script/analisis.py` bersifat relatif terhadap lokasi file (`Path(__file__).resolve().parent.parent`), sehingga skrip dapat dijalankan dari direktori mana pun:

```powershell
# Dari root proyek
.venv\Scripts\python.exe script\analisis.py

# Atau dari dalam folder script/
cd script
..\.venv\Scripts\python.exe analisis.py
```

## Ringkasan Hasil Utama & Keterbatasan

- **Fase Transien**: Dengan mean/SD data penuh (`n = 120`), 7 titik $|z| > 3$ semuanya di fase transien (`Rangkaian I` `t = 0–40 s`, `Rangkaian III` `t = 0–10 s`; `Rangkaian II` tidak ada). Dengan mean/SD data tunak (`n = 115`), `Rangkaian III` juga punya dua titik $|z| > 3$ di fase tunak (`t = 470 s`, $z = -3.41$; `t = 810 s`, $z = +3.01$). Pemotongan `t <= 40 s` dibenarkan oleh respons termal awal, bukan oleh skor-z.
- **Akurasi, Presisi, & Kesesuaian (Tunak, `n = 115`)**:
  - **Bias**: ketiga rangkaian menolak $H_0: \mu_D = 0$ pada uji t berpasangan (`n = 115`; Rangkaian I $p = 0.0448$, II dan III $p < 0.0001$). Uji ulang pada subsampel 1 data tiap 50 s (`n = 23`): bias `Rangkaian I` tidak signifikan ($p = 0.4789$; `0.17–0.59` pada 5 titik awal), sedangkan `II` dan `III` tetap signifikan pada semua titik awal.
  - **Presisi ($\sigma_0 = 5$ °C, uji sisi kiri)**: ketiga rangkaian terbukti $\sigma < 5$ °C ($\chi^2 = 74.82$, $69.59$, $34.76$; $p = 0.0017$, $0.0003$, $< 0.0001$). CI 95% σ (berbasis χ²): I `[3.59, 4.65]`, II `[3.46, 4.49]`, III `[2.44, 3.17]` °C.
  - **RMSE ≤ 5% (dibandingkan langsung)**: `Rangkaian I` `4.11%` dan `Rangkaian III` `3.63%` memenuhi, `Rangkaian II` `5.02%` tidak memenuhi (5.02% > 5%).
  - **Ketidakpastian RMSE**: SK 95% bootstrap standar / moving block bootstrap: I `[3.57, 4.66]` / `[3.33, 4.76]`%, II `[4.36, 5.67]` / `[3.87, 5.85]`%, III `[3.17, 4.11]` / `[3.00, 4.30]`%. Uji t satu sisi kiri pada $e^2$ ($H_1: \mu_{e^2} < 25$): I $p = 0.0003$ dan III $p < 0.0001$ (terbukti RMSE < 5%), II $p = 0.5185$. Batas 5% masuk dalam SK Rangkaian II pada ketiga metode, jadi data tidak cukup untuk memastikan II melampaui atau memenuhi batas; I dan III memenuhi dengan seluruh SK di bawah 5%.
  - **Normalitas $\chi^2$**: ditolak pada ketiga rangkaian (`α = 0.05`).
  - **ANOVA & Tukey HSD**: Rata-rata error berbeda signifikan antar-rangkaian ($F = 42.7918$, $p < 0.0001$); `Rangkaian I` (`+0.7665 °C`) berbeda signifikan dari `Rangkaian II` (`-3.1666 °C`) dan `Rangkaian III` (`-2.3727 °C`), sedangkan `Rangkaian II` vs `III` tidak berbeda signifikan ($p = 0.1835$).
  - **Presisi (Uji F indikatif)**: `Rangkaian III` memiliki simpangan baku terkecil (`2.7611 °C`) dan berbeda signifikan terhadap `Rangkaian I` (`4.0506 °C`, $p = 0.0001$) maupun `Rangkaian II` (`3.9065 °C`, $p = 0.0003$). SK 95% rasio σ: I/II `[0.86, 1.25]` (memuat 1), I/III `[1.22, 1.76]`, II/III `[1.18, 1.70]`.
  - **Akurasi ($|e|$, $e^2$)**: ANOVA dua jalur signifikan ($|e|$: $F = 4.3424$, $p = 0.0141$; $e^2$: $F = 5.5732$, $p = 0.0043$; blok waktu tidak signifikan pada keduanya). SK 95% rata-rata $|e|$: I `[2.80, 3.73]`, II `[3.39, 4.53]`, III `[2.59, 3.36]` °C; SK III dan II tidak tumpang tindih (selisih 0.03 °C). Tukey HSD pada $|e|$: hanya `Rangkaian II` vs `III` yang berbeda ($p = 0.0125$; rata-rata $|e|$ 3.96 vs 2.97 °C), sedangkan I–II ($p = 0.1092$) dan I–III ($p = 0.6751$) tidak berbeda. Jadi `Rangkaian III` lebih akurat daripada `II`, dan `I` tidak berbeda dari keduanya.
  - **Rentang Suhu (Welch)**: Pengaruh rentang suhu signifikan pada `Rangkaian I` ($p < 0.0001$) dan `Rangkaian III` ($p = 0.0108$), namun tidak signifikan pada `Rangkaian II` ($p = 0.0873$). Rentang rendah/tinggi identik dengan paruh waktu kedua/pertama, sehingga efek suhu tercampur dengan drift waktu. Rasio variansi rendah/tinggi: I `0.60` ($p = 0.058$), II `0.65` ($p = 0.105$), III `1.02` ($p = 0.955$).
  - **Regresi linear $e$ terhadap suhu standar (kuadrat terkecil)**: slope `Rangkaian I` $-0.2297$ °C/°C (CI `[-0.2810, -0.1785]`, $p < 0.0001$, gain $0.77$, $R^2 = 0.41$, suku kuadrat $p = 0.0099$), `Rangkaian II` $-0.1302$ (CI `[-0.1898, -0.0705]`, $p < 0.0001$, gain $0.87$, suku kuadrat $p < 0.0001$), `Rangkaian III` $-0.0405$ (CI `[-0.0854, 0.0044]`, $p = 0.0767$, gain $0.96$). Error gain terbukti pada I dan II, tidak pada III.
  - **Proporsi Lolos Toleransi (`±2.0 °C`)**: `Rangkaian I` `38.26%` (44/115), `Rangkaian II` `35.65%` (41/115), `Rangkaian III` `35.65%` (41/115); uji kontingensi 3×2 tidak signifikan ($\chi^2 = 0.2250$, $p = 0.8936$).
- **Urutan (deskriptif)**: Karena proporsi lolos tidak berbeda signifikan, urutan mengacu pada metrik kesalahan (`RMSE`, `SD`, `|bias|`). Selisih RMSE tidak diuji secara statistik, jadi urutan ini deskriptif:
  1. **Rangkaian III** — `RMSE = 3.6314 °C`, `SD = 2.7611 °C` (SD terkecil; uji F indikatif), bias `-2.3727 °C`, tanpa error gain yang signifikan sehingga cukup dikoreksi dengan BIAS.
  2. **Rangkaian I** — `RMSE = 4.1052 °C`, `SD = 4.0506 °C`, bias terkecil (`+0.7665 °C`), namun presisi rendah dan drift antar-rentang suhu paling besar.
  3. **Rangkaian II** — `RMSE = 5.0155 °C`, `SD = 3.9065 °C`, bias terbesar (`-3.1666 °C`), plus error gain dan kelengkungan yang signifikan.
- **Keterbatasan Metodologis**:
  1. Asumsi **normalitas** error tidak terpenuhi pada ketiga rangkaian ($\chi^2$: `p = 0.0032`, `0.0490`, dan `0.0440`).
  2. Asumsi **independensi observasi** tidak terpenuhi karena data berurutan waktu menunjukkan autokorelasi lag-1 yang signifikan pada ketiga rangkaian ($r_1 = 0.6855$, $0.3541$, dan $0.3445$; batas `±0.1828`). Selang kepercayaan dan nilai p menganggap data saling bebas, sehingga selang cenderung terlalu sempit dan nilai p terlalu kecil. Pemeriksaan yang dilakukan: uji t ulang pada subsampel tiap 50 s (bias) dan moving block bootstrap `L = 5` (SK RMSE). CI dan uji lain belum dikoreksi.
  3. **Uji F dua sisi** mengasumsikan sampel saling independen, padahal ketiga rangkaian diukur secara simultan/berpasangan pada waktu dan suhu standar yang sama sehingga hasilnya bersifat indikatif.
  4. **Urutan RMSE** antar-rangkaian tidak diuji secara statistik, sehingga hanya deskriptif (SK RMSE hanya membandingkan tiap rangkaian dengan batas 5%). Perbandingan akurasi yang diuji adalah ANOVA dan Tukey HSD pada $|e|$.
