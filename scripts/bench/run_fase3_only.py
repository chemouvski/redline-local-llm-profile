import json
import pathlib
import subprocess
import time
import urllib.request

import run_fase2_3 as base_mod

EXE = r"E:\IA\llama.cpp\llama-server.exe"
MODEL = base_mod.MODEL
MTP_Q4 = base_mod.MTP_Q4
C14 = base_mod.C14
C45 = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_45k.txt").read_text(encoding="utf-8")
OUT = pathlib.Path(r"E:\IA\bench_redline\fase3_fix_results.json")
PORT = 8089


def call_1800(messages, max_tokens=900, effort=None, thinking=False):
    payload = {
        "model": "qwen4-local",
        "messages": messages,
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
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    timings = resp.get("timings", {})
    v_u, v_f, ram = base_mod.get_mem()
    return {
        "wall_s": round(wall, 2),
        "prompt_n": timings.get("prompt_n", 0),
        "cache_n": timings.get("cache_n", 0),
        "prompt_tps": round(timings.get("prompt_per_second", 0.0), 2),
        "gen_n": timings.get("predicted_n", 0),
        "gen_tps": round(timings.get("predicted_per_second", 0.0), 2),
        "reasoning_chars": len(reasoning),
        "content_chars": len(content),
        "content": content,
        "vram_used_mib": v_u,
        "vram_free_mib": v_f,
        "ram_gb": ram,
    }


def run_profile(tag, extra_args):
    base_mod.stop_servers()
    log_path = pathlib.Path(r"E:\IA\bench_redline") / f"f3_{tag}.log"
    lf = open(log_path, "w", encoding="utf-8", errors="replace")
    cmd = [
        EXE, "-m", MODEL, "--alias", "qwen4-local",
        "-fit", "off", "-ot", "per_layer_token_embd=CPU",
        "-fa", "on", "-ctk", "q8_0", "-ctv", "q4_0",
        "-b", "2048", "-ub", "256", "-t", "8", "-tb", "12", "-np", "1",
        "--cache-reuse", "256", "--cache-ram", "0",
        "--no-mmproj", "--no-reasoning-preserve",
        "--host", "127.0.0.1", "--port", str(PORT),
    ] + extra_args
    proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
    for _ in range(90):
        if proc.poll() is not None:
            break
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(1)

    res = {"tag": tag}
    ln = 0
    try:
        # 14K non-truncated code check (also warms up cache)
        r3 = call_1800([{"role": "system", "content": "Obrero JS/Three.js. Devuelve un bloque ```js ... ``` completo y conciso (15-25 lineas)."},
                        {"role": "user", "content": C14 + "\n\nImplementa `updateDiagonalChaseCamera(camState, carState, dt)` completo en <= 25 lineas."}], max_tokens=900, thinking=False)
        ok3, err3, l3 = base_mod.node_check_code(r3["content"])
        ln, acc3, _ = base_mod.extract_last_accept(log_path, ln)
        res["code14k_full"] = {k: v for k, v in r3.items() if k != "content"} | {"node_check": ok3, "err": err3, "lines": l3, "mtp": acc3 or ""}
        print(f"[{tag}] code14k: ok={ok3} | gen={r3['gen_tps']} | prompt={r3['prompt_tps']} | lines={l3}", flush=True)

        # 45K RULER
        r45a = call_1800([{"role": "user", "content": C45 + "\n\nFASE 3 RULER 45K: Extrae `DAMAGE_MULT_CONST`, `DISTRICT_SECURE_CODE` y `PURSUIT_ESCALATION_THRESHOLD` y calcula `(DAMAGE_MULT_CONST * PURSUIT_ESCALATION_THRESHOLD) - 312`."}], max_tokens=700, effort="low", thinking=True)
        pass45 = ("3.4" in r45a["content"] and "NEON-908" in r45a["content"] and "680" in r45a["content"] and "2000" in r45a["content"])
        ln, acc45a, _ = base_mod.extract_last_accept(log_path, ln)
        res["ruler_45k_low"] = {k: v for k, v in r45a.items() if k != "content"} | {"ruler_pass": pass45, "mtp": acc45a or ""}
        print(f"[{tag}] ruler45k: pass={pass45} | gen={r45a['gen_tps']} | prompt={r45a['prompt_tps']} | tokens={r45a['prompt_n']} | vram={r45a['vram_used_mib']}", flush=True)

        # 45K Code
        r45b = call_1800([{"role": "system", "content": "Obrero JS/Three.js. Devuelve un bloque ```js ... ``` completo y conciso (<= 25 lineas)."},
                          {"role": "user", "content": C45 + "\n\nFASE 3 CODE 45K: Implementa `evaluateNemesisAcousticThreat(rpm, exhaustMod, pineCover)` completo en JS ES6."}], max_tokens=900, thinking=False)
        ok45, err45, l45 = base_mod.node_check_code(r45b["content"])
        ln, acc45b, _ = base_mod.extract_last_accept(log_path, ln)
        res["code_45k_off"] = {k: v for k, v in r45b.items() if k != "content"} | {"node_check": ok45, "err": err45, "lines": l45, "mtp": acc45b or ""}
        print(f"[{tag}] code45k: ok={ok45} | gen={r45b['gen_tps']} | prompt={r45b['prompt_tps']} | vram={r45b['vram_used_mib']}", flush=True)

    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        lf.close()

    all_d = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    all_d[tag] = res
    OUT.write_text(json.dumps(all_d, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    mtp = ["--spec-type", "draft-mtp", "-md", MTP_Q4, "--spec-draft-ngl", "999", "--spec-draft-p-min", "0.75"]
    run_profile("64k_mtp", ["-c", "65536", "-ngl", "99", "-cmoe", "--moe-cache-mib", "2000", "--moe-cache-cpu-share", "0.85"] + mtp + ["--spec-draft-n-max", "3"])
    run_profile("128k_mtp", ["-c", "131072", "-ngl", "99", "-cmoe", "--moe-cache-mib", "950", "--moe-cache-cpu-share", "0.85"] + mtp + ["--spec-draft-n-max", "2"])
