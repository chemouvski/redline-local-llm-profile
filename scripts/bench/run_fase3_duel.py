import json
import os
import pathlib
import re
import subprocess
import tempfile
import time
import urllib.request

LLAMA_EXE = r"E:\IA\llama.cpp\llama-server.exe"
TANDEM_EXE = r"E:\IA\tandem.cpp\build\bin\Release\llama-server.exe"
MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
MTP_Q3 = r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q3_K_M.gguf"

MAPA = pathlib.Path(r"E:\IA\mapa_redline_ligero.txt").read_text(encoding="utf-8")
C8 = pathlib.Path(r"E:\IA\bench_redline\ctx_trabajo_8k.txt").read_text(encoding="utf-8")
C35 = pathlib.Path(r"E:\IA\bench_redline\ctx_techo_35k.txt").read_text(encoding="utf-8")
POST_PSP_SRC = pathlib.Path(r"E:\redline-omega-psp-cloud\app\src\main\assets\www\js\render\post_psp.js").read_text(encoding="utf-8")
F2_PATH = pathlib.Path(r"E:\IA\bench_redline\fase2_40k_results.json")
OUT = pathlib.Path(r"E:\IA\bench_redline\fase3_duel_results.json")
PORT = 8089

# Prefijo congelado byte a byte compartido por los 3 roles
FROZEN_SYSTEM_PREFIX = (
    "Eres el sistema Triple de desarrollo de REDLINE: OMEGA (PSP/Three.js).\n"
    "REGLA DE ORO: Responde exactamente lo pedido en el bloque FINAL DE TURNO.\n"
    "- Si el turno indica [ROL: JEFE_LOW] o [ROL: JEFE_HIGH]: SOLO lectura, planificacion o diagnostico; PROHIBIDO emitir comandos bash o ediciones de archivo.\n"
    "- Si el turno indica [ROL: OBRERO]: ejecucion directa, codigo ES6 limpio o parche SEARCH/REPLACE minimo (<200 tokens).\n\n"
    + MAPA
)

TOOLS_UNIFIED = [
    {"type": "function", "function": {"name": "read_file", "description": "Lee un archivo por rango de lineas", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "start": {"type": "integer"}, "end": {"type": "integer"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "edit_file", "description": "Aplica parche SEARCH/REPLACE a un archivo", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}}, "required": ["path", "old", "new"]}}},
    {"type": "function", "function": {"name": "run_bash", "description": "Ejecuta comando de validacion (node --check, git status)", "parameters": {"type": "object", "properties": {"cmd": {"type": "string"}}, "required": ["cmd"]}}},
]

TOOLS_READONLY = [TOOLS_UNIFIED[0]]

BUG_CODE = """// physics_step_test.js
export class VehicleEntity {
  constructor(x, z, yawRad, halfW = 1.0, halfL = 2.2) {
    this.x = x; this.z = z; this.yaw = yawRad;
    this.halfW = halfW; this.halfL = halfL; this.vx = 0; this.vz = 0;
  }
  step(dt) { this.x += this.vx * dt; this.z += this.vz * dt; }
  intersectsBox(other) {
    return Math.abs(this.x - other.x) < (this.halfW + other.halfW) &&
           Math.abs(this.z - other.z) < (this.halfL + other.halfL);
  }
}
export function attachChapterInput(bus, onTrigger) {
  window.addEventListener("keydown", (e) => { if (e.code === "KeyE") onTrigger(e); });
  bus.on("chapter:load", () => attachChapterInput(bus, onTrigger));
}
"""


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


def stream_chat(messages, tools=None, max_tokens=450, thinking=False, effort=None, tool_choice="none"):
    payload = {
        "model": "qwen4-local",
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.15 if not thinking else 0.3,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": {"enable_thinking": thinking},
    }
    if tools is not None:
        payload["tools"] = tools
        payload["tool_choice"] = tool_choice
    if effort:
        payload["reasoning_effort"] = effort

    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    ttft = None
    content_parts = []
    reason_parts = []
    timings = {}

    with urllib.request.urlopen(req, timeout=900) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if data_str == "[DONE]":
                break
            chunk = json.loads(data_str)
            if "timings" in chunk and chunk["timings"]:
                timings = chunk["timings"]
            choices = chunk.get("choices") or []
            if choices:
                delta = choices[0].get("delta") or {}
                c = delta.get("content")
                rc = delta.get("reasoning_content")
                if (c or rc) and ttft is None:
                    ttft = time.perf_counter() - t0
                if c:
                    content_parts.append(c)
                if rc:
                    reason_parts.append(rc)

    total_wall = time.perf_counter() - t0
    if ttft is None:
        ttft = total_wall
    v_u, v_f, ram = get_mem()
    prompt_n = timings.get("prompt_n", 0)
    cache_n = timings.get("cache_n", 0)
    total_prompt = prompt_n + cache_n
    cache_pct = round((cache_n / total_prompt) * 100.0, 1) if total_prompt > 0 else 0.0
    return {
        "ttft_s": round(ttft, 2),
        "wall_s": round(total_wall, 2),
        "prompt_n": prompt_n,
        "cache_n": cache_n,
        "cache_pct": cache_pct,
        "prompt_tps": round(timings.get("prompt_per_second", 0.0), 2),
        "gen_n": timings.get("predicted_n", 0),
        "gen_tps": round(timings.get("predicted_per_second", 0.0), 2),
        "vram_used_mib": v_u,
        "vram_free_mib": v_f,
        "ram_gb": ram,
        "content": "".join(content_parts),
        "reasoning_len": len("".join(reason_parts)),
    }


