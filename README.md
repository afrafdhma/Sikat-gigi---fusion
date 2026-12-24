# Sikat Gigi Elektrik — Fusion 360

Model 3D sikat gigi elektrik realistis di **Autodesk Fusion 360** (terinspirasi dari siluet Pepsodent PROVIBE) lengkap dengan komponen elektronik internal, mekanisme gear spur involute 3 tingkat, file `.f3d` siap pakai, dan firmware **ESP32-C3 Super Mini**.

## Isi Repository

| File / Folder | Keterangan |
|---|---|
| `Sikat_Gigi_Elektrik_Full.f3d` | File arsip **Fusion 360** lengkap (siap langsung dibuka) |
| `sikat_gigi_elektrik_full/sikat_gigi_elektrik_full.py` | Script Python Fusion 360 API untuk membangun ulang model lengkap |
| `sikat_gigi_elektrik_full/sikat_gigi_elektrik_full.manifest` | Manifest script Fusion 360 |
| `esp32_c3_sikat_gigi.ino` | Firmware ESP32-C3 (On/Off, 3 mode PWM, auto-off 2 menit) |

## Spesifikasi Mekanisme & Komponen

- **Gear train:** Spur involute, modul `1.0 mm`, sudut tekan `20°`, 3 tingkat (`12T → 24T/12T → 24T/12T → 24T`, rasio `8:1`)
- **Konversi gerak:** Pin eksentrik `R = 2.0 mm` (scotch-yoke) → batang penggerak `±2.0 mm` → tuas kepala sikat `L = 5.0 mm` → osilasi **`±23.58°`** (searah sumbu bulu sikat)
- **Toleransi 3D print:** `0.25 mm`
- **Casing:** 2 bagian (depan–belakang) oval mulus putih mutiara, grip karet berusuk anti-selip, tutup baterai bawah, 4 sekrup M2, dan jendela belakang transparan
- **Elektronik internal:** 2× 18650 (seri) + box baterai, BMS 2S, Charger 2S USB-C, Buck Converter mini 5 V, ESP32-C3 Super Mini, Driver Motor DRV8833, Motor DC N20 6 V (~3000 RPM), tombol power, 5 LED indikator vertikal, & jalur kabel

## Diagram Wiring

```mermaid
flowchart LR
    USB["Charger 2S USB-C"] --> BMS["BMS 2S"]
    BAT["2x 18650 Seri (7.4-8.4V)"] <--> BMS
    BMS -->|"7.4-8.4V"| BUCK["Buck Converter Mini 5V"]
    BMS -->|"7.4-8.4V (VM)"| DRV["DRV8833 Motor Driver"]
    BUCK -->|"5V"| ESP["ESP32-C3 Super Mini"]
    ESP -->|"GPIO 2 (PWM AIN1)"| DRV
    ESP -->|"GPIO 3 (AIN2)"| DRV
    ESP -->|"GPIO 4 (SLEEP)"| DRV
    DRV -->|"OUT1/OUT2"| MOT["Motor DC N20 6V"]
    BTN["Tombol Power"] -->|"GPIO 5 -> GND"| ESP
    ESP -->|"GPIO 6, 7, 8, 10"| LED["LED Mode & Status (+ Resistor 220Ω)"]
```

## Cara Menggunakan

1. **Langsung buka model:** Double-click atau buka **`Sikat_Gigi_Elektrik_Full.f3d`** di Fusion 360.
2. **Atau jalankan script dari nol:**
   - Buka dokumen baru **Hybrid / Assembly** di Fusion 360 (**File → New Design**).
   - **Utilities → Scripts and Add-Ins → `+` → Script or add-in from device**, pilih folder `sikat_gigi_elektrik_full`, lalu klik **Run**.
3. **Upload firmware:** Buka `esp32_c3_sikat_gigi.ino` di Arduino IDE, pilih board **ESP32C3 Dev Module**, lalu upload.
