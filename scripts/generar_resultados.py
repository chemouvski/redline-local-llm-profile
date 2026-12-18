import json,pathlib
D=pathlib.Path(r"E:\IA\redline-local-llm-profile\data")
L=[]
def ld(n): return json.loads((D/n).read_text(encoding="utf-8"))
def acc(s):
    import re
    m=re.search(r"draft acceptance = ([0-9.]+)",s or ""); return f"{float(m.group(1))*100:.1f}%" if m else "-"
L.append("# Resultados completos\n\nGenerado desde los JSON de `data/`. Cada fila es una medida real; `-` = no registrado.\n")
# Intelligence
d=ld("fase2_3_results.json")
L.append("## 1. Inteligencia + velocidad por turno (Sistema Triple, contexto 14K y 45K)\n")
checks=["node_check","json_strict","ruler_pass","antialuc_pass","bugs_found_of_3","bugs_of_3"]
for cfg,v in d.items():
    L.append(f"### {cfg}\n")
    L.append("| Turno | Gen t/s | Prefill t/s | Tokens gen | Acept. MTP | Razon. (chars) | VRAM MiB | RAM GB | Validacion |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for t,r in v.get("turns",{}).items():
        val=", ".join(f"{k}={r[k]}" for k in checks if k in r) or "-"
        L.append(f"| {t} | {r.get('gen_tps','-')} | {r.get('prompt_tps','-')} | {r.get('gen_n','-')} | {acc(r.get('mtp_accept_line'))} | {r.get('reasoning_chars','-')} | {r.get('vram_used_mib','-')} | {r.get('ram_gb','-')} | {val} |")
    L.append("")
# speed sweeps
def sweep(title,fn):
    d=ld(fn)
    L.append(f"## {title}\n")
    L.append("| Config | Motor | Cabeza | moe-cache | cpu-share | n-max | p-min | -t | Gen caliente t/s | Prefill t/s | Acept. MTP % | VRAM MiB | RAM GB | Estado |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    def rows(o):
        if isinstance(o,dict):
            if "hot_gen_tps" in o: yield o
            else:
                for x in o.values(): yield from rows(x)
        elif isinstance(o,list):
            for x in o: yield from rows(x)
    for r in rows(d):
        L.append(f"| {r.get('tag',r.get('label','-'))} | {r.get('engine','-')} | {r.get('head','-')} | {r.get('moe_cache','-')} | {r.get('cpu_share','-')} | {r.get('n_max','-')} | {r.get('p_min','-')} | {r.get('threads','-')} | {r.get('hot_gen_tps','-')} | {r.get('hot_prompt_tps','-')} | {r.get('mtp_accept_pct','-')} | {r.get('vram_used_mib','-')} | {r.get('ram_gb','-')} | {r.get('status','-')} |")
    L.append("")
sweep("2. Barrido inicial llama.cpp 128K/64K/32K (sin MTP y con MTP)","fase1_results.json")
sweep("3. Duelo tandem.cpp vs llama.cpp (Test D, 128K/64K/32K)","testD_tandem_results.json")
sweep("4. Barrido extremo cpu-share / n-max / p-min","fase1_extreme_results.json")
sweep("5. Mesa 40K: cabezas MTP, moe-cache, cpu-share, n-max","fase1_40k_results.json")
sweep("6. Refinado 40K llama.cpp vs tandem.cpp","fase2_40k_results.json")
# duel
d=ld("fase3_duel_results.json")
L.append("## 7. Duelo de reloj real (prefijo congelado compartido)\n")
for eng,v in d.items():
    if not isinstance(v,dict) or "turns" not in v: continue
    L.append(f"### {eng}\n")
    L.append("| Turno | TTFT s | Total s | Prompt tok | cache_n % | Gen t/s | Tokens gen | VRAM MiB | RAM GB | Validacion |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for t,r in v["turns"].items():
        val=", ".join(f"{k}={r[k]}" for k in ("node_check","patch_check","bugs_of_3","ruler_pass","err") if k in r and r[k] not in ("",None))
        L.append(f"| {t} | {r.get('ttft_s','-')} | {r.get('wall_s','-')} | {r.get('prompt_n','-')} | {r.get('cache_pct','-')} | {r.get('gen_tps','-')} | {r.get('gen_n','-')} | {r.get('vram_used_mib','-')} | {r.get('ram_gb','-')} | {val or '-'} |")
    L.append("")
# last battery
d=ld("jefe_intel_40k_128k.json")
L.append("## 8. Ultima bateria Jefe/inteligencia (40K tandem, activo)\n")
L.append("> Atencion: `max_tokens` bajo y validaciones estrictas; los FAIL no son concluyentes sobre el modelo (ver README).\n")
L.append("| Test | PASS | Gen t/s | Prefill t/s | TTFT s | Total s | VRAM MiB | RAM GB |\n|---|---|---|---|---|---|---|---|")
for k,v in d.items():
    for t in v["tests"]:
        L.append(f"| {t['name']} | {t['pass']} | {t['gen_tps']} | {t['prompt_tps']} | {t['ttft_s']} | {t['total_s']} | {t['vram_mib']} | {t['ram_gb']} |")
(pathlib.Path(r"E:\IA\redline-local-llm-profile")/"RESULTADOS.md").write_text("\n".join(L),encoding="utf-8")
print(len(L),"lineas")
