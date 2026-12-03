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

---

## Interpretasi Hasil Analisis (Tunak $n = 115$, $\alpha = 0.05$, $\sigma_0 = 1.0\ ^\circ\text{C}$, Toleransi $\pm 2.0\ ^\circ\text{C}$)

- **Justifikasi Transien (Tahap 0, $n = 120$)**: seluruh 7 titik ekstrem dengan $|z| > 3$ berada pada fase transien ($t \le 40\text{ s}$: Rangkaian I pada $t = 0\text{–}40\text{ s}$, Rangkaian III pada $t = 0\text{–}10\text{ s}$). Pemisahan $t > 40\text{ s}$ ($n = 115$) terjustifikasi secara statistik. Median suhu standar tunak adalah $49.55\ ^\circ\text{C}$ ($n_{\text{rendah}} = 58$, $n_{\text{tinggi}} = 57$).
- **Statistik Deskriptif (Tahap 1)**:
  - **Rangkaian III**: mean $-2.3727\ ^\circ\text{C}$, SD $2.7611\ ^\circ\text{C}$, RMSE $3.6314\ ^\circ\text{C}$ ($3.6314\%$ rentang $100\ ^\circ\text{C}$), $r_1 = 0.3445$.
  - **Rangkaian I**: mean $+0.7665\ ^\circ\text{C}$, SD $4.0506\ ^\circ\text{C}$, RMSE $4.1052\ ^\circ\text{C}$ ($4.1052\%$), $r_1 = 0.6855$.
  - **Rangkaian II**: mean $-3.1666\ ^\circ\text{C}$, SD $3.9065\ ^\circ\text{C}$, RMSE $5.0155\ ^\circ\text{C}$ ($5.0155\%$), $r_1 = 0.3541$.
  - Korelasi error antar-rangkaian ($n = 115$): I–II $= 0.1751$, I–III $= 0.2600$, II–III $= -0.1170$.
- **Normalitas $\chi^2$ (Tahap 2, $k = 8, \nu = 5$, kritis $11.0705$)**: ketiga rangkaian **Tolak $H_0$** (I: $\chi^2 = 17.8000, p = 0.0032$; II: $\chi^2 = 11.1217, p = 0.0490$; III: $\chi^2 = 11.4000, p = 0.0440$). Error tidak berdistribusi normal.
- **Akurasi / Bias (Tahap 3, $df = 114$)**: ketiga rangkaian **Tolak $H_0$** ($\mu_D = 0$), artinya semuanya memiliki bias sistematis signifikan — I $+0.7665\ ^\circ\text{C}$ (CI $[0.0183, 1.5148]$, $p = 0.0448$), II $-3.1666\ ^\circ\text{C}$ (CI $[-3.8883, -2.4450]$, $p < 0.0001$), III $-2.3727\ ^\circ\text{C}$ (CI $[-2.8828, -1.8626]$, $p < 0.0001$).
- **Presisi (Tahap 4, $\sigma_0 = 1.0\ ^\circ\text{C}$)**: ketiga rangkaian **Tolak $H_0$** ($\sigma^2 \le 1.0$, semua $p < 0.0001$). Uji $F$ indikatif menunjukkan variansi Rangkaian III lebih kecil signifikan daripada I ($F = 2.1521, p = 0.0001$) dan II ($F = 2.0017, p = 0.0003$), sedangkan I dan II tidak berbeda signifikan ($F = 1.0751, p = 0.6996$).
- **ANOVA Dua Jalur & Tukey HSD (Tahap 5)**: Faktor Rangkaian signifikan ($F = 42.7918, p < 0.0001$) dan Blok Waktu signifikan ($F = 1.3799, p = 0.0211$, pemblokan efektif). Tukey HSD manual ($q_{\text{kritis}} = 3.3363, \text{HSD} = 1.0608\ ^\circ\text{C}$): Rangkaian I berbeda signifikan dari II ($+3.9331\ ^\circ\text{C}$) dan III ($+3.1392\ ^\circ\text{C}$), sedangkan II dan III tidak berbeda signifikan ($-0.7939\ ^\circ\text{C}, p = 0.1835$).
- **Pengaruh Rentang Suhu — Uji Welch (Tahap 6)**: Rangkaian I mengalami pergeseran error paling ekstrem antara suhu rendah ($+2.7555\ ^\circ\text{C}$) dan suhu tinggi ($-1.2574\ ^\circ\text{C}$, $t = 6.0830, df = 105.54, p < 0.0001$) — ini menjelaskan mengapa bias rata-rata I tampak kecil (error positif dan negatif saling meniadakan). Rangkaian III juga berbeda signifikan ($-1.7271$ vs $-3.0296\ ^\circ\text{C}$, $p = 0.0108$), sedangkan Rangkaian II tidak berbeda signifikan ($-2.5476$ vs $-3.7965\ ^\circ\text{C}$, $p = 0.0873$).
- **Kesesuaian Toleransi $\pm 2.0\ ^\circ\text{C}$ (Tahap 7)**: tingkat kelolosan rendah di ketiga rangkaian — I $38.26\%$ ($44/115$), II $35.65\%$ ($41/115$), III $35.65\%$ ($41/115$). Uji kontingensi 3×2 menghasilkan **Terima $H_0$** ($\chi^2 = 0.2250, p = 0.8936$), sehingga kelolosan ketiganya setara secara statistik.

### Peringkat Objektif (Tahap 8)
1. **Rangkaian III** — RMSE terendah ($3.6314\ ^\circ\text{C}$), presisi terbaik secara signifikan ($\sigma = 2.7611\ ^\circ\text{C}$, uji $F$ $p \le 0.0003$), kelolosan toleransi setara secara statistik ($p = 0.8936$). Bias negatifnya relatif konsisten sehingga paling mudah dikoreksi dengan kalibrasi offset.
2. **Rangkaian I** — bias keseluruhan terkecil secara signifikan (Tukey HSD), RMSE kedua ($4.1052\ ^\circ\text{C}$), namun presisi terburuk ($\sigma = 4.0506\ ^\circ\text{C}$) dan drift suhu paling besar (Welch $t = 6.0830, p < 0.0001$).
3. **Rangkaian II** — RMSE terburuk ($5.0155\ ^\circ\text{C}$), bias terbesar ($-3.1666\ ^\circ\text{C}$), presisi setara Rangkaian I ($p = 0.6996$).

### Keterbatasan (Asumsi yang Tidak Terpenuhi)
1. **Normalitas error (Tahap 2)**: ditolak pada ketiga rangkaian ($p = 0.0032, 0.0490, 0.0440$). Uji $t$ dan ANOVA tetap cukup tangguh karena $n = 115$ (CLT), tetapi uji $\chi^2$ variansi dan uji $F$ sensitif terhadap ketidaknormalan.
2. **Independensi observasi / autokorelasi lag-1 (Tahap 1)**: ketiganya melampaui batas $\pm 1.96/\sqrt{115} = \pm 0.1828$ (I: $r_1 = 0.6855$, II: $r_1 = 0.3541$, III: $r_1 = 0.3445$), sehingga galat baku aktual cenderung lebih besar dari asumsi i.i.d.
3. **Keberpasangan data pada uji $F$ (Tahap 4)**: sampel ketiga rangkaian diukur serentak pada waktu sama (tidak independen), sehingga hasil uji $F$ hanya bersifat indikatif.
