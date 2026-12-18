import json
import os
import pathlib
import re
import subprocess
import time
import urllib.request

LLAMA_EXE = r"E:\IA\llama.cpp\llama-server.exe"
TANDEM_EXE = r"E:\IA\tandem.cpp\build\bin\Release\llama-server.exe"
MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
HEADS = {
    "Q4_K": r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q4_K.gguf",
    "IQ4_XS": r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-IQ4_XS.gguf",
    "Q3_K_M": r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q3_K_M.gguf",
}
CORPUS_8K = pathlib.Path(r"E:\IA\bench_redline\ctx_trabajo_8k.txt").read_text(encoding="utf-8")
F1_PATH = pathlib.Path(r"E:\IA\bench_redline\fase1_40k_results.json")
OUT = pathlib.Path(r"E:\IA\bench_redline\fase2_40k_results.json")
PORT = 8089


def get_mem():
    smi = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.used,memory.free", "--format=csv,noheader,nounits"],
        text=True,
    ).strip().split(",")
    v_used, v_free = int(smi[0].strip()), int(smi[1].strip())
    ram_out = subprocess.check_output(
        ["powershell", "-NoProfile", "-Command",
         "$os=Get-CimInstance Win32_OperatingSystem; [math]::Round(($os.TotalVisibleMemorySize-$os.FreePhysicalMemory)/1MB,2)"],
        text=True,
    ).strip().replace(",", ".")
    return v_used, v_free, float(ram_out)


def stop_servers():
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", "Stop-Process -Name llama-server -Force -ErrorAction SilentlyContinue"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    time.sleep(2)


