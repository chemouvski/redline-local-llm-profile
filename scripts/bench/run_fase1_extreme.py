import json
import pathlib
import re
import subprocess
import time
import urllib.request

EXE = r"E:\IA\llama.cpp\llama-server.exe"
MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
MTP_Q4 = r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q4_K.gguf"
CORPUS_2K = pathlib.Path(r"E:\IA\bench_redline\ctx_rapido_2k.txt").read_text(encoding="utf-8")
OUT = pathlib.Path(r"E:\IA\bench_redline\fase1_extreme_results.json")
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


def chat_2k(prompt, max_tokens=250):
    payload = json.dumps({
        "model": "qwen4-local",
        "messages": [
            {"role": "system", "content": "Obrero JS/Three.js REDLINE: OMEGA. Codigo ES6 limpio."},
            {"role": "user", "content": CORPUS_2K + "\n\nTAREA:\n" + prompt},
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
    with urllib.request.urlopen(req, timeout=300) as r:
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
    matches = re.findall(r"draft acceptance\s*=\s*([0-9.]+)\s*\(\s*(\d+)\s+accepted\s*/\s*(\d+)\s+generated\).*mean len\s*=\s*([0-9.]+)", txt)
    if not matches:
        return None, None
    last = matches[-1]
    return round(float(last[0]) * 100.0, 2), float(last[3])


def run_case(tag, cpu_share, n_max, p_min, moe_cache, threads):
    stop_servers()
    log_path = pathlib.Path(r"E:\IA\bench_redline") / f"f1e_{tag}.log"
    lf = open(log_path, "w", encoding="utf-8", errors="replace")
    cmd = [
        EXE, "-m", MODEL, "--alias", "qwen4-local",
        "--host", "127.0.0.1", "--port", str(PORT),
        "-fit", "off", "-ngl", "99", "-cmoe",
        "--moe-cache-mib", str(moe_cache),
        "--moe-cache-cpu-share", str(cpu_share),
        "-ot", "per_layer_token_embd=CPU",
        "-fa", "on", "-ctk", "q8_0", "-ctv", "q4_0",
        "-c", "65536", "-b", "2048", "-ub", "256",
        "-t", str(threads), "-tb", "12", "-np", "1",
        "--cache-reuse", "256", "--cache-ram", "0",
        "--no-mmproj", "--no-reasoning-preserve",
        "--slot-save-path", r"E:\IA\slot_cache",
        "--spec-type", "draft-mtp", "-md", MTP_Q4,
        "--spec-draft-ngl", "999",
        "--spec-draft-p-min", str(p_min),
        "--spec-draft-n-max", str(n_max),
    ]
    proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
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
        return {"tag": tag, "cpu_share": cpu_share, "n_max": n_max, "p_min": p_min, "moe_cache": moe_cache, "threads": threads, "status": "FAILED_START"}

    v_boot, _, r_boot = get_mem()
    if v_boot > 7250 or r_boot > 21.5:
        proc.kill(); proc.wait(); lf.close()
        return {"tag": tag, "cpu_share": cpu_share, "n_max": n_max, "p_min": p_min, "moe_cache": moe_cache, "threads": threads, "status": f"DESCARTADA (VRAM={v_boot}, RAM={r_boot})", "vram_used_mib": v_boot, "ram_gb": r_boot}

    try:
        w1 = chat_2k("Refactoriza smoothAngle(a, b, t) en JS ES6 modular.", 250)
        v1, _, _ = get_mem()
        if v1 > 7250:
            raise RuntimeError(f"VRAM_EXCEEDED={v1}")
        w2 = chat_2k("Implementa clampVec2(x, z, maxLen) sin allocations.", 250)
        hot = chat_2k("Implementa updateDriftSlip(carState, surfaceMu, dt) para PSP Three.js con curva exponencial y recuperacion suave.", 400)
        v_peak, vf_peak, ram_peak = get_mem()
        lf.flush()
        acc_pct, mean_len = extract_accept(log_path)
        status = "OK" if v_peak <= 7200 and ram_peak <= 21.5 else ("DESCARTADA_VRAM" if v_peak > 7200 else "WARN_RAM")
        res = {
            "tag": tag,
            "cpu_share": cpu_share,
            "n_max": n_max,
            "p_min": p_min,
            "moe_cache": moe_cache,
            "threads": threads,
            "status": status,
            "w1_gen_tps": w1["gen_tps"],
            "w2_gen_tps": w2["gen_tps"],
            "hot_gen_tps": hot["gen_tps"],
            "hot_prompt_tps": hot["prompt_tps"],
            "mtp_accept_pct": acc_pct,
            "mtp_mean_len": mean_len,
            "vram_used_mib": max(v_boot, v1, v_peak),
            "vram_free_mib": vf_peak,
            "ram_gb": max(r_boot, ram_peak),
        }
    except Exception as e:
        ve, _, re_gb = get_mem()
        res = {"tag": tag, "cpu_share": cpu_share, "n_max": n_max, "p_min": p_min, "moe_cache": moe_cache, "threads": threads, "status": f"DESCARTADA ({type(e).__name__}: {e})", "vram_used_mib": ve, "ram_gb": re_gb}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait()
        lf.close()

    print(json.dumps(res, ensure_ascii=False), flush=True)
    return res


def save(data):
    OUT.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"runs": [], "summary": {}}
    runs_by_tag = {r["tag"]: r for r in data.get("runs", [])}

    def exec_once(tag, share, n_max, p_min, mib, thr):
        if tag in runs_by_tag and runs_by_tag[tag].get("status") in ("OK", "WARN_RAM"):
            return runs_by_tag[tag]
        r = run_case(tag, share, n_max, p_min, mib, thr)
        runs_by_tag[tag] = r
        data["runs"] = list(runs_by_tag.values())
        save(data)
        return r

    # Step 1: cpu-share sweep
    share_res = []
    for sh in [0.85, 0.70, 0.50, 0.30, 0.15, 0.00]:
        r = exec_once(f"share_{sh:.2f}", sh, 3, 0.75, 2000, 8)
        if r.get("status") in ("OK", "WARN_RAM"):
            share_res.append(r)
    share_sorted = sorted(share_res, key=lambda x: x["hot_gen_tps"], reverse=True)
    best_share = share_sorted[0]["cpu_share"]
    second_share = share_sorted[1]["cpu_share"] if len(share_sorted) > 1 else best_share

    # Step 2: n-max sweep on best_share
    nmax_res = [share_sorted[0]]
    for nm in [4, 5, 6]:
        r = exec_once(f"sh{best_share:.2f}_n{nm}", best_share, nm, 0.75, 2000, 8)
        if r.get("status") in ("OK", "WARN_RAM"):
            nmax_res.append(r)
    best_nmax = max(nmax_res, key=lambda x: x["hot_gen_tps"])["n_max"]

    # Step 2b: p-min sweep on best_nmax
    pmin_res = [max(nmax_res, key=lambda x: x["hot_gen_tps"])]
    for pm in [0.65, 0.55]:
        r = exec_once(f"sh{best_share:.2f}_n{best_nmax}_p{pm:.2f}", best_share, best_nmax, pm, 2000, 8)
        if r.get("status") in ("OK", "WARN_RAM"):
            pmin_res.append(r)
    best_pmin = max(pmin_res, key=lambda x: x["hot_gen_tps"])["p_min"]

    # Step 3: moe-cache-mib escalation (< 7200 MiB)
    mib_candidates = [max(pmin_res, key=lambda x: x["hot_gen_tps"])]
    last_safe_mib = 2000
    over_limit = False
    for mib in [2150, 2250, 2350]:
        r = exec_once(f"mib{mib}_t8", best_share, best_nmax, best_pmin, mib, 8)
        if r.get("vram_used_mib", 9999) >= 7200 or "DESCARTADA" in r.get("status", ""):
            over_limit = mib
            break
        last_safe_mib = mib
        mib_candidates.append(r)
    if over_limit and (over_limit - last_safe_mib) >= 100:
        # Fine step down by 50 MiB between last_safe_mib and over_limit
        mid_mib = last_safe_mib + 50
        r = exec_once(f"mib{mid_mib}_t8", best_share, best_nmax, best_pmin, mid_mib, 8)
        if r.get("status") in ("OK", "WARN_RAM") and r.get("vram_used_mib", 9999) < 7200:
            mib_candidates.append(r)

    best_mib_row = max(mib_candidates, key=lambda x: x["hot_gen_tps"])
    best_mib = best_mib_row["moe_cache"]

    # Step 3b: -t 7 vs -t 8 on best_mib
    r_t7 = exec_once(f"mib{best_mib}_t7", best_share, best_nmax, best_pmin, best_mib, 7)
    thr_candidates = [best_mib_row] + ([r_t7] if r_t7.get("status") in ("OK", "WARN_RAM") else [])
    winner = max(thr_candidates, key=lambda x: x["hot_gen_tps"])

    data["summary"] = {
        "best_cpu_share": best_share,
        "second_cpu_share": second_share,
        "best_n_max": best_nmax,
        "best_p_min": best_pmin,
        "best_moe_cache_mib": best_mib,
        "best_threads": winner["threads"],
        "winner": winner,
    }
    save(data)
    print("FASE1_SUMMARY:", json.dumps(data["summary"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