def apply_and_check_patch(txt):
    m = re.search(r"<<<SEARCH\s*(.*?)\s*===\s*(.*?)\s*>>>", txt, re.S)
    if not m:
        return False, "NO_SEARCH_REPLACE_BLOCK"
    old_blk, new_blk = m.group(1), m.group(2)
    if old_blk not in POST_PSP_SRC:
        # try stripping minor leading/trailing whitespace
        if old_blk.strip() not in POST_PSP_SRC:
            return False, "SEARCH_NOT_FOUND_IN_FILE"
        old_blk = old_blk.strip()
        new_blk = new_blk.strip()
    patched = POST_PSP_SRC.replace(old_blk, new_blk, 1)
    ok, err = node_check_code(patched)
    return ok, ("OK" if ok else err)


def start_srv(engine, exe, moe_cache, threads, extra=None):
    stop_servers()
    log_path = pathlib.Path(r"E:\IA\bench_redline") / f"f3_duel_{engine}.log"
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
        "--spec-type", "draft-mtp", "-md", MTP_Q3,
        "--spec-draft-ngl", "999", "--spec-draft-p-min", "0.75", "--spec-draft-n-max", "6",
    ]
    if extra:
        cmd += extra
    if engine.startswith("tandem"):
        env["LLAMA_MTP_DRAFT_VOCAB"] = "100000"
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


