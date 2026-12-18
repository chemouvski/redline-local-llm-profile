# Redline IA local: Qwen4-35B-A3B en GTX 1070 8 GB

Perfil, medidas y cambios de una configuración local de LLM para trabajar en REDLINE: OMEGA (JS / Three.js) con OpenCode.
Todas las cifras salen de pruebas medidas en esta máquina. Lo que no se midió se marca como "no medido".

## 1. Hardware
| Componente | Detalle |
|---|---|
| CPU | Ryzen 7 5800X (8c/16t, AVX2, sin AVX-512) |
| GPU | GTX 1070 8 GB (Pascal sm_61, CUDA 12.x; CUDA 13 no soporta Pascal) |
| RAM | 24 GB DDR4-2400 en Flex Mode (3x8 GB: 16 GB dual + 8 GB single) |
| SO | Windows 11, PowerShell 5.1 |
| Disco | Modelos y scripts en SSD `E:` |

Límites duros usados: VRAM pico < 7.200 MiB (margen para WDDM), RAM total < 21,5 GB.

## 2. Modelo y motor
- Modelo: `Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS`
- Cabeza MTP: recuantizada desde `mtp-Qwen4-35B-A3B-Q8_0.gguf` (1.913,84 MiB, versión posterior al 7 de diciembre)

| Cabeza MTP | Tamaño |
|---|---|
| Q4_K | 1.021,35 MiB |
| IQ4_XS | 979,78 MiB |
| Q3_K_M | 849,10 MiB (ganadora en 40K) |

- Motor ganador: `tandem.cpp` v0.7.2 (commit `24fcb78`), compilado en GitHub Actions con CUDA 12.8.1, `sm_61`, AVX2 y `-DGGML_CUDA_FA_ALL_QUANTS=ON`.
  Con `FA_ALL_QUANTS=ON` el log muestra `fa_q8q4_f16_fallback: false`: la KV cache K8V4 (`-ctk q8_0 -ctv q4_0`) usa el kernel nativo y no se convierte a f16.
- Referencia: `llama.cpp` oficial (CUDA 12.4).

## 3. Perfil activo (`arrancar_optimo.ps1 -Perfil 40K`)
`-c 40960 -fit off -fa on -ctk q8_0 -ctv q4_0 -b 2048 -ub 256 -np 1 -t 8 -tb 12 --moe-cache-mib 1850`,
MTP `Q3_K_M` con `--spec-type draft-mtp --spec-draft-n-max 6 --spec-draft-p-min 0.75`, prioridad de proceso `High`,
`--host 127.0.0.1 --port 8080 --slot-save-path E:\IA\slot_cache`.
Al arrancar restaura `redline_base.bin` (2.348 tokens, 255,29 MB) en 0,19-0,74 s.

Perfil `128K`: `llama.cpp` + MTP `Q4_K` + `--moe-cache-mib 950`, para auditorías puntuales.

## 4. Medidas

### 4.1 Perfil 40K, tandem.cpp FA_ALL (activo)
| Rol / prueba | Gen (t/s) | Prefill (t/s) | VRAM | Notas |
|---|---|---|---|---|
| Obrero 8K | 20,0-22,8 (27,22 en parche corto) | 142-149 | 6.100-6.330 MiB | TTFT 2,66-3,71 s con `cache_n` 95,6-96,4 % |
| Jefe low 8K | 12,63-18,28 | 70-144 | 6.446-6.449 MiB | TTFT 3,55 s en el salto de rol |
| Jefe high aislado | 14,21 | 122,25 | 6.445 MiB | |
| Techo 35K | 12,3-13,1 (Obrero), 17,37 (Jefe low, última tanda) | 116-117 (Fase 3), 44,94 (última tanda) | 6.659-6.667 MiB | RULER 35K PASS 4/4 en Fase 3 |

### 4.2 Comparativa por perfil
| Perfil | Contexto | Gen (t/s) | VRAM | RAM |
|---|---|---|---|---|
| tandem FA_ALL 40K (Q3_K_M, m1850) | 8K | 20,0-22,8 | 6.100-6.330 MiB | < 21,5 GB |
| tandem FA_ALL 40K | 35K | 12,3-13,1 | 6.659-6.665 MiB | < 21,5 GB |
| llama.cpp 40K (Q3_K_M, m2650, -t 7) | 8K / 35K | 16,6-17,9 / 14,7-17,1 | 7.087-7.152 MiB | no medido |
| llama.cpp 64K (Q4_K, m2000) | 14K / 45K | 16,9-19,3 / 14,0-18,5 | 6.865-6.911 MiB | 22,95 GB a 45K |
| llama.cpp 128K (Q4_K, m950) | 14K / 45K | 15,3-17,8 / 14,3-15,0 | 6.871-6.928 MiB | 22,1-22,88 GB |
| tandem FA_ALL 128K (Q3_K_M, m1100) | 8K / 14K | 14,81 / 14,84 | 7.135 / 7.207 MiB | 21,69 GB a 14K |

