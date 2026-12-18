# Resultados completos

Generado desde los JSON de `data/`. Cada fila es una medida real; `-` = no registrado.

## 1. Inteligencia + velocidad por turno (Sistema Triple, contexto 14K y 45K)

### llama_64k_mtp

| Turno | Gen t/s | Prefill t/s | Tokens gen | Acept. MTP | Razon. (chars) | VRAM MiB | RAM GB | Validacion |
|---|---|---|---|---|---|---|---|---|
| T1_warmup1_off | 15.21 | 103.88 | 320 | 89.6% | 0 | 6906 | 21.46 | - |
| T2_warmup2_off | 14.22 | 65.57 | 320 | 89.0% | 0 | 6906 | 21.3 | - |
| T3_code_off | 15.74 | 110.27 | 500 | 87.8% | 0 | 6908 | 21.27 | node_check=False |
| T4_json_off | 13.63 | 110.3 | 55 | 87.5% | 0 | 6908 | 21.29 | json_strict=True |
| T5a_ruler14k_off | 19.34 | 110.23 | 171 | 97.5% | 0 | 6908 | 21.34 | ruler_pass=True |
| T5b_ruler14k_low | 21.08 | 111.49 | 203 | 95.4% | 70 | 6908 | 21.12 | ruler_pass=True |
| T6_antialuc_low | 11.42 | 109.03 | 700 | 76.1% | 1223 | 6908 | 21.27 | antialuc_pass=True |
| T7_plan_low | 12.3 | 110.36 | 550 | 83.1% | 665 | 6911 | 21.51 | - |
| T8a_bug_off | 14.14 | 29.51 | 420 | 78.3% | 0 | 6911 | 21.4 | bugs_found_of_3=3 |
| T8b_bug_low | 12.84 | 96.44 | 900 | 78.7% | 1712 | 6911 | 21.46 | bugs_found_of_3=3 |
| T8c_bug_high_iso | 13.36 | 102.82 | 881 | 71.3% | 1386 | 6911 | 21.51 | bugs_found_of_3=3 |
| T9_narrativa_low | 12.14 | 110.22 | 519 | 71.6% | 88 | 6911 | 21.52 | - |
| T10_posthigh_off | 12.23 | 111.1 | 450 | 71.8% | 0 | 6911 | 21.49 | node_check=False |

### llama_128k_mtp

| Turno | Gen t/s | Prefill t/s | Tokens gen | Acept. MTP | Razon. (chars) | VRAM MiB | RAM GB | Validacion |
|---|---|---|---|---|---|---|---|---|
| T1_warmup1_off | 14.54 | 36.3 | 320 | 91.7% | 0 | 6918 | 22.09 | - |
| T2_warmup2_off | 15.45 | 65.81 | 320 | 91.4% | 0 | 6918 | 22.14 | - |
| T3_code_off | 14.24 | 113.44 | 500 | 87.5% | 0 | 6922 | 22.2 | node_check=False |
| T4_json_off | 13.56 | 113.19 | 55 | 91.2% | 0 | 6920 | 22.2 | json_strict=True |
| T5a_ruler14k_off | 18.65 | 114.02 | 171 | 98.2% | 0 | 6922 | 22.24 | ruler_pass=True |
| T5b_ruler14k_low | 18.44 | 114.9 | 223 | 97.2% | 153 | 6920 | 22.24 | ruler_pass=True |
| T6_antialuc_low | 13.34 | 111.91 | 700 | 85.3% | 853 | 6922 | 22.3 | antialuc_pass=True |
| T7_plan_low | 12.9 | 113.59 | 464 | 87.8% | 380 | 6922 | 22.31 | - |
| T8a_bug_off | 13.51 | 27.93 | 420 | 79.4% | 0 | 6922 | 22.36 | bugs_found_of_3=3 |
| T8b_bug_low | 13.48 | 107.47 | 900 | 83.8% | 1506 | 6922 | 22.42 | bugs_found_of_3=3 |
| T8c_bug_high_iso | 14.01 | 99.37 | 1204 | 83.7% | 2081 | 6922 | 22.46 | bugs_found_of_3=3 |
| T9_narrativa_low | 13.39 | 112.98 | 524 | 80.1% | 306 | 6924 | 22.49 | - |
| T10_posthigh_off | 14.28 | 113.66 | 450 | 84.2% | 0 | 6928 | 22.5 | node_check=False |

