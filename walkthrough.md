# Walkthrough — Analisis Data Probabilitas & Statistika (Modul 06)

## Ringkasan Deliverable

- **Skrip utama**: [analisis.py](file:///c:/Projects/TUBES/probstat/script/analisis.py) (dibuat oleh worker `coder` pada Gemini 4 Hydrogen High, direview & diverifikasi koordinator)
- **Dataset**: [dataset.csv](file:///c:/Projects/TUBES/probstat/data/dataset.csv) (dipindah dari root ke `data/dataset.csv`)
- **Excel hasil**: [hasil_analisis.xlsx](file:///c:/Projects/TUBES/probstat/output/hasil_analisis.xlsx) (9 sheet: `Tahap0_Persiapan` s.d. `Tahap8_Ringkasan`)
- **8 Grafik PNG (300 dpi)**:
  1. [fig_01_suhu_vs_waktu.png](file:///c:/Projects/TUBES/probstat/output/fig_01_suhu_vs_waktu.png)
  2. [fig_02_error_vs_waktu.png](file:///c:/Projects/TUBES/probstat/output/fig_02_error_vs_waktu.png)
  3. [fig_03_histogram_normal.png](file:///c:/Projects/TUBES/probstat/output/fig_03_histogram_normal.png)
  4. [fig_04_ci_bias.png](file:///c:/Projects/TUBES/probstat/output/fig_04_ci_bias.png)
  5. [fig_05_boxplot_error.png](file:///c:/Projects/TUBES/probstat/output/fig_05_boxplot_error.png)
  6. [fig_06_boxplot_rentang_suhu.png](file:///c:/Projects/TUBES/probstat/output/fig_06_boxplot_rentang_suhu.png)
  7. [fig_07_proporsi_toleransi.png](file:///c:/Projects/TUBES/probstat/output/fig_07_proporsi_toleransi.png)
  8. [fig_08_scatter_vs_standar.png](file:///c:/Projects/TUBES/probstat/output/fig_08_scatter_vs_standar.png)

---

## Hasil Verifikasi

| Aspek | Hasil |
|---|---|
| Eksekusi lintas direktori (path relatif) | Lulus (`EXIT=0`) dari root `probstat/`, `probstat/script/`, dan `probstat/output/` via `.venv/Scripts/python.exe` |
| Validasi CSV & error | 120 baris (`t = 0–1190 s`), `thousands=","` terbaca benar, selisih `e = rangkaian − standar` vs kolom error CSV `< 1e-9` |
| Verifikasi Tahap 3 (`scipy.stats.ttest_rel`) | Selisih `t` dan `p` = `0.0` |
| Verifikasi Tahap 5 (`statsmodels.anova_lm(typ=2)`) | Selisih maksimum `SS`, `F`, `p` = `1.32e-11`; Tukey HSD manual (`MS_error = 11.6251`, `df = 228`, `studentized_range`), tanpa `pairwise_tukeyhsd` |
| Verifikasi Tahap 6 (`ttest_ind(..., equal_var=False)`) | Selisih `t` dan `p` = `0.0`; df Welch–Satterthwaite ditampilkan |
| Verifikasi Tahap 7 (`chi2_contingency`) | Memakai `correction=False`, menampilkan tabel $O_{ij}$ dan $E_{ij}$ |
| Pemeriksaan Excel & 8 PNG | 9 sheet lengkap dengan pembulatan 4 desimal; seluruh 8 PNG terverifikasi 300 dpi dan diperiksa secara visual |

### Perbaikan yang Dilakukan Saat Review
1. **Peringkat objektif Tahap 8**: sebelumnya mengurutkan berdasarkan proporsi lolos meskipun Kontingensi 3×2 menghasilkan `Terima H0` ($p = 0.8936$). Diperbaiki agar proporsi lolos hanya dipakai bila uji kontingensi signifikan; jika tidak, peringkat mengikuti hasil uji signifikan + RMSE/SD/|bias| (`1. Rangkaian III, 2. Rangkaian I, 3. Rangkaian II`). Kolom `Uji F Presisi`, `Tukey HSD`, dan `Kontingensi 3×2` ikut dilengkapi di tabel ringkasan.
2. **Format seragam Tukey HSD (Tahap 5)**: ditambahkan tabel format uji hipotesis seragam (`H0`, `H1`, `Statistik Uji`, `Nilai Kritis`, `Nilai p`, `Keputusan`, `Interpretasi`) untuk ketiga pasangan.
3. **Skala sumbu-y Grafik 7**: diubah dari `0–112%` menjadi dinamis (`0–62%`) sehingga batang 35–38% dan error bar CI 95% terbaca jelas.

### Perbaikan Audit (2026-12-04)
1. **σ₀ uji presisi**: `SIGMA0` 1.0 → 5.0 °C (5% rentang 0–100 °C, sama dengan batas RMSE), dan arah uji dibalik ke sisi kiri ($H_0: \sigma^2 \ge 25$, $H_1: \sigma^2 < 25$). Gagal menolak $H_0: \sigma \le 5$ tidak membuktikan presisi memenuhi batas.
2. **Tahap 1**: ditambah median, Q1, Q3, IQR, porsi bias, dan $n_{\text{eff}}$ (sebelumnya angka ini ada di laporan tetapi tidak dihasilkan skrip).
3. **Tahap 3**: ditambah nilai p bias terkoreksi autokorelasi ($n_{\text{eff}}$).
4. **Tahap 4**: CI 95% RMSE, σ, dan selisih RMSE dengan moving block bootstrap (blok 10, B = 10000).
5. **Tahap 5**: ANOVA dua jalur dan Friedman pada $|e|$ dan $e^2$ (akurasi), bukan hanya $e$ (bias).
6. **Tahap 6**: regresi $e$ terhadap suhu standar dengan SE HAC (uji error gain).
7. **Tahap 7**: uji Cochran's Q untuk proporsi lolos berpasangan.
8. **Tahap 0**: skor-z dihitung dengan basis data penuh dan data tunak.

---

## Interpretasi Hasil Analisis (Tunak $n = 115$, $\alpha = 0.05$, $\sigma_0 = 5.0\ ^\circ\text{C}$, Toleransi $\pm 2.0\ ^\circ\text{C}$)

- **Fase Transien (Tahap 0)**: dengan basis mean/SD $n = 120$, seluruh 7 titik $|z| > 3$ berada pada fase transien (Rangkaian I $t = 0\text{–}40\text{ s}$, Rangkaian III $t = 0\text{–}10\text{ s}$). Dengan basis tunak $n = 115$, Rangkaian III juga punya titik $|z| > 3$ di fase tunak ($t = 470$ dan $810\text{ s}$). Pemisahan $t > 40\text{ s}$ dibenarkan oleh respons termal awal, bukan oleh skor-z. Median suhu standar tunak adalah $49.55\ ^\circ\text{C}$ ($n_{\text{rendah}} = 58$, $n_{\text{tinggi}} = 57$).
- **Statistik Deskriptif (Tahap 1)**:
  - **Rangkaian III**: mean $-2.3727\ ^\circ\text{C}$, SD $2.7611\ ^\circ\text{C}$, RMSE $3.6314\ ^\circ\text{C}$ ($3.6314\%$ rentang $100\ ^\circ\text{C}$), $r_1 = 0.3445$.
  - **Rangkaian I**: mean $+0.7665\ ^\circ\text{C}$, SD $4.0506\ ^\circ\text{C}$, RMSE $4.1052\ ^\circ\text{C}$ ($4.1052\%$), $r_1 = 0.6855$.
  - **Rangkaian II**: mean $-3.1666\ ^\circ\text{C}$, SD $3.9065\ ^\circ\text{C}$, RMSE $5.0155\ ^\circ\text{C}$ ($5.0155\%$), $r_1 = 0.3541$.
  - Korelasi error antar-rangkaian ($n = 115$): I–II $= 0.1751$, I–III $= 0.2600$, II–III $= -0.1170$.
- **Normalitas $\chi^2$ (Tahap 2, $k = 8, \nu = 5$, kritis $11.0705$)**: ketiga rangkaian **Tolak $H_0$** (I: $\chi^2 = 17.8000, p = 0.0032$; II: $\chi^2 = 11.1217, p = 0.0490$; III: $\chi^2 = 11.4000, p = 0.0440$). Error tidak berdistribusi normal.
- **Akurasi / Bias (Tahap 3, $df = 114$)**: ketiga rangkaian **Tolak $H_0$** ($\mu_D = 0$), artinya semuanya memiliki bias sistematis signifikan — I $+0.7665\ ^\circ\text{C}$ (CI $[0.0183, 1.5148]$, $p = 0.0448$), II $-3.1666\ ^\circ\text{C}$ (CI $[-3.8883, -2.4450]$, $p < 0.0001$), III $-2.3727\ ^\circ\text{C}$ (CI $[-2.8828, -1.8626]$, $p < 0.0001$). Setelah koreksi autokorelasi ($n_{\text{eff}}$), bias I tidak lagi signifikan ($p = 0.3909$), II dan III tetap signifikan.
- **Presisi (Tahap 4, $\sigma_0 = 5.0\ ^\circ\text{C}$, sisi kiri)**: ketiga rangkaian **Tolak $H_0$** ($\sigma^2 \ge 25$; $\chi^2 = 74.82, 69.59, 34.76$; $p = 0.0017, 0.0003, < 0.0001$), jadi $\sigma < 5\ ^\circ\text{C}$ terbukti. RMSE block bootstrap: I $[3.35, 4.71]\%$ dan III $[2.92, 4.33]\%$ memenuhi $\le 5\%$; II $[3.69, 5.92]\%$ tidak dapat diputuskan. Uji $F$ indikatif menunjukkan variansi Rangkaian III lebih kecil signifikan daripada I ($F = 2.1521, p = 0.0001$) dan II ($F = 2.0017, p = 0.0003$), sedangkan I dan II tidak berbeda signifikan ($F = 1.0751, p = 0.6996$).
- **ANOVA Dua Jalur & Tukey HSD (Tahap 5)**: Faktor Rangkaian signifikan ($F = 42.7918, p < 0.0001$) dan Blok Waktu signifikan ($F = 1.3799, p = 0.0211$, pemblokan efektif). Tukey HSD manual ($q_{\text{kritis}} = 3.3363, \text{HSD} = 1.0608\ ^\circ\text{C}$): Rangkaian I berbeda signifikan dari II ($+3.9331\ ^\circ\text{C}$) dan III ($+3.1392\ ^\circ\text{C}$), sedangkan II dan III tidak berbeda signifikan ($-0.7939\ ^\circ\text{C}, p = 0.1835$).
- **Pengaruh Rentang Suhu — Uji Welch (Tahap 6)**: Rangkaian I mengalami pergeseran error paling ekstrem antara suhu rendah ($+2.7555\ ^\circ\text{C}$) dan suhu tinggi ($-1.2574\ ^\circ\text{C}$, $t = 6.0830, df = 105.54, p < 0.0001$) — ini menjelaskan mengapa bias rata-rata I tampak kecil (error positif dan negatif saling meniadakan). Rangkaian III juga berbeda signifikan ($-1.7271$ vs $-3.0296\ ^\circ\text{C}$, $p = 0.0108$), sedangkan Rangkaian II tidak berbeda signifikan ($-2.5476$ vs $-3.7965\ ^\circ\text{C}$, $p = 0.0873$).
- **Kesesuaian Toleransi $\pm 2.0\ ^\circ\text{C}$ (Tahap 7)**: tingkat kelolosan rendah di ketiga rangkaian — I $38.26\%$ ($44/115$), II $35.65\%$ ($41/115$), III $35.65\%$ ($41/115$). Uji kontingensi 3×2 menghasilkan **Terima $H_0$** ($\chi^2 = 0.2250, p = 0.8936$), sehingga kelolosan ketiganya setara secara statistik.

### Peringkat (Tahap 8, deskriptif: CI selisih RMSE semua pasangan memuat 0)
1. **Rangkaian III** — RMSE terendah ($3.6314\ ^\circ\text{C}$), SD terkecil ($\sigma = 2.7611\ ^\circ\text{C}$, uji $F$ indikatif $p \le 0.0003$), kelolosan toleransi setara secara statistik ($p = 0.8936$). Bias negatifnya relatif konsisten sehingga paling mudah dikoreksi dengan kalibrasi offset.
2. **Rangkaian I** — bias keseluruhan terkecil secara signifikan (Tukey HSD), RMSE kedua ($4.1052\ ^\circ\text{C}$), namun presisi terburuk ($\sigma = 4.0506\ ^\circ\text{C}$) dan drift suhu paling besar (Welch $t = 6.0830, p < 0.0001$).
3. **Rangkaian II** — RMSE terburuk ($5.0155\ ^\circ\text{C}$), bias terbesar ($-3.1666\ ^\circ\text{C}$), presisi setara Rangkaian I ($p = 0.6996$).

### Keterbatasan (Asumsi yang Tidak Terpenuhi)
1. **Normalitas error (Tahap 2)**: ditolak pada ketiga rangkaian ($p = 0.0032, 0.0490, 0.0440$). Uji $t$ dan ANOVA tetap cukup tangguh karena $n = 115$ (CLT), tetapi uji $\chi^2$ variansi dan uji $F$ sensitif terhadap ketidaknormalan.
2. **Independensi observasi / autokorelasi lag-1 (Tahap 1)**: ketiganya melampaui batas $\pm 1.96/\sqrt{115} = \pm 0.1828$ (I: $r_1 = 0.6855$, II: $r_1 = 0.3541$, III: $r_1 = 0.3445$), sehingga galat baku aktual cenderung lebih besar dari asumsi i.i.d.
3. **Keberpasangan data pada uji $F$ (Tahap 4)**: sampel ketiga rangkaian diukur serentak pada waktu sama (tidak independen), sehingga hasil uji $F$ hanya bersifat indikatif.