def run_duel_for(tag, engine, exe, moe_cache, threads, extra):
    proc, lf, log_path = start_srv(tag, exe, moe_cache, threads, extra)
    if not proc:
        return {"tag": tag, "error": "FAILED_START"}

    out = {"tag": tag, "engine": engine, "moe_cache": moe_cache, "threads": threads, "turns": {}}
    base_8k_ctx = C8[len(MAPA):]  # mapa is already in FROZEN_SYSTEM_PREFIX!

    def strip_big(r):
        return {k: v for k, v in r.items() if k != "content"}

    try:
        # T1: Warmup frio 8K (Obrero off)
        r1 = stream_chat(
            [{"role": "system", "content": FROZEN_SYSTEM_PREFIX},
             {"role": "user", "content": base_8k_ctx + "\n\n[ROL: OBRERO] T1: Implementa helper clampDt(dt, maxDt = 0.05) en un unico bloque ```js ... ``` valido."}],
            tools=TOOLS_UNIFIED, max_tokens=300, thinking=False,
        )
        ok1, err1 = node_check_code(r1["content"])
        out["turns"]["T1_warmup_8k"] = strip_big(r1) | {"node_check": ok1, "err": err1}
        print(f"[{tag}] T1: ttft={r1['ttft_s']}s wall={r1['wall_s']}s cache={r1['cache_n']}/{r1['prompt_n']+r1['cache_n']} gen={r1['gen_tps']} vram={r1['vram_used_mib']} ram={r1['ram_gb']}", flush=True)

        # T2a: OpenCode split tools test (TOOLS_READONLY -> check if cache_n breaks!)
        r2_split = stream_chat(
            [{"role": "system", "content": FROZEN_SYSTEM_PREFIX},
             {"role": "user", "content": base_8k_ctx + "\n\n[ROL: JEFE_LOW] T2: Planifica en 5 lineas tocar 3 archivos reales (`js/core/main.js`, `js/render/camera_psp.js`, `js/render/post_psp.js`) para añadir efecto turbo blur."}],
            tools=TOOLS_READONLY, max_tokens=450, thinking=True, effort="low",
        )
        out["turns"]["T2_split_tools_check"] = strip_big(r2_split)
        print(f"[{tag}] T2_split_tools: ttft={r2_split['ttft_s']}s cache={r2_split['cache_n']} ({r2_split['cache_pct']}%) gen={r2_split['gen_tps']}", flush=True)

        # Re-warm T1 quickly if split tools wiped cache, then T2 unified tools!
        stream_chat(
            [{"role": "system", "content": FROZEN_SYSTEM_PREFIX},
             {"role": "user", "content": base_8k_ctx + "\n\n[ROL: OBRERO] Re-ancla prefijo OK en 1 linea."}],
            tools=TOOLS_UNIFIED, max_tokens=30, thinking=False,
        )
        r2 = stream_chat(
            [{"role": "system", "content": FROZEN_SYSTEM_PREFIX},
             {"role": "user", "content": base_8k_ctx + "\n\n[ROL: JEFE_LOW] T2: Planifica en 6 lineas en orden seguro tocar `js/core/main.js`, `js/render/camera_psp.js` y `js/render/post_psp.js` para añadir efecto turbo blur sin editar nada."}],
            tools=TOOLS_UNIFIED, max_tokens=450, thinking=True, effort="low",
        )
        out["turns"]["T2_jefe_low_unified"] = strip_big(r2)
        print(f"[{tag}] T2_unified: ttft={r2['ttft_s']}s wall={r2['wall_s']}s cache={r2['cache_n']} ({r2['cache_pct']}%) gen={r2['gen_tps']}", flush=True)

        # T3: Vuelta a Obrero off - Parche quirurgico <200 tok, TTFT <4s, wall <12s
        r3 = stream_chat(
            [{"role": "system", "content": FROZEN_SYSTEM_PREFIX},
             {"role": "user", "content": base_8k_ctx + "\n\n[ROL: OBRERO] T3 PARCHE QUIRURGICO (<180 tokens): En `js/render/post_psp.js` cambia `export const RETRO_WIDTH = 480;` y `export const RETRO_HEIGHT = 272;` devolviendo UNICAMENTE este bloque exacto:\n<<<SEARCH\nexport const RETRO_WIDTH = 480;\nexport const RETRO_HEIGHT = 272;\n===\nexport const RETRO_WIDTH = 480;\nexport const RETRO_HEIGHT = 272;\nexport const RETRO_PIXEL_SNAP = true;\n>>>"}],
            tools=TOOLS_UNIFIED, max_tokens=200, thinking=False,
        )
        ok3, err3 = apply_and_check_patch(r3["content"])
        out["turns"]["T3_obrero_patch"] = strip_big(r3) | {"patch_check": ok3, "err": err3}
        print(f"[{tag}] T3_patch: ttft={r3['ttft_s']}s wall={r3['wall_s']}s gen_n={r3['gen_n']} cache={r3['cache_n']} ({r3['cache_pct']}%) gen={r3['gen_tps']} ok={ok3}", flush=True)

        # T4: Jefe high aislado (bug 3D)
        r4 = stream_chat(
            [{"role": "system", "content": FROZEN_SYSTEM_PREFIX},
             {"role": "user", "content": "[ROL: JEFE_HIGH] T4 AISLADO: Diagnostica los 3 bugs criticos en 10-12 lineas exactas sin reescribir el archivo:\n\n" + BUG_CODE}],
            tools=TOOLS_UNIFIED, max_tokens=1000, thinking=True, effort="high",
        )
        t4_low = r4["content"].lower()
        bugs = int("dt" in t4_low or "clamp" in t4_low) + int("yaw" in t4_low or "obb" in t4_low or "rot" in t4_low) + int("listener" in t4_low or "addeventlistener" in t4_low or "recurs" in t4_low or "duplica" in t4_low)
        out["turns"]["T4_jefe_high"] = strip_big(r4) | {"bugs_of_3": bugs}
        print(f"[{tag}] T4_high: ttft={r4['ttft_s']}s wall={r4['wall_s']}s gen={r4['gen_tps']} bugs={bugs}/3", flush=True)

        # T5: Post-high vuelta a Obrero 8K (comprobar no enfriamiento >20%)
        r5 = stream_chat(
            [{"role": "system", "content": FROZEN_SYSTEM_PREFIX},
             {"role": "user", "content": base_8k_ctx + "\n\n[ROL: OBRERO] T5 POST-HIGH: Implementa `computeTurboBlurStrength(speedKmh, nitroActive)` en un bloque ```js ... ``` limpio y corto."}],
            tools=TOOLS_UNIFIED, max_tokens=320, thinking=False,
        )
        ok5, err5 = node_check_code(r5["content"])
        out["turns"]["T5_posthigh_obrero"] = strip_big(r5) | {"node_check": ok5, "err": err5}
        print(f"[{tag}] T5_posthigh: ttft={r5['ttft_s']}s wall={r5['wall_s']}s gen={r5['gen_tps']} ok={ok5} vram={r5['vram_used_mib']}", flush=True)

        # T6: 35K Techo RULER Jefe low
        c35_body = C35[len(MAPA):] if C35.startswith(MAPA[:60]) else C35
        r6 = stream_chat(
            [{"role": "system", "content": FROZEN_SYSTEM_PREFIX},
             {"role": "user", "content": c35_body + "\n\n[ROL: JEFE_LOW] T6 RULER 35K: Extrae `DAMAGE_MULT_CONST`, `DISTRICT_SECURE_CODE` y `PURSUIT_ESCALATION_THRESHOLD`, y calcula `(DAMAGE_MULT_CONST * PURSUIT_ESCALATION_THRESHOLD) - 102`."}],
            tools=TOOLS_UNIFIED, max_tokens=500, thinking=True, effort="low",
        )
        c6 = r6["content"]
        p6 = ("3.85" in c6 and "UMBRA-314" in c6 and "520" in c6 and "1900" in c6)
        out["turns"]["T6_ruler_35k"] = strip_big(r6) | {"ruler_pass": p6}
        print(f"[{tag}] T6_35k_ruler: pass={p6} wall={r6['wall_s']}s gen={r6['gen_tps']} vram={r6['vram_used_mib']} ram={r6['ram_gb']}", flush=True)

        # T7: 35K Techo Codigo Obrero off
        r7 = stream_chat(
            [{"role": "system", "content": FROZEN_SYSTEM_PREFIX},
             {"role": "user", "content": c35_body + "\n\n[ROL: OBRERO] T7 CODE 35K: Implementa `estimateNemesisChaseRisk(heatLevel, rainIntensity)` en un bloque ```js ... ``` ES6 limpio (<25 lineas)."}],
            tools=TOOLS_UNIFIED, max_tokens=450, thinking=False,
        )
        ok7, err7 = node_check_code(r7["content"])
        out["turns"]["T7_code_35k"] = strip_big(r7) | {"node_check": ok7, "err": err7}
        print(f"[{tag}] T7_35k_code: ok={ok7} wall={r7['wall_s']}s cache={r7['cache_n']} gen={r7['gen_tps']} vram={r7['vram_used_mib']} ram={r7['ram_gb']}", flush=True)

        t_sum = round(r2["wall_s"] + r3["wall_s"] + r4["wall_s"] + r5["wall_s"] + r6["wall_s"] + r7["wall_s"], 2)
        out["clock_total_t2_t7_s"] = t_sum
    except Exception as e:
        out["exception"] = f"{type(e).__name__}: {e}"
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        lf.close()

    all_d = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    all_d[tag] = out
    OUT.write_text(json.dumps(all_d, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


if __name__ == "__main__":
    # 1) Quick test tandem m2650_t8 to verify if tandem can match llama's 2650 MiB cache under 7150 MiB!
    from run_fase2_tandem40k import run_one
    r_tan_2650 = run_one("tandem.cpp", TANDEM_EXE, "tandem_Q3_K_M_m2650_t8", "Q3_K_M", 2650, 8, 6, 0.75, vram_limit=7150)
    f2 = json.loads(F2_PATH.read_text(encoding="utf-8"))
    f2["tandem_40k"].append(r_tan_2650)
    if r_tan_2650.get("status", "").startswith(("OK", "WARN_RAM")) and r_tan_2650.get("hot_gen_tps", 0) > f2["winners"]["tandem"].get("hot_gen_tps", 0):
        f2["winners"]["tandem"] = r_tan_2650
    F2_PATH.write_text(json.dumps(f2, indent=2, ensure_ascii=False), encoding="utf-8")

    # 2) Fase 3 Continuous Duel: llama.cpp winner vs tandem.cpp FA_ALL_QUANTS=ON winner
    l_win = f2["winners"]["llama"]
    t_win = f2["winners"]["tandem"]

    run_duel_for(
        "llama_40k", "llama.cpp", LLAMA_EXE,
        l_win["moe_cache"], l_win["threads"],
        ["--cache-reuse", "256", "--moe-cache-cpu-share", str(l_win["cpu_share"])],
    )
    run_duel_for(
        "tandem_40k", "tandem.cpp", TANDEM_EXE,
        t_win["moe_cache"], t_win["threads"],
        [],
    )