## 2. Barrido inicial llama.cpp 128K/64K/32K (sin MTP y con MTP)

| Config | Motor | Cabeza | moe-cache | cpu-share | n-max | p-min | -t | Gen caliente t/s | Prefill t/s | Acept. MTP % | VRAM MiB | RAM GB | Estado |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1_ncmoe39_m1500_s090 | - | - | - | - | - | - | - | 10.17 | 57.54 | - | 6635 | 20.25 | OK |
| A2_ncmoe39_m1650_s090 | - | - | - | - | - | - | - | 10.05 | 90.49 | - | 6783 | 20.24 | OK |
| A3_cmoe_m1800_s090 | - | - | - | - | - | - | - | 10.53 | 91.21 | - | 6599 | 20.14 | OK |
| A4_cmoe_m1950_s090 | - | - | - | - | - | - | - | 11.23 | 88.44 | - | 6771 | 20.08 | OK |
| A_share_0.95_A4_cmoe_m1950_s090 | - | - | - | - | - | - | - | 11.58 | 92.0 | - | 6682 | 20.4 | OK |
| A_share_0.85_A4_cmoe_m1950_s090 | - | - | - | - | - | - | - | 12.43 | 97.04 | - | 6682 | 20.49 | OK |
| B_128k_m1650 | - | - | - | - | - | - | - | 10.84 | 88.32 | - | 6460 | 20.17 | OK |
| B_64k_m2300 | - | - | - | - | - | - | - | 11.22 | 87.75 | - | 6214 | 20.17 | OK |
| B_64k_m2600 | - | - | - | - | - | - | - | 11.24 | 89.97 | - | 6495 | 20.39 | OK |
| B_64k_m2800 | - | - | - | - | - | - | - | 11.56 | 77.82 | - | 6701 | 20.11 | OK |
| B_32k_m2800 | - | - | - | - | - | - | - | 11.57 | 75.51 | - | 6269 | 20.21 | OK |
| B_32k_m3050 | - | - | - | - | - | - | - | 11.32 | 80.82 | - | 6515 | 20.22 | OK |
| B_32k_m3250 | - | - | - | - | - | - | - | 12.61 | 97.27 | - | 6659 | 20.43 | OK |
| C_128k_mtp_m950_n2 | - | - | - | - | - | - | - | 17.81 | 95.49 | - | 6871 | 21.25 | OK |
| C_128k_mtp_m1150_n3 | - | - | - | - | - | - | - | 17.51 | 95.63 | - | 7067 | 21.4 | OK |
| C_64k_mtp_m1750_n2 | - | - | - | - | - | - | - | 16.36 | 93.33 | - | 6615 | 21.34 | OK |
| C_64k_mtp_m2000_n3 | - | - | - | - | - | - | - | 19.26 | 93.5 | - | 6865 | 21.37 | OK |
| C_32k_mtp_m2150_n2 | - | - | - | - | - | - | - | 16.48 | 92.94 | - | 6499 | 21.21 | OK |
| C_32k_mtp_m2400_n3 | - | - | - | - | - | - | - | 18.5 | 80.37 | - | 6755 | 21.39 | OK |
| B_128k_m2050 | - | - | - | - | - | - | - | 11.94 | 79.41 | - | 6816 | 20.67 | OK |

## 3. Duelo tandem.cpp vs llama.cpp (Test D, 128K/64K/32K)

