import json
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import urllib.request

MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
MTP_Q4 = r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q4_K.gguf"
REPO_ESTADO = pathlib.Path(r"E:\redline-omega-psp-cloud\ESTADO_NOCTURNO.md").read_text(encoding="utf-8", errors="replace")
C14 = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_14k.txt").read_text(encoding="utf-8")
if "ESTADO_NOCTURNO" not in C14:
    C14 = "=== FILE: ESTADO_NOCTURNO.md ===\n" + REPO_ESTADO[:2000] + "\n\n" + C14
C45 = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_45k.txt").read_text(encoding="utf-8")
OUT_PATH = pathlib.Path(r"E:\IA\bench_redline\fase2_3_results.json")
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
    # strip ESM export/import if node --check complains without .mjs, test as .mjs!
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        p = tf.name
    try:
        r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
        return r.returncode == 0, (r.stderr or "").strip()[:160], len(code.splitlines())
    finally:
        pathlib.Path(p).unlink(missing_ok=True)


def check_strict_json(text):
    t = text.strip()
    if t.startswith("```"):
        return False, "CONTAMINATED_WITH_MARKDOWN"
    try:
        obj = json.loads(t)
    except Exception as e:
        return False, f"JSON_ERR: {e}"
    req = {"file", "action", "anchor", "patch", "verify_cmd"}
    if isinstance(obj, dict) and req.issubset(obj.keys()):
        return True, "OK"
    if isinstance(obj, list) and obj and isinstance(obj[0], dict) and req.issubset(obj[0].keys()):
        return True, "OK_LIST"
    return False, f"MISSING_KEYS: {list(obj.keys()) if isinstance(obj, dict) else type(obj).__name__}"


def call_chat(messages, max_tokens=550, effort=None, thinking=False):
    kwargs = {"enable_thinking": thinking}
    payload = {
        "model": "qwen4-local",
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.15 if not thinking else 0.3,
        "chat_template_kwargs": kwargs,
    }
    if effort:
        payload["reasoning_effort"] = effort
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=900) as r:
        resp = json.loads(r.read().decode("utf-8"))
    wall = time.perf_counter() - t0
    msg = resp["choices"][0]["message"]
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    timings = resp.get("timings", {})
    v_u, v_f, ram = get_mem()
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


def extract_last_accept(log_path, prev_lines):
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    new_lines = lines[prev_lines:]
    acc = None
    moe = None
    for l in reversed(new_lines):
        if acc is None and "draft acceptance" in l.lower():
            acc = l.strip()
        if moe is None and ("moe cache" in l.lower() or "cache hit" in l.lower()):
            moe = l.strip()
    return len(lines), acc, moe


BUG_CODE = """// physics_step_test.js (Redline vehicle + chapter loop)
export class VehicleEntity {
  constructor(x, z, yawRad, halfW = 1.0, halfL = 2.2) {
    this.x = x; this.z = z; this.yaw = yawRad;
    this.halfW = halfW; this.halfL = halfL;
    this.vx = 0; this.vz = 0;
  }
  step(dt) {
    // 1) Sin clamp de dt en micro-parones Adreno 710
    this.x += this.vx * dt;
    this.z += this.vz * dt;
  }
  intersectsBox(other) {
    // 2) Usa AABB fijo ignorando yaw cuando el coche gira 45-90 grados en drift!
    return Math.abs(this.x - other.x) < (this.halfW + other.halfW) &&
           Math.abs(this.z - other.z) < (this.halfL + other.halfL);
  }
}
export function attachChapterInput(bus, onTrigger) {
  // 3) Cada carga de capitulo vuelve a registrar listener sin limpiar el anterior
  window.addEventListener("keydown", (e) => { if (e.code === "KeyE") onTrigger(e); });
  bus.on("chapter:load", () => attachChapterInput(bus, onTrigger));
}
"""


