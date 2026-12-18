import json
import os
import pathlib
import re
import subprocess
import tempfile
import time
import urllib.request

EXE = r"E:\IA\tandem.cpp\llama-server.exe"
MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
MTP_Q4 = r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q4_K.gguf"
C14 = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_14k.txt").read_text(encoding="utf-8")
C45 = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_45k.txt").read_text(encoding="utf-8")
OUT = pathlib.Path(r"E:\IA\bench_redline\tandem_verify_results.json")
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


def node_check_code(text):
    m = re.findall(r"```(?:javascript|js|mjs)?\s*(.*?)```", text, re.S | re.I)
    code = m[0] if m else text
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        p = tf.name
    try:
        r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
        return r.returncode == 0, (r.stderr or "").strip()[:160]
    finally:
        pathlib.Path(p).unlink(missing_ok=True)


def chat(prompt, max_tokens=320, effort=None, thinking=False, corpus=C14):
    payload = {
        "model": "qwen4-local",
        "messages": [
            {"role": "system", "content": "Responde directo y preciso para REDLINE: OMEGA."},
            {"role": "user", "content": corpus + "\n\nTAREA:\n" + prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.15 if not thinking else 0.3,
        "chat_template_kwargs": {"enable_thinking": thinking},
    }
    if effort:
        payload["reasoning_effort"] = effort
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=1800) as r:
        resp = json.loads(r.read().decode("utf-8"))
    wall = time.perf_counter() - t0
    msg = resp["choices"][0]["message"]
    timings = resp.get("timings", {})
    v_u, v_f, ram = get_mem()
    return {
        "wall_s": round(wall, 2),
        "gen_tps": round(timings.get("predicted_per_second", 0.0), 2),
        "prompt_tps": round(timings.get("prompt_per_second", 0.0), 2),
        "gen_n": timings.get("predicted_n", 0),
        "prompt_n": timings.get("prompt_n", 0),
        "cache_n": timings.get("cache_n", 0),
        "content": msg.get("content") or "",
        "vram_used_mib": v_u,
        "vram_free_mib": v_f,
        "ram_gb": ram,
    }


def start_srv(args, log_name):
    stop_servers()
    log_path = pathlib.Path(r"E:\IA\bench_redline") / log_name
    lf = open(log_path, "w", encoding="utf-8", errors="replace")
    env = os.environ.copy()
    env["LLAMA_MTP_DRAFT_VOCAB"] = "100000"
    base = [
        EXE, "-m", MODEL, "--alias", "qwen4-local",
        "-fit", "off", "-ot", "per_layer_token_embd=CPU",
        "-fa", "on", "-ctk", "q8_0", "-ctv", "q4_0",
        "-b", "2048", "-ub", "256", "-t", "8", "-tb", "12", "-np", "1",
        "--cache-ram", "0", "--no-mmproj", "--no-reasoning-preserve",
        "--host", "127.0.0.1", "--port", str(PORT),
    ] + args
    proc = subprocess.Popen(base, stdout=lf, stderr=subprocess.STDOUT, env=env)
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


def last_mtp(log_path):
    for l in reversed(log_path.read_text(encoding="utf-8", errors="replace").splitlines()):
        if "draft acceptance" in l.lower():
            return l.strip()
    return ""


def main():
    mtp = ["--spec-type", "draft-mtp", "-md", MTP_Q4, "--spec-draft-ngl", "999", "--spec-draft-p-min", "0.75", "--spec-draft-n-max", "3"]
    results = {}

    # 1) D_128k_mtp_m950_n3
    proc, lf, lp = start_srv(["-c", "131072", "-ngl", "99", "-cmoe", "--moe-cache-mib", "950"] + mtp, "D_128k_mtp_m950_n3.log")
    if proc:
        try:
            w1 = chat("Refactoriza un helper smoothAngle(a,b,t) en JS ES6.", 280)
            w2 = chat("Escribe clampVector2D(vx,vz,maxMag) en JS limpio.", 280)
            hot = chat("Implementa applyDriftFrictionSurface(state, surfaceType, dt) para seco, mojado, grava y hielo.", 450)
            results["D_128k_mtp_m950_n3"] = {
                "w1_gen": w1["gen_tps"], "w1_prompt": w1["prompt_tps"], "w2_gen": w2["gen_tps"],
                "hot_gen_tps": hot["gen_tps"], "hot_prompt_tps": hot["prompt_tps"],
                "vram_used_mib": hot["vram_used_mib"], "vram_free_mib": hot["vram_free_mib"],
                "ram_gb": hot["ram_gb"], "mtp_log": last_mtp(lp),
            }
        except Exception as e:
            results["D_128k_mtp_m950_n3"] = {"error": f"{type(e).__name__}: {e}"}
        finally:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
            lf.close()

    # 2) tandem 64k 45k check
    proc, lf, lp = start_srv(["-c", "65536", "-ngl", "99", "-cmoe", "--moe-cache-mib", "2000"] + mtp, "tandem_64k_45k.log")
    if proc:
        try:
            r45 = chat("Extrae `DAMAGE_MULT_CONST`, `DISTRICT_SECURE_CODE` y `PURSUIT_ESCALATION_THRESHOLD` y calcula `(DAMAGE_MULT_CONST * PURSUIT_ESCALATION_THRESHOLD) - 312`.",
                       max_tokens=700, effort="low", thinking=True, corpus=C45)
            pass45 = ("3.4" in r45["content"] and "NEON-908" in r45["content"] and "680" in r45["content"] and "2000" in r45["content"])
            m_r = last_mtp(lp)
            c45 = chat("Implementa `evaluateNemesisAcousticThreat(rpm, exhaustMod, pineCover)` en un unico bloque ```js ... ``` valido.",
                       max_tokens=900, thinking=False, corpus=C45)
            ok45, err45 = node_check_code(c45["content"])
            m_c = last_mtp(lp)
            results["tandem_64k_45k"] = {
                "ruler_45k": {k: v for k, v in r45.items() if k != "content"} | {"ruler_pass": pass45, "mtp_log": m_r},
                "code_45k": {k: v for k, v in c45.items() if k != "content"} | {"node_check": ok45, "err": err45, "mtp_log": m_c},
            }
        except Exception as e:
            results["tandem_64k_45k"] = {"error": f"{type(e).__name__}: {e}"}
        finally:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
            lf.close()

    OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(results, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