| Config | Motor | Cabeza | moe-cache | cpu-share | n-max | p-min | -t | Gen caliente t/s | Prefill t/s | Acept. MTP % | VRAM MiB | RAM GB | Estado |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D_128k_nomtp | - | - | - | - | - | - | - | 11.39 | 70.28 | - | 6948 | 21.35 | OK |
| D_64k_nomtp | - | - | - | - | - | - | - | 12.51 | 112.16 | - | 6896 | 21.23 | OK |
| D_32k_nomtp | - | - | - | - | - | - | - | 12.54 | 110.26 | - | 6913 | 21.33 | OK |
| D_128k_mtp_n2 | - | - | - | - | - | - | - | 17.5 | 99.97 | - | 7078 | 22.31 | WARN_MEM (VRAM=7078, RAM=22.31) |
| D_128k_mtp_n3 | - | - | - | - | - | - | - | 21.42 | 97.62 | - | 7273 | 22.37 | WARN_MEM (VRAM=7273, RAM=22.37) |
| D_64k_mtp_n2 | - | - | - | - | - | - | - | 17.67 | 105.69 | - | 6766 | 21.83 | WARN_MEM (VRAM=6766, RAM=21.83) |
| D_64k_mtp_n3 | - | - | - | - | - | - | - | 19.38 | 107.19 | - | 7034 | 21.51 | WARN_MEM (VRAM=7034, RAM=21.51) |
| D_32k_mtp_n2 | - | - | - | - | - | - | - | 17.66 | 107.58 | - | 6614 | 21.69 | WARN_MEM (VRAM=6614, RAM=21.69) |
| D_32k_mtp_n3 | - | - | - | - | - | - | - | 17.53 | 104.32 | - | 6860 | 21.99 | WARN_MEM (VRAM=6860, RAM=21.99) |

## 4. Barrido extremo cpu-share / n-max / p-min

| Config | Motor | Cabeza | moe-cache | cpu-share | n-max | p-min | -t | Gen caliente t/s | Prefill t/s | Acept. MTP % | VRAM MiB | RAM GB | Estado |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| share_0.85 | - | - | 2000 | 0.85 | 3 | 0.75 | 8 | 13.19 | 69.82 | 83.47 | 6967 | 23.05 | WARN_RAM |
| share_0.50 | - | - | 2000 | 0.5 | 3 | 0.75 | 8 | 6.77 | 16.7 | 87.35 | 6949 | 21.0 | OK |
| share_0.30 | - | - | 2000 | 0.3 | 3 | 0.75 | 8 | 12.61 | 85.61 | 78.15 | 6947 | 21.68 | WARN_RAM |
| share_0.15 | - | - | 2000 | 0.15 | 3 | 0.75 | 8 | 12.84 | 85.72 | 81.57 | 6947 | 21.31 | OK |
| share_0.00 | - | - | 2000 | 0.0 | 3 | 0.75 | 8 | 14.34 | 101.85 | 80.78 | 6947 | 21.35 | OK |
| sh0.00_n4 | - | - | 2000 | 0.0 | 4 | 0.75 | 8 | 14.45 | 96.78 | 76.19 | 6984 | 21.44 | OK |

## 5. Mesa 40K: cabezas MTP, moe-cache, cpu-share, n-max

