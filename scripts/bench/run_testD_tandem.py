import json
import os
import pathlib
import subprocess
import time
import urllib.request

EXE = r"E:\IA\tandem.cpp\llama-server.exe"
MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
MTP_Q4 = r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q4_K.gguf"
CORPUS_14K = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_14k.txt").read_text(encoding="utf-8")
OUT_JSON = pathlib.Path(r"E:\IA\bench_redline\testD_tandem_results.json")
PORT = 8089

BASE = [
    "-m", MODEL, "--alias", "qwen4-local",
    "-fit", "off", "-ot", "per_layer_token_embd=CPU",
    "-fa", "on", "-ctk", "q8_0", "-ctv", "q4_0",
    "-b", "2048", "-ub", "256", "-t", "8", "-tb", "12", "-np", "1",
    "--cache-reuse", "256", "--cache-ram", "0",
    "--no-mmproj", "--no-reasoning-preserve",
    "--host", "127.0.0.1", "--port", str(PORT),
]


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


def chat(prompt, max_tokens=320):
    payload = json.dumps({
        "model": "qwen4-local",
        "messages": [
            {"role": "system", "content": "Obrero JS/Three.js de REDLINE: OMEGA. Responde solo con codigo limpio y conciso."},
            {"role": "user", "content": CORPUS_14K + "\n\nTAREA:\n" + prompt},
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
    with urllib.request.urlopen(req, timeout=900) as r:
        resp = json.loads(r.read().decode("utf-8"))
    wall = time.perf_counter() - t0
    timings = resp.get("timings", {})
    return {
        "wall": round(wall, 2),
        "gen_tps": round(timings.get("predicted_per_second", 0.0), 2),
        "prompt_tps": round(timings.get("prompt_per_second", 0.0), 2),
        "gen_n": timings.get("predicted_n", 0),
        "prompt_n": timings.get("prompt_n", 0),
        "cache_n": timings.get("cache_n", 0),
    }


def run_case(label, extra_args, use_mtp=False):
    stop_servers()
    log_path = pathlib.Path(r"E:\IA\bench_redline") / f"{label}.log"
    lf = open(log_path, "w", encoding="utf-8", errors="replace")
    env = os.environ.copy()
    if use_mtp:
        env["LLAMA_MTP_DRAFT_VOCAB"] = "100000"
    proc = subprocess.Popen([EXE] + BASE + extra_args, stdout=lf, stderr=subprocess.STDOUT, env=env)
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
        return {"label": label, "status": "FAILED_START"}

    v0, _, r0 = get_mem()
    if v0 > 7350 or r0 > 21.5:
        proc.kill(); proc.wait(); lf.close()
        return {"label": label, "status": f"DESCARTADA_MEM_BOOT (VRAM={v0}, RAM={r0})"}

    try:
        w1 = chat("Refactoriza la funcion de gestion de camara diagonal en un bloque limpio de JS sin dependencias.", max_tokens=280)
        v1, _, _ = get_mem()
        if v1 > 7350:
            raise RuntimeError(f"VRAM_EXCEEDED_W1={v1}")
        w2 = chat("Anade un helper compacto para suavizar la inclinacion pitch/roll de suspension en curvas cerradas.", max_tokens=280)
        m = chat("Implementa una funcion completa `applyDriftFrictionSurface(state, surfaceType, dt)` para seco, mojado, grava y hielo.", max_tokens=450)
        v2, vf2, r2 = get_mem()
        status = "OK" if v2 <= 7250 and r2 <= 21.5 else f"WARN_MEM (VRAM={v2}, RAM={r2})"
        res = {
            "label": label,
            "status": status,
            "w1_gen": w1["gen_tps"],
            "w1_prompt": w1["prompt_tps"],
            "w2_gen": w2["gen_tps"],
            "hot_gen_tps": m["gen_tps"],
            "hot_prompt_tps": m["prompt_tps"],
            "hot_gen_n": m["gen_n"],
            "hot_cache_n": m["cache_n"],
            "vram_used_mib": v2,
            "vram_free_mib": vf2,
            "ram_gb": r2,
        }
    except Exception as e:
        v_err, _, r_err = get_mem()
        res = {"label": label, "status": f"DESCARTADA ({type(e).__name__}: {e})", "vram_used_mib": v_err, "ram_gb": r_err}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait()
        lf.close()

    log_txt = log_path.read_text(encoding="utf-8", errors="replace")
    for line in reversed(log_txt.splitlines()):
        low = line.lower()
        if "moe" in low and ("hit" in low or "cache" in low):
            res.setdefault("moe_log", line.strip()[-120:])
        if "draft" in low and ("accept" in low or "%" in low):
            res.setdefault("mtp_log", line.strip()[-120:])

    print(json.dumps(res, ensure_ascii=False), flush=True)
    return res


def main():
    results = json.loads(OUT_JSON.read_text(encoding="utf-8")) if OUT_JSON.exists() else {}
    mtp_args = ["--spec-type", "draft-mtp", "-md", MTP_Q4, "--spec-draft-ngl", "999", "--spec-draft-p-min", "0.75"]
    cases = [
        ("D_128k_nomtp", ["-c", "131072", "-ngl", "99", "-cmoe", "--moe-cache-mib", "1950", "--moe-cache-cpu-share", "0.85"], False),
        ("D_64k_nomtp", ["-c", "65536", "-ngl", "99", "-cmoe", "--moe-cache-mib", "2800", "--moe-cache-cpu-share", "0.85"], False),
        ("D_32k_nomtp", ["-c", "32768", "-ngl", "99", "-cmoe", "--moe-cache-mib", "3250", "--moe-cache-cpu-share", "0.85"], False),
        ("D_128k_mtp_n2", ["-c", "131072", "-ngl", "99", "-cmoe", "--moe-cache-mib", "950", "--moe-cache-cpu-share", "0.85"] + mtp_args + ["--spec-draft-n-max", "2"], True),
        ("D_128k_mtp_n3", ["-c", "131072", "-ngl", "99", "-cmoe", "--moe-cache-mib", "1150", "--moe-cache-cpu-share", "0.85"] + mtp_args + ["--spec-draft-n-max", "3"], True),
        ("D_64k_mtp_n2", ["-c", "65536", "-ngl", "99", "-cmoe", "--moe-cache-mib", "1750", "--moe-cache-cpu-share", "0.85"] + mtp_args + ["--spec-draft-n-max", "2"], True),
        ("D_64k_mtp_n3", ["-c", "65536", "-ngl", "99", "-cmoe", "--moe-cache-mib", "2000", "--moe-cache-cpu-share", "0.85"] + mtp_args + ["--spec-draft-n-max", "3"], True),
        ("D_32k_mtp_n2", ["-c", "32768", "-ngl", "99", "-cmoe", "--moe-cache-mib", "2150", "--moe-cache-cpu-share", "0.85"] + mtp_args + ["--spec-draft-n-max", "2"], True),
        ("D_32k_mtp_n3", ["-c", "32768", "-ngl", "99", "-cmoe", "--moe-cache-mib", "2400", "--moe-cache-cpu-share", "0.85"] + mtp_args + ["--spec-draft-n-max", "3"], True),
    ]
    for name, args, use_mtp in cases:
        if name in results and results[name].get("status") == "OK":
            continue
        r = run_case(name, args, use_mtp=use_mtp)
        results[name] = r
        OUT_JSON.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