def chat_8k(prompt, max_tokens=250):
    payload = json.dumps({
        "model": "qwen4-local",
        "messages": [
            {"role": "system", "content": "Obrero JS/Three.js REDLINE: OMEGA. Codigo ES6 limpio."},
            {"role": "user", "content": CORPUS_8K + "\n\nTAREA:\n" + prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.15,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/v1/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=450) as r:
        resp = json.loads(r.read().decode("utf-8"))
    wall = time.perf_counter() - t0
    timings = resp.get("timings", {})
    return {
        "wall_s": round(wall, 2),
        "gen_tps": round(timings.get("predicted_per_second", 0.0), 2),
        "prompt_tps": round(timings.get("prompt_per_second", 0.0), 2),
        "gen_n": timings.get("predicted_n", 0),
        "prompt_n": timings.get("prompt_n", 0),
        "cache_n": timings.get("cache_n", 0),
    }


def extract_accept(log_path):
    txt = log_path.read_text(encoding="utf-8", errors="replace")
    matches = re.findall(
        r"draft acceptance\s*=\s*([0-9.]+)\s*\(\s*(\d+)\s+accepted\s*/\s*(\d+)\s+generated\).*mean len\s*=\s*([0-9.]+)",
        txt,
    )
    fa_fallback = "converting K and V to f16 instead" in txt
    acc = (round(float(matches[-1][0]) * 100.0, 2), float(matches[-1][3])) if matches else (None, None)
    return acc[0], acc[1], fa_fallback


def run_one(engine, exe, tag, head_name, moe_cache, threads, n_max, p_min, cpu_share=None, vram_limit=7180):
    stop_servers()
    head_path = HEADS[head_name]
    log_path = pathlib.Path(r"E:\IA\bench_redline") / f"f2_{tag}.log"
    lf = open(log_path, "w", encoding="utf-8", errors="replace")
    env = os.environ.copy()
    cmd = [
        exe, "-m", MODEL, "--alias", "qwen4-local",
        "--host", "127.0.0.1", "--port", str(PORT),
        "-c", "40960", "-fit", "off", "-ngl", "99", "-cmoe",
        "--moe-cache-mib", str(moe_cache),
        "-ot", "per_layer_token_embd=CPU",
        "-fa", "on", "-ctk", "q8_0", "-ctv", "q4_0",
        "-b", "2048", "-ub", "256",
        "-t", str(threads), "-tb", "12", "-np", "1",
        "--cache-ram", "0", "--no-mmproj", "--no-reasoning-preserve",
        "--slot-save-path", r"E:\IA\slot_cache",
        "--spec-type", "draft-mtp", "-md", head_path,
        "--spec-draft-ngl", "999",
        "--spec-draft-p-min", str(p_min),
        "--spec-draft-n-max", str(n_max),
    ]
    if engine == "llama.cpp":
        cmd += ["--cache-reuse", "256", "--moe-cache-cpu-share", str(cpu_share)]
    else:
        env["LLAMA_MTP_DRAFT_VOCAB"] = "100000"

    proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env)
    ready = False
    for _ in range(90):
        if proc.poll() is not None:
            break
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1) as r:
                if r.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(1)

    if not ready:
        proc.kill(); proc.wait(); lf.close()
        return {"engine": engine, "tag": tag, "status": "FAILED_START"}

    v_boot, _, r_boot = get_mem()
    if v_boot > vram_limit:
        proc.kill(); proc.wait(); lf.close()
        return {"engine": engine, "tag": tag, "head": head_name, "moe_cache": moe_cache, "threads": threads,
                "status": f"DESCARTADA_VRAM_BOOT ({v_boot})", "vram_used_mib": v_boot, "ram_gb": r_boot}

    try:
        w1 = chat_8k("Refactoriza smoothAngle(a, b, t) en JS ES6 modular sin dependencias.", 250)
        v1, _, r1 = get_mem()
        if v1 > vram_limit + 40:
            raise RuntimeError(f"VRAM_EXCEEDED_W1={v1}")
        w2 = chat_8k("Implementa clampVec2(x, z, maxLen) sin alocar memoria.", 250)
        hot = chat_8k("Implementa updateDriftSlip(carState, surfaceMu, dt) para PSP Three.js con curva exponencial y recuperacion suave.", 400)
        v_peak, vf_peak, ram_peak = get_mem()
        lf.flush()
        acc_pct, mean_len, fa_f16_fallback = extract_accept(log_path)
        v_max = max(v_boot, v1, v_peak)
        r_max = max(r_boot, r1, ram_peak)
        status = "OK" if (v_max <= vram_limit and r_max <= 21.5) else ("DESCARTADA_VRAM" if v_max > vram_limit else f"WARN_RAM ({r_max})")
        res = {
            "engine": engine,
            "tag": tag,
            "head": head_name,
            "moe_cache": moe_cache,
            "cpu_share": cpu_share,
            "n_max": n_max,
            "p_min": p_min,
            "threads": threads,
            "status": status,
            "w1_gen_tps": w1["gen_tps"],
            "w1_prompt_tps": w1["prompt_tps"],
            "w2_gen_tps": w2["gen_tps"],
            "hot_gen_tps": hot["gen_tps"],
            "hot_prompt_tps": hot["prompt_tps"],
            "mtp_accept_pct": acc_pct,
            "mtp_mean_len": mean_len,
            "fa_q8q4_f16_fallback": fa_f16_fallback,
            "vram_used_mib": v_max,
            "vram_free_mib": vf_peak,
            "ram_gb": r_max,
        }
    except Exception as e:
        ve, _, re_gb = get_mem()
        res = {"engine": engine, "tag": tag, "head": head_name, "moe_cache": moe_cache, "threads": threads,
               "status": f"DESCARTADA ({type(e).__name__}: {e})", "vram_used_mib": ve, "ram_gb": re_gb}
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        lf.close()

    print(json.dumps(res, ensure_ascii=False), flush=True)
    return res


def main():
    f1 = json.loads(F1_PATH.read_text(encoding="utf-8"))
    s = f1["summary"]
    results = {"llama_refine": [], "tandem_40k": [], "winners": {}}

    def save():
        OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    # 1) Quick refinement on llama.cpp: verify m2650 with best_head/best_nmax/best_threads and Q4_K+n_max
    llama_candidates = [s["winner"]]
    for tag, h, mib, sh, nm in [
        ("llama_Q3_m2650_s085_t7", "Q3_K_M", 2650, s["best_cpu_share"], s["best_n_max"]),
        ("llama_Q3_m2650_s015_t7", "Q3_K_M", 2650, s["second_cpu_share"], s["best_n_max"]),
        ("llama_Q4K_m2550_s085_t7", "Q4_K", 2550, s["best_cpu_share"], s["best_n_max"]),
    ]:
        r = run_one("llama.cpp", LLAMA_EXE, tag, h, mib, s["best_threads"], nm, s["best_p_min"], cpu_share=sh, vram_limit=7180)
        results["llama_refine"].append(r)
        if r.get("status", "").startswith(("OK", "WARN_RAM")) and r.get("vram_used_mib", 9999) <= 7180:
            llama_candidates.append(r)
        save()

    llama_best = max(llama_candidates, key=lambda x: x["hot_gen_tps"])
    results["winners"]["llama"] = llama_best

    # 2) tandem.cpp FA_ALL_QUANTS=ON in 40K (< 7150 MiB)
    head_t = llama_best["head"]
    nm_t = llama_best["n_max"]
    pm_t = llama_best["p_min"]
    th_t = llama_best["threads"]
    tandem_safe = []
    for mib in [1850, 2000, 2100, 2250]:
        r = run_one("tandem.cpp", TANDEM_EXE, f"tandem_{head_t}_m{mib}_t{th_t}", head_t, mib, th_t, nm_t, pm_t, vram_limit=7150)
        results["tandem_40k"].append(r)
        save()
        if not r.get("status", "").startswith(("OK", "WARN_RAM")):
            break
        tandem_safe.append(r)
        if r["vram_used_mib"] >= 7030:
            break

    if tandem_safe:
        t_best = max(tandem_safe, key=lambda x: x["hot_gen_tps"])
        other_t = 8 if th_t == 7 else 7
        r_oth = run_one("tandem.cpp", TANDEM_EXE, f"tandem_{head_t}_m{t_best['moe_cache']}_t{other_t}",
                        head_t, t_best["moe_cache"], other_t, nm_t, pm_t, vram_limit=7150)
        results["tandem_40k"].append(r_oth)
        if r_oth.get("status", "").startswith(("OK", "WARN_RAM")):
            tandem_safe.append(r_oth)
        results["winners"]["tandem"] = max(tandem_safe, key=lambda x: x["hot_gen_tps"])
    save()
    print("FASE2_SUMMARY:", json.dumps(results["winners"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