| Config | Motor | Cabeza | moe-cache | cpu-share | n-max | p-min | -t | Gen caliente t/s | Prefill t/s | Acept. MTP % | VRAM MiB | RAM GB | Estado |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| h_Q4_K_m2300 | - | Q4_K | 2300 | 0.85 | 3 | 0.75 | 8 | 10.88 | 69.42 | 76.95 | 6849 | 21.74 | WARN_RAM (21.74) |
| h_Q4_K_m2450 | - | Q4_K | 2450 | 0.85 | 3 | 0.75 | 8 | 12.07 | 91.56 | 80.99 | 6996 | 21.58 | WARN_RAM (21.58) |
| h_Q4_K_m2600 | - | Q4_K | 2600 | 0.85 | 3 | 0.75 | 8 | 13.76 | 81.18 | 84.94 | 7149 | 21.57 | WARN_RAM (21.57) |
| h_IQ4_XS_m2300 | - | IQ4_XS | 2300 | 0.85 | 3 | 0.75 | 8 | 13.25 | 96.14 | 78.54 | 6827 | 21.61 | WARN_RAM (21.61) |
| h_IQ4_XS_m2450 | - | IQ4_XS | 2450 | 0.85 | 3 | 0.75 | 8 | 13.66 | 80.02 | 79.39 | 6976 | 21.43 | OK |
| h_IQ4_XS_m2600 | - | IQ4_XS | 2600 | 0.85 | 3 | 0.75 | 8 | 13.84 | 83.64 | 81.58 | 7118 | 21.6 | WARN_RAM (21.6) |
| h_Q3_K_M_m2300 | - | Q3_K_M | 2300 | 0.85 | 3 | 0.75 | 8 | 14.74 | 96.37 | 76.12 | 6746 | 21.48 | OK |
| h_Q3_K_M_m2450 | - | Q3_K_M | 2450 | 0.85 | 3 | 0.75 | 8 | 13.53 | 96.66 | 83.07 | 6922 | 21.58 | WARN_RAM (21.58) |
| h_Q3_K_M_m2600 | - | Q3_K_M | 2600 | 0.85 | 3 | 0.75 | 8 | 13.54 | 83.06 | 81.42 | 7075 | 21.57 | WARN_RAM (21.57) |
| sh_0.70_Q3_K_M_m2300 | - | Q3_K_M | 2300 | 0.7 | 3 | 0.75 | 8 | 12.39 | 76.95 | 78.38 | 6735 | 21.65 | WARN_RAM (21.65) |
| sh_0.50_Q3_K_M_m2300 | - | Q3_K_M | 2300 | 0.5 | 3 | 0.75 | 8 | 13.43 | 79.16 | 79.78 | 6732 | 21.63 | WARN_RAM (21.63) |
| sh_0.30_Q3_K_M_m2300 | - | Q3_K_M | 2300 | 0.3 | 3 | 0.75 | 8 | 12.11 | 82.71 | 68.36 | 6753 | 21.49 | OK |
| sh_0.15_Q3_K_M_m2300 | - | Q3_K_M | 2300 | 0.15 | 3 | 0.75 | 8 | 14.09 | 81.03 | 86.67 | 6738 | 21.4 | OK |
| sh_0.00_Q3_K_M_m2300 | - | Q3_K_M | 2300 | 0.0 | 3 | 0.75 | 8 | 13.63 | 89.57 | 76.36 | 6739 | 21.44 | OK |
| n4_Q3_K_M_m2300_s0.85 | - | Q3_K_M | 2300 | 0.85 | 4 | 0.75 | 8 | 14.61 | 94.28 | 76.61 | 6741 | 21.36 | OK |
| n5_Q3_K_M_m2300_s0.85 | - | Q3_K_M | 2300 | 0.85 | 5 | 0.75 | 8 | 14.22 | 97.06 | 74.67 | 6743 | 21.47 | OK |
| n6_Q3_K_M_m2300_s0.85 | - | Q3_K_M | 2300 | 0.85 | 6 | 0.75 | 8 | 15.11 | 93.82 | 75.38 | 6745 | 21.33 | OK |
| p0.65_Q3_K_M_m2300_n6 | - | Q3_K_M | 2300 | 0.85 | 6 | 0.65 | 8 | 13.26 | 93.1 | 62.57 | 6745 | 21.27 | OK |
| p0.55_Q3_K_M_m2300_n6 | - | Q3_K_M | 2300 | 0.85 | 6 | 0.55 | 8 | 14.26 | 95.5 | 61.56 | 6745 | 21.26 | OK |
| t7_Q3_K_M_m2300_n6_p0.75 | - | Q3_K_M | 2300 | 0.85 | 6 | 0.75 | 7 | 15.2 | 93.45 | 67.6 | 6756 | 21.27 | OK |
| t7_Q3_K_M_m2300_n6_p0.75 | - | Q3_K_M | 2300 | 0.85 | 6 | 0.75 | 7 | 15.2 | 93.45 | 67.6 | 6756 | 21.27 | OK |
| h_Q3_K_M_m2300 | - | Q3_K_M | 2300 | 0.85 | 3 | 0.75 | 8 | 14.74 | 96.37 | 76.12 | 6746 | 21.48 | OK |
| h_IQ4_XS_m2600 | - | IQ4_XS | 2600 | 0.85 | 3 | 0.75 | 8 | 13.84 | 83.64 | 81.58 | 7118 | 21.6 | WARN_RAM (21.6) |
| h_Q4_K_m2600 | - | Q4_K | 2600 | 0.85 | 3 | 0.75 | 8 | 13.76 | 81.18 | 84.94 | 7149 | 21.57 | WARN_RAM (21.57) |

