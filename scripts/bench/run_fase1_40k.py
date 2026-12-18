import json
import pathlib
import re
import subprocess
import time
import urllib.request

EXE = r"E:\IA\llama.cpp\llama-server.exe"
MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
HEADS = {
    "Q4_K": r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q4_K.gguf",
    "IQ4_XS": r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-IQ4_XS.gguf",
    "Q3_K_M": r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q3_K_M.gguf",
}
CORPUS_8K = pathlib.Path(r"E:\IA\bench_redline\ctx_trabajo_8k.txt").read_text(encoding="utf-8")
OUT = pathlib.Path(r"E:\IA\bench_redline\fase1_40k_results.json")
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
    if not matches:
        return None, None
    last = matches[-1]
    return round(float(last[0]) * 100.0, 2), float(last[3])


def run_case(tag, head_name, moe_cache, cpu_share, n_max, p_min, threads):
    stop_servers()
    head_path = HEADS[head_name]
    head_mib = round(pathlib.Path(head_path).stat().st_size / (1024 * 1024), 2)
    log_path = pathlib.Path(r"E:\IA\bench_redline") / f"f1_40k_{tag}.log"
    lf = open(log_path, "w", encoding="utf-8", errors="replace")
    cmd = [
        EXE, "-m", MODEL, "--alias", "qwen4-local",
        "--host", "127.0.0.1", "--port", str(PORT),
        "-c", "40960", "-fit", "off", "-ngl", "99", "-cmoe",
        "--moe-cache-mib", str(moe_cache),
        "--moe-cache-cpu-share", str(cpu_share),
        "-ot", "per_layer_token_embd=CPU",
        "-fa", "on", "-ctk", "q8_0", "-ctv", "q4_0",
        "-b", "2048", "-ub", "256",
        "-t", str(threads), "-tb", "12", "-np", "1",
        "--cache-reuse", "256", "--cache-ram", "0",
        "--no-mmproj", "--no-reasoning-preserve",
        "--slot-save-path", r"E:\IA\slot_cache",
        "--spec-type", "draft-mtp", "-md", head_path,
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
        return {"tag": tag, "head": head_name, "head_mib": head_mib, "moe_cache": moe_cache, "cpu_share": cpu_share, "n_max": n_max, "p_min": p_min, "threads": threads, "status": "FAILED_START"}

    v_boot, _, r_boot = get_mem()
    if v_boot > 7200:
        proc.kill(); proc.wait(); lf.close()
        return {"tag": tag, "head": head_name, "head_mib": head_mib, "moe_cache": moe_cache, "cpu_share": cpu_share, "n_max": n_max, "p_min": p_min, "threads": threads, "status": f"DESCARTADA_VRAM_BOOT ({v_boot})", "vram_used_mib": v_boot, "ram_gb": r_boot}

    try:
        w1 = chat_8k("Refactoriza smoothAngle(a, b, t) en JS ES6 modular sin dependencias.", 250)
        v1, _, r1 = get_mem()
        if v1 > 7220:
            raise RuntimeError(f"VRAM_EXCEEDED_W1={v1}")
        w2 = chat_8k("Implementa clampVec2(x, z, maxLen) sin alocar memoria.", 250)
        hot = chat_8k("Implementa updateDriftSlip(carState, surfaceMu, dt) para PSP Three.js con curva exponencial y recuperacion suave.", 400)
        v_peak, vf_peak, ram_peak = get_mem()
        lf.flush()
        acc_pct, mean_len = extract_accept(log_path)
        v_max = max(v_boot, v1, v_peak)
        r_max = max(r_boot, r1, ram_peak)
        if v_max > 7220:
            status = f"DESCARTADA_VRAM ({v_max})"
        elif v_max > 7180:
            status = f"OVER_TARGET_7180 ({v_max})"
        elif r_max > 21.5:
            status = f"WARN_RAM ({r_max})"
        else:
            status = "OK"
        res = {
            "tag": tag,
            "head": head_name,
            "head_mib": head_mib,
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
            "vram_used_mib": v_max,
            "vram_free_mib": vf_peak,
            "ram_gb": r_max,
        }
    except Exception as e:
        ve, _, re_gb = get_mem()
        res = {"tag": tag, "head": head_name, "head_mib": head_mib, "moe_cache": moe_cache, "cpu_share": cpu_share, "n_max": n_max, "p_min": p_min, "threads": threads, "status": f"DESCARTADA ({type(e).__name__}: {e})", "vram_used_mib": ve, "ram_gb": re_gb}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait()
        lf.close()

    print(json.dumps(res, ensure_ascii=False), flush=True)
    return res


def main():
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"runs": [], "summary": {}}
    runs_by_tag = {r["tag"]: r for r in data.get("runs", [])}

    def save():
        OUT.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def exec_once(tag, head_name, mib, share, n_max, p_min, thr):
        if tag in runs_by_tag and runs_by_tag[tag].get("status", "").startswith(("OK", "WARN_RAM", "OVER_TARGET")):
            return runs_by_tag[tag]
        r = run_case(tag, head_name, mib, share, n_max, p_min, thr)
        runs_by_tag[tag] = r
        data["runs"] = list(runs_by_tag.values())
        save()
        return r

    def is_safe(r):
        return r.get("status", "").startswith(("OK", "WARN_RAM")) and r.get("vram_used_mib", 9999) <= 7180

    # Step 1: Head duel + moe-cache-mib ceiling per head (2300 -> 2450 -> 2600 -> 2750 -> 2900)
    head_winners = []
    for head_name in ["Q4_K", "IQ4_XS", "Q3_K_M"]:
        safe_rows = []
        last_safe_mib = 2150
        stopped_mib = None
        for mib in [2300, 2450, 2600, 2750, 2900]:
            r = exec_once(f"h_{head_name}_m{mib}", head_name, mib, 0.85, 3, 0.75, 8)
            if not is_safe(r):
                stopped_mib = mib
                break
            safe_rows.append(r)
            last_safe_mib = mib
            if r["vram_used_mib"] >= 7050:
                break
        # Optional mid step (+75 MiB or -50 MiB) if under 7030 and next jumped >=7180
        if stopped_mib and safe_rows and safe_rows[-1]["vram_used_mib"] < 7030:
            mid = last_safe_mib + 75
            r_mid = exec_once(f"h_{head_name}_m{mid}", head_name, mid, 0.85, 3, 0.75, 8)
            if is_safe(r_mid):
                safe_rows.append(r_mid)
        if not safe_rows:
            # fallback lower step if 2300 exceeded 7180
            for mib in [2150, 2000]:
                r_low = exec_once(f"h_{head_name}_m{mib}", head_name, mib, 0.85, 3, 0.75, 8)
                if is_safe(r_low):
                    safe_rows.append(r_low)
                    break
        if safe_rows:
            best_for_head = max(safe_rows, key=lambda x: x["hot_gen_tps"])
            head_winners.append(best_for_head)

    head_winners.sort(key=lambda x: x["hot_gen_tps"], reverse=True)
    step1_win = head_winners[0]
    best_head = step1_win["head"]
    best_mib = step1_win["moe_cache"]

    # Step 2: cpu-share sweep on winning head + moe_cache
    share_rows = [step1_win]
    for sh in [0.70, 0.50, 0.30, 0.15, 0.00]:
        r = exec_once(f"sh_{sh:.2f}_{best_head}_m{best_mib}", best_head, best_mib, sh, 3, 0.75, 8)
        if is_safe(r):
            share_rows.append(r)
    share_rows.sort(key=lambda x: x["hot_gen_tps"], reverse=True)
    best_share = share_rows[0]["cpu_share"]
    second_share = share_rows[1]["cpu_share"] if len(share_rows) > 1 else best_share

    # Step 3a: n-max sweep (3, 4, 5, 6)
    nmax_rows = [share_rows[0]]
    for nm in [4, 5, 6]:
        r = exec_once(f"n{nm}_{best_head}_m{best_mib}_s{best_share:.2f}", best_head, best_mib, best_share, nm, 0.75, 8)
        if is_safe(r):
            nmax_rows.append(r)
    best_nmax_row = max(nmax_rows, key=lambda x: x["hot_gen_tps"])
    best_nmax = best_nmax_row["n_max"]

    # Step 3b: p-min sweep (0.75, 0.65, 0.55)
    pmin_rows = [best_nmax_row]
    for pm in [0.65, 0.55]:
        r = exec_once(f"p{pm:.2f}_{best_head}_m{best_mib}_n{best_nmax}", best_head, best_mib, best_share, best_nmax, pm, 8)
        if is_safe(r):
            pmin_rows.append(r)
    best_pmin_row = max(pmin_rows, key=lambda x: x["hot_gen_tps"])
    best_pmin = best_pmin_row["p_min"]

    # Step 3c: -t 7 vs -t 8
    r_t7 = exec_once(f"t7_{best_head}_m{best_mib}_n{best_nmax}_p{best_pmin:.2f}", best_head, best_mib, best_share, best_nmax, best_pmin, 7)
    thr_rows = [best_pmin_row] + ([r_t7] if is_safe(r_t7) else [])
    winner = max(thr_rows, key=lambda x: x["hot_gen_tps"])

    data["summary"] = {
        "best_head": best_head,
        "best_head_path": HEADS[best_head],
        "best_moe_cache_mib": best_mib,
        "best_cpu_share": best_share,
        "second_cpu_share": second_share,
        "best_n_max": best_nmax,
        "best_p_min": best_pmin,
        "best_threads": winner["threads"],
        "winner": winner,
        "head_winners": head_winners,
    }
    save()
    print("FASE1_40K_SUMMARY:", json.dumps(data["summary"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
