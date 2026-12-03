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
│   └── fig_01_*.png ... fig_08_*.png  # 8 grafik PNG 300 dpi
└── README.md
```

## Konstanta & Parameter Analisis

- `ALPHA = 0.05` (tingkat signifikansi, CI 95%)
- `SIGMA0 = 1.0` °C (batas acuan simpangan baku pada uji presisi satu sisi, $\sigma_0^2 = 1.0$)
- `TOLERANSI = 2.0` °C (batas kesesuaian pengukuran $|e| \le 2.0\text{ °C}$)
- `TRANSIEN_MAX_T = 40` s (pemisah fase transien `t <= 40 s` dengan `n = 5` dan tunak `t > 40 s` dengan `n = 115`)
- `K_KELAS = 8` (jumlah kelas berpeluang sama pada uji normalitas Goodness of Fit $\chi^2$)
- `RENTANG_SKALA = 100.0` °C (rentang skala acuan untuk perhitungan RMSE relatif)
- Median suhu standar pada fase tunak: `49.55 °C` (rentang `rendah <= 49.55 °C`, `n = 58`; `tinggi > 49.55 °C`, `n = 57`)

## Alur Tahapan Analisis (`script/analisis.py`)

0. **Tahap 0 — Persiapan & Validasi Data (`Tahap0_Persiapan`)**: validasi 120 baris dan kecocokan error terhitung `rangkaian - standar` terhadap kolom CSV, pelabelan `fase` dan `rentang_suhu`, serta pemeriksaan titik `|z| > 3` untuk justifikasi pemisahan fase transien.
1. **Tahap 1 — Statistik Deskriptif (`Tahap1_Deskriptif`)**: mean error, simpangan baku (`ddof=1`), min, maks, `|e|` maks, RMSE (°C dan % skala), autokorelasi lag-1 untuk data tunak (`n = 115`) dan penuh (`n = 120`), serta matriks korelasi 3×3 error (`n = 115`).
2. **Tahap 2 — Uji Normalitas Goodness of Fit $\chi^2$ (`Tahap2_Normalitas`)**: pengujian distribusi normal per rangkaian dengan `k = 8` kelas berpeluang sama ($E_i = 14.375$, derajat kebebasan $\nu = k - 1 - 2 = 5$).
3. **Tahap 3 — Akurasi / Bias (`Tahap3_Akurasi`)**: CI 95% rata-rata error dan uji t berpasangan dua sisi ($H_0: \mu_D = 0$), terverifikasi dengan `scipy.stats.ttest_rel`.
4. **Tahap 4 — Presisi (`Tahap4_Presisi`)**: CI 95% variansi ($\sigma^2$) dan simpangan baku ($\sigma$), uji $\chi^2$ satu sisi ($H_0: \sigma^2 \le 1.0$), serta uji F dua sisi antar-pasangan rangkaian (bersifat indikatif).
5. **Tahap 5 — Perbandingan Rangkaian (`Tahap5_ANOVA`)**: ANOVA dua jalur tanpa pengulangan (`rangkaian` sebagai faktor utama, `waktu` sebagai blok), terverifikasi dengan `statsmodels.stats.anova.anova_lm`, dilanjutkan uji Tukey HSD manual berbasis $MS_{\text{error}}$ dan $df_{\text{error}}$.
6. **Tahap 6 — Pengaruh Rentang Suhu (`Tahap6_RentangSuhu`)**: uji t Welch dua sisi antara suhu `rendah` dan `tinggi` beserta derajat kebebasan Welch–Satterthwaite, terverifikasi dengan `scipy.stats.ttest_ind(..., equal_var=False)`.
7. **Tahap 7 — Kesesuaian Toleransi (`Tahap7_Kesesuaian`)**: proporsi lolos $|e| \le 2.0\text{ °C}$ beserta CI 95% dan uji independensi tabel kontingensi 3×2.
8. **Tahap 8 — Ringkasan & Keterbatasan (`Tahap8_Ringkasan`)**: tabel ringkasan seluruh uji, peringkat objektif rangkaian, serta evaluasi dinamis asumsi yang tidak terpenuhi.

## Daftar Output

- `output/hasil_analisis.xlsx`: 9 sheet (`Tahap0_Persiapan` s.d. `Tahap8_Ringkasan`).
- 8 grafik PNG 300 dpi di `output/`:
  1. `fig_01_suhu_vs_waktu.png` — Suhu standar & 3 rangkaian vs waktu (`n = 120`, area transien diarsir)
  2. `fig_02_error_vs_waktu.png` — Error vs waktu pada fase tunak (`t > 40 s`) beserta batas `±2.0 °C`
  3. `fig_03_histogram_normal.png` — Histogram error tunak per rangkaian dan kurva normal
  4. `fig_04_ci_bias.png` — Interval kepercayaan 95% rata-rata error (bias)
  5. `fig_05_boxplot_error.png` — Boxplot distribusi error per rangkaian (tunak)
  6. `fig_06_boxplot_rentang_suhu.png` — Boxplot error berdasarkan rentang suhu rendah vs tinggi
  7. `fig_07_proporsi_toleransi.png` — Persentase lolos toleransi `±2.0 °C` dan CI 95%
  8. `fig_08_scatter_vs_standar.png` — Sebaran suhu terukur rangkaian terhadap standar dengan garis `y = x`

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

- **Justifikasi Transien**: Seluruh 7 titik dengan $|z| > 3$ berada pada fase transien (`t = 0–40 s`: `Rangkaian I` pada `0–40 s` dan `Rangkaian III` pada `0–10 s`).
- **Akurasi, Presisi, & Kesesuaian (Tunak, `n = 115`)**:
  - Ketiga rangkaian menolak $H_0$ pada uji bias ($\mu_D = 0$), uji presisi ($\sigma^2 \le 1.0$), dan uji normalitas $\chi^2$ (`α = 0.05`).
  - **ANOVA & Tukey HSD**: Rata-rata error berbeda signifikan antar-rangkaian ($F = 42.7918$, $p < 0.0001$); `Rangkaian I` (`+0.7665 °C`) berbeda signifikan dari `Rangkaian II` (`-3.1666 °C`) dan `Rangkaian III` (`-2.3727 °C`), sedangkan `Rangkaian II` vs `III` tidak berbeda signifikan ($p = 0.1835$).
  - **Presisi (Uji F indikatif)**: `Rangkaian III` memiliki simpangan baku terkecil (`2.7611 °C`) dan berbeda signifikan terhadap `Rangkaian I` (`4.0506 °C`, $p = 0.0001$) maupun `Rangkaian II` (`3.9065 °C`, $p = 0.0003$).
  - **Rentang Suhu (Welch)**: Pengaruh rentang suhu signifikan pada `Rangkaian I` ($p < 0.0001$) dan `Rangkaian III` ($p = 0.0108$), namun tidak signifikan pada `Rangkaian II` ($p = 0.0873$).
  - **Proporsi Lolos Toleransi (`±2.0 °C`)**: `Rangkaian I` `38.26%` (44/115), `Rangkaian II` `35.65%` (41/115), `Rangkaian III` `35.65%` (41/115); uji kontingensi 3×2 tidak signifikan ($p = 0.8936$).
- **Peringkat Objektif**: Karena proporsi lolos tidak berbeda signifikan pada uji kontingensi 3×2, pemeringkatan mengacu pada hasil uji yang signifikan dan metrik kesalahan (`RMSE`, `SD`, `|bias|`):
  1. **Rangkaian III** — `RMSE = 3.6314 °C`, `SD = 2.7611 °C` (presisi terbaik secara signifikan), bias `-2.3727 °C`.
  2. **Rangkaian I** — `RMSE = 4.1052 °C`, `SD = 4.0506 °C`, bias terkecil (`+0.7665 °C`), namun presisi rendah dan drift antar-rentang suhu paling besar.
  3. **Rangkaian II** — `RMSE = 5.0155 °C`, `SD = 3.9065 °C`, bias terbesar (`-3.1666 °C`).
- **Keterbatasan Metodologis**:
  1. Asumsi **normalitas** error tidak terpenuhi pada ketiga rangkaian ($\chi^2$: `p = 0.0032`, `0.0490`, dan `0.0440`).
  2. Asumsi **independensi observasi** tidak terpenuhi karena data berurutan waktu menunjukkan autokorelasi lag-1 yang signifikan pada ketiga rangkaian ($r_1 = 0.6855$, $0.3541$, dan $0.3445$; batas `±0.1828`).
  3. **Uji F dua sisi** mengasumsikan sampel saling independen, padahal ketiga rangkaian diukur secara simultan/berpasangan pada waktu dan suhu standar yang sama sehingga hasilnya bersifat indikatif.