## 6. Refinado 40K llama.cpp vs tandem.cpp

| Config | Motor | Cabeza | moe-cache | cpu-share | n-max | p-min | -t | Gen caliente t/s | Prefill t/s | Acept. MTP % | VRAM MiB | RAM GB | Estado |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| llama_Q3_m2650_s085_t7 | llama.cpp | Q3_K_M | 2650 | 0.85 | 6 | 0.75 | 7 | 16.57 | 94.35 | 67.15 | 7087 | 21.43 | OK |
| llama_Q3_m2650_s015_t7 | llama.cpp | Q3_K_M | 2650 | 0.15 | 6 | 0.75 | 7 | 12.21 | 92.09 | 80.83 | 7094 | 21.35 | OK |
| llama_Q4K_m2550_s085_t7 | llama.cpp | Q4_K | 2550 | 0.85 | 6 | 0.75 | 7 | 13.76 | 94.24 | 78.33 | 7109 | 21.56 | WARN_RAM (21.56) |
| tandem_Q3_K_M_m1850_t7 | tandem.cpp | Q3_K_M | 1850 | None | 6 | 0.75 | 7 | 14.75 | 118.29 | 77.59 | 6290 | 21.46 | OK |
| tandem_Q3_K_M_m2000_t7 | tandem.cpp | Q3_K_M | 2000 | None | 6 | 0.75 | 7 | 14.62 | 121.96 | 72.47 | 6445 | 21.35 | OK |
| tandem_Q3_K_M_m2100_t7 | tandem.cpp | Q3_K_M | 2100 | None | 6 | 0.75 | 7 | 14.19 | 104.72 | 69.5 | 6541 | 21.3 | OK |
| tandem_Q3_K_M_m2250_t7 | tandem.cpp | Q3_K_M | 2250 | None | 6 | 0.75 | 7 | 14.42 | 120.63 | 74.6 | 6684 | 21.32 | OK |
| tandem_Q3_K_M_m1850_t8 | tandem.cpp | Q3_K_M | 1850 | None | 6 | 0.75 | 8 | 15.8 | 121.35 | 68.69 | 6318 | 21.49 | OK |
| tandem_Q3_K_M_m2650_t8 | tandem.cpp | Q3_K_M | 2650 | None | 6 | 0.75 | 8 | 13.8 | 127.61 | 72.01 | 7094 | 21.44 | OK |
| llama_Q3_m2650_s085_t7 | llama.cpp | Q3_K_M | 2650 | 0.85 | 6 | 0.75 | 7 | 16.57 | 94.35 | 67.15 | 7087 | 21.43 | OK |
| tandem_Q3_K_M_m1850_t8 | tandem.cpp | Q3_K_M | 1850 | None | 6 | 0.75 | 8 | 15.8 | 121.35 | 68.69 | 6318 | 21.49 | OK |

## 7. Duelo de reloj real (prefijo congelado compartido)

### llama_40k