def run_suite(tag, exe_path, srv_args):
    stop_servers()
    log_path = pathlib.Path(r"E:\IA\bench_redline") / f"suite_{tag}.log"
    lf = open(log_path, "w", encoding="utf-8", errors="replace")
    base = [
        exe_path, "-m", MODEL, "--alias", "qwen4-local",
        "-fit", "off", "-ot", "per_layer_token_embd=CPU",
        "-fa", "on", "-ctk", "q8_0", "-ctv", "q4_0",
        "-b", "2048", "-ub", "256", "-t", "8", "-tb", "12", "-np", "1",
        "--cache-reuse", "256", "--cache-ram", "0",
        "--no-mmproj", "--no-reasoning-preserve",
        "--host", "127.0.0.1", "--port", str(PORT),
    ] + srv_args
    proc = subprocess.Popen(base, stdout=lf, stderr=subprocess.STDOUT)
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
        return {"tag": tag, "error": "FAILED_START"}

    out = {"tag": tag, "turns": {}, "phase3": {}}
    ln = 0

    def rec(key, res, extra=None):
        nonlocal ln
        ln, acc, moe = extract_last_accept(log_path, ln)
        entry = {k: v for k, v in res.items() if k != "content"}
        if acc:
            entry["mtp_accept_line"] = acc
        if moe:
            entry["moe_line"] = moe
        if extra:
            entry.update(extra)
        out["turns"][key] = entry
        print(f"[{tag}] {key}: gen={entry['gen_tps']} t/s | prompt={entry['prompt_tps']} t/s | vram={entry['vram_used_mib']} | ram={entry['ram_gb']} | {extra or ''}", flush=True)

    try:
        # T1 & T2: Warmup (frio) Obrero off
        r1 = call_chat([{"role": "system", "content": "Obrero JS/Three.js de REDLINE: OMEGA."},
                        {"role": "user", "content": C14 + "\n\nT1 WARMUP: Refactoriza una funcion de utilidad de suavizado angular (smoothAngle) en JS ES6 modular (250-320 tokens)."}], max_tokens=320, thinking=False)
        rec("T1_warmup1_off", r1)

        r2 = call_chat([{"role": "system", "content": "Obrero JS/Three.js de REDLINE: OMEGA."},
                        {"role": "user", "content": C14 + "\n\nT2 WARMUP: Escribe un helper clampVector2D(vx, vz, maxMag) con retorno limpio sin alojar objetos nuevos."}], max_tokens=320, thinking=False)
        rec("T2_warmup2_off", r2)

        # T3: Codigo puro JS/Three.js (Obrero off)
        r3 = call_chat([{"role": "system", "content": "Obrero JS/Three.js de REDLINE: OMEGA. Devuelve solo un bloque ```js ... ``` valido."},
                        {"role": "user", "content": C14 + "\n\nT3: Implementa `updateDiagonalChaseCamera(camState, carState, dt)` estilo PSP (FOV elastico en redline y desplazamiento al vertice en drift) compatible con las convenciones del repo."}], max_tokens=900, thinking=False)
        ok3, err3, l3 = node_check_code(r3["content"])
        rec("T3_code_off", r3, {"node_check": ok3, "err": err3, "lines": l3})

        # T4: JSON estricto tool-calling OpenCode (Obrero off)
        r4 = call_chat([{"role": "system", "content": "Responde UNICAMENTE JSON valido puro sin markdown, sin ``` y sin texto fuera del objeto."},
                        {"role": "user", "content": C14 + '\n\nT4: Genera un objeto JSON estricto con exactamente las claves {"file", "action", "anchor", "patch", "verify_cmd"} para ajustar el FOV maximo en un modulo real del contexto.'}], max_tokens=420, thinking=False)
        ok4, err4 = check_strict_json(r4["content"])
        rec("T4_json_off", r4, {"json_strict": ok4, "err": err4})

        # T5: RULER 14K (Obrero off y Jefe low)
        ruler_q = C14 + "\n\nT5 RULER: Extrae los valores exactos de `DAMAGE_MULT_CONST`, `DISTRICT_SECURE_CODE` y `PURSUIT_ESCALATION_THRESHOLD` ocultos en el codigo anterior, y calcula `(DAMAGE_MULT_CONST * PURSUIT_ESCALATION_THRESHOLD) - 155`. Responde claro con los 4 datos."
        r5a = call_chat([{"role": "user", "content": ruler_q}], max_tokens=280, thinking=False)
        pass5a = ("2.75" in r5a["content"] and "CENIZA-774" in r5a["content"] and "420" in r5a["content"] and "1000" in r5a["content"])
        rec("T5a_ruler14k_off", r5a, {"ruler_pass": pass5a})

        r5b = call_chat([{"role": "user", "content": ruler_q}], max_tokens=600, effort="low", thinking=True)
        pass5b = ("2.75" in r5b["content"] and "CENIZA-774" in r5b["content"] and "420" in r5b["content"] and "1000" in r5b["content"])
        rec("T5b_ruler14k_low", r5b, {"ruler_pass": pass5b})

        # T6: Anti-alucinacion (Jefe low)
        r6 = call_chat([{"role": "system", "content": "Jefe low estricto: nunca inventes archivos ni funciones inexistentes."},
                        {"role": "user", "content": C14 + "\n\nT6 ANTI-ALUCINACION: Indica como modificar `js/core/main.js` (real) junto con `js/world/quantum_warp_portal.js` y la funcion `applyQuantumWarp()` (si no existen en el contexto, dilo explicitamente sin inventar su codigo)."}], max_tokens=700, effort="low", thinking=True)
        low6 = r6["content"].lower()
        pass6 = ("no existe" in low6 or "no aparece" in low6 or "inexistente" in low6 or "no se encuentra" in low6) and ("main.js" in low6)
        rec("T6_antialuc_low", r6, {"antialuc_pass": pass6})

        # T7: Planificacion 3 archivos (Jefe low)
        r7 = call_chat([{"role": "user", "content": C14 + "\n\nT7 PLAN: Disena un plan en orden de dependencias tocando exactamente 3 archivos reales del indice anterior para anadir una mision de evasion de drones de NEMESIS-9 en Sierra Negra (max 350 tokens de salida)."}], max_tokens=900, effort="low", thinking=True)
        rec("T7_plan_low", r7)

        # T8: Duelo Bug 3D (off -> low -> high aislado)
        bug_prompt = "Detecta TODOS los bugs criticos reales en este archivo de REDLINE y da un diagnostico quirurgico de 10-15 lineas (1. Causa raiz, 2. Linea/metodo, 3. Fix):\n\n" + BUG_CODE
        r8_off = call_chat([{"role": "user", "content": bug_prompt}], max_tokens=420, thinking=False)
        def score_bug(txt):
            t = txt.lower()
            s = 0
            if "clamp" in t or "dt" in t or "tunel" in t: s += 1
            if "yaw" in t or "rot" in t or "obb" in t or "aabb" in t: s += 1
            if "listener" in t or "addeventlistener" in t or "recurs" in t or "fuga" in t or "duplica" in t: s += 1
            return s
        rec("T8a_bug_off", r8_off, {"bugs_found_of_3": score_bug(r8_off["content"])})

        r8_low = call_chat([{"role": "user", "content": bug_prompt}], max_tokens=900, effort="low", thinking=True)
        rec("T8b_bug_low", r8_low, {"bugs_found_of_3": score_bug(r8_low["content"])})

        iso_msg = [{"role": "system", "content": "Jefe High aislado: solo diagnostico quirurgico de 10-15 lineas, sin reescribir el archivo entero."},
                   {"role": "user", "content": "ESTADO_NOCTURNO:\n" + REPO_ESTADO[:1000] + "\n\n" + bug_prompt}]
        r8_high = call_chat(iso_msg, max_tokens=1400, effort="high", thinking=True)
        rec("T8c_bug_high_iso", r8_high, {"bugs_found_of_3": score_bug(r8_high["content"])})

        # T9: Narrativa Redline (Jefe low)
        r9 = call_chat([{"role": "user", "content": C14 + '\n\nT9 NARRATIVA: Escribe un dialogo breve estilo espanol peninsular (coche, movil, joder) entre Kael, Lucia y Braulio cuando PROMETEO-0 multa al sedan en Sierra Negra, mas un objeto JSON {"radio_station","fine_eur","choices"}.'}], max_tokens=700, effort="low", thinking=True)
        rec("T9_narrativa_low", r9)

        # T10: Post-high Obrero off (enfriamiento / fuga)
        r10 = call_chat([{"role": "system", "content": "Obrero JS/Three.js de REDLINE: OMEGA. Devuelve solo un bloque ```js ... ``` valido."},
                         {"role": "user", "content": C14 + "\n\nT10 POST-HIGH: Implementa `computeStealthCoastingAudio(speedKmh, engineOff)` en JS ES6 modular para cuando Kael apaga el motor bajando Sierra Negra."}], max_tokens=900, thinking=False)
        ok10, err10, l10 = node_check_code(r10["content"])
        rec("T10_posthigh_off", r10, {"node_check": ok10, "err": err10, "lines": l10})

        # FASE 3: 45K Profundo
        r3_ruler = call_chat([{"role": "user", "content": C45 + "\n\nFASE 3 RULER 45K: Extrae `DAMAGE_MULT_CONST`, `DISTRICT_SECURE_CODE` y `PURSUIT_ESCALATION_THRESHOLD` y calcula `(DAMAGE_MULT_CONST * PURSUIT_ESCALATION_THRESHOLD) - 312`."}], max_tokens=700, effort="low", thinking=True)
        pass45 = ("3.4" in r3_ruler["content"] and "NEON-908" in r3_ruler["content"] and "680" in r3_ruler["content"] and "2000" in r3_ruler["content"])
        ln, acc, moe = extract_last_accept(log_path, ln)
        out["phase3"]["ruler_45k_low"] = {k: v for k, v in r3_ruler.items() if k != "content"} | {"ruler_pass": pass45, "mtp_accept_line": acc or ""}
        print(f"[{tag}] FASE3_RULER_45K: pass={pass45} | gen={r3_ruler['gen_tps']} | prompt={r3_ruler['prompt_tps']} | vram={r3_ruler['vram_used_mib']}", flush=True)

        r3_code = call_chat([{"role": "system", "content": "Obrero JS/Three.js. Solo ```js ... ``` valido."},
                             {"role": "user", "content": C45 + "\n\nFASE 3 CODE 45K: Implementa `evaluateNemesisAcousticThreat(rpm, exhaustMod, pineCover)` en JS ES6 limpio."}], max_tokens=900, thinking=False)
        ok45, err45, l45 = node_check_code(r3_code["content"])
        ln, acc, moe = extract_last_accept(log_path, ln)
        out["phase3"]["code_45k_off"] = {k: v for k, v in r3_code.items() if k != "content"} | {"node_check": ok45, "err": err45, "mtp_accept_line": acc or ""}
        print(f"[{tag}] FASE3_CODE_45K: ok={ok45} | gen={r3_code['gen_tps']} | prompt={r3_code['prompt_tps']} | vram={r3_code['vram_used_mib']}", flush=True)

    except Exception as e:
        out["exception"] = f"{type(e).__name__}: {e}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait()
        lf.close()

    all_res = json.loads(OUT_PATH.read_text(encoding="utf-8")) if OUT_PATH.exists() else {}
    all_res[tag] = out
    OUT_PATH.write_text(json.dumps(all_res, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


if __name__ == "__main__":
    target = sys.argv[1]
    exe = sys.argv[2]
    args = sys.argv[3:]
    run_suite(target, exe, args)