Duelo de tiempo total de reloj en 40K (T2-T7): tandem 909,63 s frente a llama.cpp 1.639,57 s, es decir 44,5 % menos, con unos 487 MiB menos de VRAM pico (6.665 frente a 7.152 MiB).

Referencia histórica: `llama.cpp` 128K sin MTP daba 14,65 t/s de generación y 40,03 t/s de lectura con 6.971 MiB.

## 5. Qué se añadió y qué se corrigió
Añadido:
- Índice ligero de Redline (`generar_mapa.js` -> `mapa_redline_ligero.txt`, 1.990 tokens) y corpus de prueba de 8K (7.093 tokens) y 35K (34.013 tokens).
- Cabezas MTP recuantizadas (Q4_K / IQ4_XS / Q3_K_M).
- Compilación propia de `tandem.cpp` con `FA_ALL_QUANTS=ON` (GitHub Actions, 56 min).
- Scripts `arrancar_optimo.ps1` (perfiles 40K/128K, `-ModoNoche`), `guardar_partida.ps1` y 3 accesos directos en el Escritorio.
- Configuración OpenCode "Triple": `obrero`, `jefe_low`, `jefe_high`, con compactación a 32K-35K.

Corregido:
- Reinicios de caché al cambiar de rol: la plantilla de Qwen4 escribe `Reasoning effort is set to ...` en el carácter 46 y renderiza `# Tools` justo después. Se unificaron `reasoningEffort`, `enable_thinking`, `tools` y el prefijo de sistema congelado entre `obrero` y `jefe_low`. Resultado: `cache_n` 95,6-96,4 % y TTFT 2,66-3,71 s, en lugar de un reproceso completo (~189 s).
- Fallback a f16 de la KV cache K8V4 en tandem (resuelto con `FA_ALL_QUANTS=ON`).

Probado y descartado: `LLAMA_MOE_VRAM_FREQ=auto`, `-bs`, `--spec-draft-sampling probabilistic` y `token_embd=CUDA0`. Subían la VRAM a 7.294-7.373 MiB y bajaban la velocidad a 9,86-14,16 t/s.

## 6. Limitaciones conocidas (honestidad)
- La última batería de "inteligencia" en 40K (`run_jefe_and_intel.py`) dio PASS solo en la planificación de Jefe low. En el resto el script falló por un `max_tokens` demasiado bajo para el razonamiento y por una validación demasiado estricta, no necesariamente por fallo del modelo. Esos resultados no son concluyentes y hay que repetirlos.
- La batería Triple en 128K no llegó a ejecutarse: `llama.cpp` rechazó restaurar `redline_base.bin`, que es un slot de tandem, y se interrumpió. Las cifras de 128K de este documento vienen de pruebas anteriores.
- Las cifras de Jefe en 128K y la comparación de inteligencia 40K vs 128K siguen pendientes.

## 7. Flujo recomendado
Sesión de trabajo en 6K-12K tokens (índice ligero + 1-3 archivos activos + `ESTADO_NOCTURNO.md` al final). Compactar a 32K-35K.

## 8. Contenido del repo
- [RESULTADOS.md](RESULTADOS.md): todas las medidas (barridos por contexto 32K/40K/64K/128K, duelo tandem vs llama, inteligencia por turno, duelo de reloj real).
- `data/`: JSON originales de cada prueba y `opencode_triple.json` (config OpenCode con `apiKey` local ficticia).
- `scripts/bench/`: scripts Python de cada fase del benchmark. `scripts/launcher/`: `arrancar_optimo.ps1`, `guardar_partida.ps1`, `generar_mapa.js`. `scripts/generar_resultados.py` regenera RESULTADOS.md.
- No se publica el código de REDLINE: los corpus (`ctx_*.txt`) se generan localmente con `generar_mapa.js` y no se incluyen.

## 9. Glosario rápido
- **MoE y caché de expertos (`--moe-cache-mib`)**: el modelo tiene muchos "expertos" y usa pocos por token. La VRAM guarda los más usados; el resto se lee de RAM. Más caché en VRAM = más velocidad, hasta topar con el límite de VRAM.
- **MTP (`draft-mtp`)**: una cabeza pequeña propone varios tokens y el modelo grande los verifica. La "aceptación" es el % de propuestas correctas.
- **Obrero / Jefe low / Jefe high**: tres roles sobre el mismo servidor. Obrero sin razonar (rápido), Jefe low razona poco (planifica), Jefe high razona a fondo (rescate de bugs).
- **TTFT**: segundos hasta la primera letra. **cache_n**: tokens del prompt reutilizados de la caché KV (alto = no reprocesa).
- **K8V4**: KV cache con K en q8_0 y V en q4_0 (máxima eficiencia de memoria).
- **Warmup en caliente**: la caché de expertos empieza vacía; por eso se miden turnos tras 2 de calentamiento.