| Turno | TTFT s | Total s | Prompt tok | cache_n % | Gen t/s | Tokens gen | VRAM MiB | RAM GB | Validacion |
|---|---|---|---|---|---|---|---|---|---|
| T1_warmup_8k | 77.37 | 80.73 | 7594 | 0.0 | 17.85 | 61 | 7111 | 21.23 | node_check=True |
| T2_split_tools_check | 69.17 | 96.93 | 7456 | 0.0 | 9.73 | 271 | 7117 | 21.35 | - |
| T2_jefe_low_unified | 70.92 | 98.07 | 7611 | 0.0 | 11.12 | 303 | 7128 | 21.36 | - |
| T3_obrero_patch | 70.57 | 74.91 | 7693 | 0.0 | 26.06 | 114 | 7125 | 21.36 | patch_check=False, err=NO_SEARCH_REPLACE_BLOCK |
| T4_jefe_high | 30.78 | 98.45 | 2728 | 0.0 | 10.58 | 717 | 7152 | 21.36 | bugs_of_3=3 |
| T5_posthigh_obrero | 69.15 | 73.68 | 7598 | 0.0 | 17.23 | 79 | 7102 | 21.38 | node_check=True |
| T6_ruler_35k | 882.34 | 911.51 | 34540 | 0.0 | 14.74 | 431 | 7117 | 22.16 | ruler_pass=True |
| T7_code_35k | 371.74 | 382.95 | 34526 | 0.0 | 17.13 | 193 | 7114 | 22.06 | node_check=True |

### tandem_40k

| Turno | TTFT s | Total s | Prompt tok | cache_n % | Gen t/s | Tokens gen | VRAM MiB | RAM GB | Validacion |
|---|---|---|---|---|---|---|---|---|---|
| T1_warmup_8k | 53.33 | 56.33 | 7594 | 0.0 | 19.97 | 61 | 6292 | 20.99 | node_check=True |
| T2_split_tools_check | 50.07 | 74.02 | 7456 | 0.0 | 11.98 | 288 | 6316 | 21.16 | - |
| T2_jefe_low_unified | 51.63 | 78.91 | 7611 | 0.0 | 12.21 | 334 | 6322 | 21.22 | - |
| T3_obrero_patch | 53.23 | 57.38 | 7693 | 0.0 | 27.22 | 114 | 6322 | 21.24 | patch_check=False, err=NO_SEARCH_REPLACE_BLOCK |
| T4_jefe_high | 17.74 | 72.89 | 2728 | 0.0 | 11.97 | 661 | 6324 | 21.32 | bugs_of_3=3 |
| T5_posthigh_obrero | 52.25 | 55.68 | 7598 | 0.0 | 22.76 | 79 | 6330 | 21.3 | node_check=True |
| T6_ruler_35k | 294.8 | 335.47 | 34540 | 0.0 | 12.27 | 500 | 6659 | 22.06 | ruler_pass=True |
| T7_code_35k | 297.13 | 309.3 | 34526 | 0.0 | 13.14 | 161 | 6665 | 22.41 | node_check=True |

## 8. Ultima bateria Jefe/inteligencia (40K tandem, activo)

> Atencion: `max_tokens` bajo y validaciones estrictas; los FAIL no son concluyentes sobre el modelo (ver README).

| Test | PASS | Gen t/s | Prefill t/s | TTFT s | Total s | VRAM MiB | RAM GB |
|---|---|---|---|---|---|---|---|
| T1_Obrero_JS_8K | False | 12.6 | 133.19 | 69.39 | 97.1 | 6456 | 21.33 |
| T2_Jefe_Low_Plan_8K | True | 12.63 | 70.37 | 3.55 | 35.14 | 6449 | 21.32 |
| T3_Obrero_JSON_8K | False | 13.88 | 69.77 | 3.69 | 21.63 | 6452 | 21.28 |
| T4_Jefe_Low_RULER_8K | False | 18.28 | 139.49 | 66.74 | 80.36 | 6446 | 21.27 |
| T5_Jefe_Low_AntiAluc_8K | False | 13.58 | 144.34 | 64.12 | 82.45 | 6448 | 21.07 |
| T6_Jefe_High_Bug3D | False | 14.21 | 122.25 | 18.19 | 42.75 | 6445 | 21.2 |
| T7_Jefe_Low_RULER_35K | False | 17.37 | 44.94 | 806.11 | 820.45 | 6667 | 22.18 |