import json
import os
import pathlib
import re
import subprocess
import time
import urllib.request

EXE = r"E:\IA\tandem.cpp\build\bin\Release\llama-server.exe"
MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
HEADS = {
    "Q3_K_M": r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q3_K_M.gguf",
    "IQ4_XS": r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-IQ4_XS.gguf",
}
C8 = pathlib.Path(r"E:\IA\bench_redline\ctx_trabajo_8k.txt").read_text(encoding="utf-8")
C14 = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_14k.txt").read_text(encoding="utf-8")
C35 = pathlib.Path(r"E:\IA\bench_redline\ctx_techo_35k.txt").read_text(encoding="utf-8")
C45 = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_45k.txt").read_text(encoding="utf-8")
OUT = pathlib.Path(r"E:\IA\bench_redline\nivel1_and_128k_real.json")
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


def chat_call(corpus, prompt, max_tokens=300, thinking=False):
    payload = json.dumps({
        "model": "qwen4-local",
        "messages": [
            {"role": "system", "content": "Obrero JS/Three.js REDLINE: OMEGA. Codigo ES6 limpio y directo."},
            {"role": "user", "content": corpus + "\n\nTAREA:\n" + prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.15,
        "chat_template_kwargs": {"enable_thinking": thinking},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/v1/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=900) as r:
        resp = json.loads(r.read().decode("utf-8"))
    wall = time.perf_counter() - t0
    tm = resp.get("timings", {})
    v_u, v_f, ram = get_mem()
    return {
        "wall_s": round(wall, 2),
        "prompt_n": tm.get("prompt_n", 0),
        "cache_n": tm.get("cache_n", 0),
        "prompt_tps": round(tm.get("prompt_per_second", 0.0), 2),
        "gen_n": tm.get("predicted_n", 0),
        "gen_tps": round(tm.get("predicted_per_second", 0.0), 2),
        "vram_used_mib": v_u,
        "vram_free_mib": v_f,
        "ram_gb": ram,
    }


def extract_last_accept(log_path):
    txt = log_path.read_text(encoding="utf-8", errors="replace")
    matches = re.findall(
        r"draft acceptance\s*=\s*([0-9.]+)\s*\(\s*(\d+)\s+accepted\s*/\s*(\d+)\s+generated\).*mean len\s*=\s*([0-9.]+)",
        txt,
    )
    if not matches:
        return None, None
    last = matches[-1]
    return round(float(last[0]) * 100.0, 2), float(last[3])


def start_tandem(tag, ctx, head_name, moe_cache, n_max, nivel1=False):
    stop_servers()
    log_path = pathlib.Path(r"E:\IA\bench_redline") / f"n1_{tag}.log"
    lf = open(log_path, "w", encoding="utf-8", errors="replace")
    env = os.environ.copy()
    env["LLAMA_MTP_DRAFT_VOCAB"] = "100000"
    ot_val = "per_layer_token_embd=CPU"
    tb_val = "12"
    spec_extra = ["--spec-draft-ngl", "999", "--spec-draft-p-min", "0.75", "--spec-draft-n-max", str(n_max)]

    if nivel1:
        env["LLAMA_MOE_VRAM_FREQ"] = "auto"
        env["LLAMA_MOE_DRAFT_CUT"] = "auto"
        ot_val = r"^token_embd\.weight=CUDA0,per_layer_token_embd=CPU"
        tb_val = "8"
        spec_extra = ["--spec-draft-ngl", "999", "--spec-draft-sampling", "probabilistic", "--spec-draft-n-max", str(n_max), "-bs"]

    cmd = [
        EXE, "-m", MODEL, "--alias", "qwen4-local",
        "--host", "127.0.0.1", "--port", str(PORT),
        "-c", str(ctx), "-fit", "off", "-ngl", "99", "-cmoe",
        "--moe-cache-mib", str(moe_cache),
        "-ot", ot_val,
        "-fa", "on", "-ctk", "q8_0", "-ctv", "q4_0",
        "-b", "2048", "-ub", "256",
        "-t", "8", "-tb", tb_val, "-np", "1",
        "--cache-ram", "0", "--no-mmproj", "--no-reasoning-preserve",
        "--slot-save-path", r"E:\IA\slot_cache",
        "--spec-type", "draft-mtp", "-md", HEADS[head_name],
    ] + spec_extra

    proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env)
    for _ in range(90):
        if proc.poll() is not None:
            break
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1) as r:
                if r.status == 200:
                    return proc, lf, log_path
        except Exception:
            time.sleep(1)
    proc.kill(); proc.wait(); lf.close()
    return None, None, log_path


def bench_8k(tag, ctx, head_name, moe_cache, n_max, nivel1=False, vram_cap=7200):
    proc, lf, lp = start_tandem(tag, ctx, head_name, moe_cache, n_max, nivel1=nivel1)
    if not proc:
        return {"tag": tag, "status": "FAILED_START"}
    v0, vf0, r0 = get_mem()
    if v0 > vram_cap:
        proc.kill(); proc.wait(); lf.close()
        return {"tag": tag, "status": f"DESCARTADA_VRAM_BOOT ({v0})", "vram_used_mib": v0, "ram_gb": r0}
    try:
        w1 = chat_call(C8, "Refactoriza smoothAngle(a, b, t) en JS ES6 modular sin dependencias.", 250)
        w2 = chat_call(C8, "Implementa clampVec2(x, z, maxLen) sin alocar memoria.", 250)
        hot = chat_call(C8, "Implementa updateDriftSlip(carState, surfaceMu, dt) para PSP Three.js con curva exponencial y recuperacion suave.", 400)
        lf.flush()
        acc_hot, mlen_hot = extract_last_accept(lp)
        patch = chat_call(C8, "Devuelve SOLO una funcion corta `applyRetroSnap(x, step = 2)` en JS ES6 (10-15 lineas).", 160)
        lf.flush()
        acc_p, mlen_p = extract_last_accept(lp)
        vmax = max(v0, w1["vram_used_mib"], w2["vram_used_mib"], hot["vram_used_mib"], patch["vram_used_mib"])
        rmax = max(r0, w1["ram_gb"], w2["ram_gb"], hot["ram_gb"], patch["ram_gb"])
        res = {
            "tag": tag, "ctx": ctx, "head": head_name, "moe_cache": moe_cache, "n_max": n_max, "nivel1": nivel1,
            "status": "OK" if vmax <= vram_cap else f"OVER_VRAM ({vmax})",
            "w1_prompt_tps": w1["prompt_tps"],
            "w1_gen_tps": w1["gen_tps"],
            "w2_gen_tps": w2["gen_tps"],
            "hot_400_tps": hot["gen_tps"],
            "hot_prompt_tps": hot["prompt_tps"],
            "hot_accept_pct": acc_hot,
            "hot_mean_len": mlen_hot,
            "short_160_tps": patch["gen_tps"],
            "short_accept_pct": acc_p,
            "vram_peak_mib": vmax,
            "vram_free_mib": patch["vram_free_mib"],
            "ram_peak_gb": rmax,
        }
    except Exception as e:
        ve, _, re_gb = get_mem()
        res = {"tag": tag, "status": f"ERR ({type(e).__name__}: {e})", "vram_peak_mib": ve, "ram_peak_gb": re_gb}
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        lf.close()
    print(json.dumps(res, ensure_ascii=False), flush=True)
    return res


def bench_128k_full(tag, moe_cache, n_max, nivel1):
    proc, lf, lp = start_tandem(tag, 131072, "Q3_K_M", moe_cache, n_max, nivel1=nivel1)
    if not proc:
        return {"tag": tag, "status": "FAILED_START"}
    v0, _, r0 = get_mem()
    if v0 > 7200:
        proc.kill(); proc.wait(); lf.close()
        return {"tag": tag, "status": f"DESCARTADA_VRAM_BOOT ({v0})", "vram_boot_mib": v0}
    out = {"tag": tag, "moe_cache": moe_cache, "n_max": n_max, "nivel1": nivel1, "vram_boot_mib": v0, "ram_boot_gb": r0}
    try:
        # 1) 8K + 14K
        r8_w = chat_call(C8, "Refactoriza smoothAngle(a, b, t) en JS ES6.", 220)
        r8_hot = chat_call(C8, "Implementa clampVec2(x, z, maxLen) y lerpVec2(a, b, t) en JS ES6.", 320)
        lf.flush(); acc8, _ = extract_last_accept(lp)
        r14 = chat_call(C14, "Implementa applyDriftFrictionSurface(state, surfaceType, dt) para seco, mojado, grava y hielo.", 420)
        lf.flush(); acc14, _ = extract_last_accept(lp)
        # 2) 35K + 45K
        r35 = chat_call(C35, "Implementa estimateNemesisChaseRisk(heatLevel, rainIntensity) en JS ES6 limpio (<25 lineas).", 320)
        lf.flush(); acc35, _ = extract_last_accept(lp)
        r45 = chat_call(C45, "Implementa evaluateNemesisAcousticThreat(rpm, exhaustMod, pineCover) en JS ES6 limpio (<25 lineas).", 320)
        lf.flush(); acc45, _ = extract_last_accept(lp)
        out["ctx_8k"] = r8_hot | {"w1_prompt_tps": r8_w["prompt_tps"], "accept_pct": acc8}
        out["ctx_14k"] = r14 | {"accept_pct": acc14}
        out["ctx_35k"] = r35 | {"accept_pct": acc35}
        out["ctx_45k"] = r45 | {"accept_pct": acc45}
        out["vram_peak_mib"] = max(v0, r8_hot["vram_used_mib"], r14["vram_used_mib"], r35["vram_used_mib"], r45["vram_used_mib"])
        out["ram_peak_gb"] = max(r0, r8_hot["ram_gb"], r14["ram_gb"], r35["ram_gb"], r45["ram_gb"])
        out["status"] = "OK" if out["vram_peak_mib"] <= 7200 else f"OVER_VRAM ({out['vram_peak_mib']})"
    except Exception as e:
        ve, _, re_gb = get_mem()
        out["status"] = f"ERR ({type(e).__name__}: {e})"
        out["vram_peak_mib"] = ve
        out["ram_peak_gb"] = re_gb
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        lf.close()
    print("128K_FULL:", json.dumps(out, ensure_ascii=False), flush=True)
    return out


def main():
    data = {"opt_40k": [], "real_128k": []}

    def save():
        OUT.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    # Part A: 40K Nivel 1 flags duel
    for tag, h, mib, nm, n1 in [
        ("40k_current_Q3_n6", "Q3_K_M", 1850, 6, False),
        ("40k_nivel1_Q3_n3", "Q3_K_M", 1850, 3, True),
        ("40k_nivel1_Q3_n6", "Q3_K_M", 1850, 6, True),
        ("40k_nivel1_IQ4XS_n3", "IQ4_XS", 1850, 3, True),
    ]:
        data["opt_40k"].append(bench_8k(tag, 40960, h, mib, nm, nivel1=n1, vram_cap=7150))
        save()

    ok_40k = [r for r in data["opt_40k"] if r.get("status") == "OK"]
    best_40k = max(ok_40k, key=lambda x: (x["hot_400_tps"] + x["short_160_tps"]) / 2.0)
    use_n1 = best_40k["nivel1"]
    best_nm = best_40k["n_max"]

    # Part B: Real 128K (-c 131072) on tandem.cpp FA_ALL + Q3_K_M
    # Try m=1100 first (since Q4_K m1150 was 7273 MiB and Q3_K_M saves ~172 MiB -> ~7050 MiB); fallback to 950 if >7180
    r128 = bench_128k_full("128k_tandem_fa_Q3_m1100", 1100, 3 if use_n1 else best_nm, nivel1=use_n1)
    data["real_128k"].append(r128)
    save()
    if not r128.get("status", "").startswith("OK"):
        r128_fb = bench_128k_full("128k_tandem_fa_Q3_m950", 950, 3, nivel1=use_n1)
        data["real_128k"].append(r128_fb)
        save()

    # Also test opposite nivel1 setting on 128K 8K+14K quick if needed for apples-to-apples
    r128_alt = bench_8k("128k_8k_check_std_vs_n1", 131072, "Q3_K_M", 1050, 3, nivel1=(not use_n1), vram_cap=7200)
    data["real_128k"].append(r128_alt)
    save()


if __name__ == "__main__":
    main()
