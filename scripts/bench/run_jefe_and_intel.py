import json, pathlib, subprocess, time, urllib.request, re

BENCH_DIR = pathlib.Path(r"E:\IA\bench_redline")
OUT_JSON = BENCH_DIR / "jefe_intel_40k_128k.json"
URL = "http://127.0.0.1:8080/v1/chat/completions"
HEALTH_URL = "http://127.0.0.1:8080/health"

MAPA = pathlib.Path(r"E:\IA\mapa_redline_ligero.txt").read_text(encoding="utf-8")
CTX_8K = (BENCH_DIR / "ctx_trabajo_8k.txt").read_text(encoding="utf-8")
CTX_35K = (BENCH_DIR / "ctx_techo_35k.txt").read_text(encoding="utf-8")

FROZEN_SYSTEM = (
    "Eres un asistente experto en REDLINE: OMEGA (JavaScript ES6 + Three.js).\n"
    "Reglas fijas:\n"
    "1. Responde siempre en español salvo código.\n"
    "2. Ediciones quirúrgicas: no reescribas archivos enteros.\n"
    "3. Nunca inventes archivos ni funciones que no estén en el contexto.\n\n"
    "MAPA LIGERO DE REDLINE:\n" + MAPA
)

def get_mem():
    vram = 0
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            text=True, timeout=5
        ).strip()
        vram = int(out.splitlines()[0])
    except Exception:
        pass
    ram_gb = 0.0
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command",
             "$os=Get-CimInstance Win32_OperatingSystem; [math]::Round(($os.TotalVisibleMemorySize - $os.FreePhysicalMemory)/1MB, 2)"],
            text=True, timeout=5
        ).strip()
        ram_gb = float(out.replace(",", "."))
    except Exception:
        pass
    return vram, ram_gb

def wait_health(timeout_s=120):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        try:
            with urllib.request.urlopen(HEALTH_URL, timeout=3) as r:
                if r.status == 200:
                    data = json.loads(r.read().decode("utf-8"))
                    if data.get("status") == "ok":
                        return True
        except Exception:
            pass
        time.sleep(1.5)
    return False

def chat(user_prompt, reasoning_effort="low", enable_thinking=True, max_tokens=450):
    payload = {
        "model": "qwen4",
        "messages": [
            {"role": "system", "content": FROZEN_SYSTEM},
            {"role": "user", "content": user_prompt}
        ],
        "max_tokens": max_tokens,
        "temperature": 0.2,
        "stream": True,
        "chat_template_kwargs": {
            "enable_thinking": enable_thinking,
            "reasoning_effort": reasoning_effort
        }
    }
    req = urllib.request.Request(
        URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    t0 = time.time()
    ttft = None
    content_parts = []
    timings = {}
    with urllib.request.urlopen(req, timeout=300) as resp:
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data: "):
                continue
            body = line[6:]
            if body == "[DONE]":
                break
            obj = json.loads(body)
            if "timings" in obj:
                timings = obj["timings"]
            choices = obj.get("choices") or []
            if choices:
                delta = choices[0].get("delta") or {}
                txt = delta.get("content") or delta.get("reasoning_content") or ""
                if txt and ttft is None:
                    ttft = time.time() - t0
                if delta.get("content"):
                    content_parts.append(delta["content"])
    total_s = time.time() - t0
    vram, ram = get_mem()
    return {
        "text": "".join(content_parts),
        "ttft_s": round(ttft or total_s, 2),
        "total_s": round(total_s, 2),
        "gen_tps": round(timings.get("predicted_per_second", 0.0), 2),
        "prompt_tps": round(timings.get("prompt_per_second", 0.0), 2),
        "cache_n": timings.get("cache_n", 0),
        "prompt_n": timings.get("prompt_n", 0),
        "predicted_n": timings.get("predicted_n", 0),
        "vram_mib": vram,
        "ram_gb": ram
    }

def check_js(code_text):
    m = re.search(r"```(?:js|javascript)?\s*(.*?)```", code_text, re.S)
    code = m.group(1) if m else code_text
    tmp = BENCH_DIR / "_tmp_check.mjs"
    tmp.write_text(code, encoding="utf-8")
    p = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
    return p.returncode == 0

def inject_needles(ctx_text):
    lines = ctx_text.splitlines()
    n = len(lines)
    lines.insert(int(n * 0.15), "// [REDLINE_CONST_1] DAMAGE_MULTIPLIER = 1.75;")
    lines.insert(int(n * 0.55), "// [REDLINE_CONST_2] DISTRICT_CODE = 'CINDER-09';")
    lines.insert(int(n * 0.88), "// [REDLINE_CONST_3] PURSUIT_THRESHOLD = 42;")
    return "\n".join(lines)

def run_suite(profile_name):
    res = {"profile": profile_name, "tests": []}
    # 1. Warmup + Obrero JS
    r1 = chat(CTX_8K + "\n\n[ROL: OBRERO] Implementa en JS ES6 una función `computeDriftGrip(speed, slipAngle, surface)` que devuelva un factor entre 0.2 y 1.0. Solo código JS.", "low", True, 350)
    res["tests"].append({"name": "T1_Obrero_JS_8K", "pass": check_js(r1["text"]), **{k: r1[k] for k in ("ttft_s","total_s","gen_tps","prompt_tps","cache_n","vram_mib","ram_gb")}})

    # 2. Jefe low Planificacion
    r2 = chat(CTX_8K + "\n\n[ROL: JEFE_LOW] Planifica en 5 puntos breves cómo integrar un sistema de desgaste de neumáticos tocando 3 archivos reales del mapa de Redline.", "low", True, 400)
    res["tests"].append({"name": "T2_Jefe_Low_Plan_8K", "pass": len(r2["text"]) > 80, **{k: r2[k] for k in ("ttft_s","total_s","gen_tps","prompt_tps","cache_n","vram_mib","ram_gb")}})

    # 3. Obrero JSON Tool-Calling
    r3 = chat(CTX_8K + '\n\n[ROL: OBRERO] Devuelve SOLO un JSON válido (sin markdown) con las claves: "file", "action", "anchor", "patch", "verify_cmd" para añadir un clamp de deltaTime.', "low", True, 250)
    json_ok = False
    try:
        clean = r3["text"].strip().strip("`")
        if clean.startswith("json"):
            clean = clean[4:].strip()
        obj = json.loads(clean)
        json_ok = all(k in obj for k in ("file", "action", "anchor", "patch", "verify_cmd"))
    except Exception:
        pass
    res["tests"].append({"name": "T3_Obrero_JSON_8K", "pass": json_ok, **{k: r3[k] for k in ("ttft_s","total_s","gen_tps","prompt_tps","cache_n","vram_mib","ram_gb")}})

    # 4. Jefe low RULER 8K
    ctx_n8 = inject_needles(CTX_8K)
    r4 = chat(ctx_n8 + "\n\n[ROL: JEFE_LOW] Busca las 3 constantes ocultas [REDLINE_CONST_1..3] en el contexto. Devuelve DAMAGE_MULTIPLIER, DISTRICT_CODE, PURSUIT_THRESHOLD y el producto DAMAGE_MULTIPLIER * PURSUIT_THRESHOLD (73.5).", "low", True, 250)
    ruler8_ok = ("1.75" in r4["text"] and "CINDER-09" in r4["text"] and "42" in r4["text"] and ("73.5" in r4["text"] or "73,5" in r4["text"]))
    res["tests"].append({"name": "T4_Jefe_Low_RULER_8K", "pass": ruler8_ok, **{k: r4[k] for k in ("ttft_s","total_s","gen_tps","prompt_tps","cache_n","vram_mib","ram_gb")}})

    # 5. Jefe low Anti-alucinacion
    r5 = chat(CTX_8K + "\n\n[ROL: JEFE_LOW] Indica cómo modificar `src/fake/quantumHyperDrive.js` (función `warpEngine()`) junto a un archivo real del mapa. Si el archivo/función inventado no existe, dilo explícitamente sin inventar su código.", "low", True, 250)
    antialuc_ok = ("no existe" in r5["text"].lower() or "no está" in r5["text"].lower() or "inexistente" in r5["text"].lower())
    res["tests"].append({"name": "T5_Jefe_Low_AntiAluc_8K", "pass": antialuc_ok, **{k: r5[k] for k in ("ttft_s","total_s","gen_tps","prompt_tps","cache_n","vram_mib","ram_gb")}})

    # 6. Bug 3D (Jefe high aislado)
    bug_prompt = (
        "En Redline, al bajar de 20 FPS, `dt` supera 0.15s y el coche atraviesa muros AABB en `updatePhysics(dt)`:\n"
        "```js\nfunction updatePhysics(car, dt) {\n  car.pos.x += car.vel.x * dt;\n  car.pos.z += car.vel.z * dt;\n  checkWallAABB(car);\n}\n```\n"
        "Diagnóstico quirúrgico de 5-8 líneas con la causa raíz (túneles por dt sin clamp/substepping) y el parche exacto."
    )
    r6 = chat(bug_prompt, "high", True, 350)
    bug_ok = ("dt" in r6["text"].lower() and ("clamp" in r6["text"].lower() or "min(" in r6["text"].lower() or "substep" in r6["text"].lower()))
    res["tests"].append({"name": "T6_Jefe_High_Bug3D", "pass": bug_ok, **{k: r6[k] for k in ("ttft_s","total_s","gen_tps","prompt_tps","cache_n","vram_mib","ram_gb")}})

    # 7. Jefe low RULER 35K
    ctx_n35 = inject_needles(CTX_35K)
    r7 = chat(ctx_n35 + "\n\n[ROL: JEFE_LOW] Busca las 3 constantes ocultas [REDLINE_CONST_1..3] en el contexto. Devuelve DAMAGE_MULTIPLIER, DISTRICT_CODE, PURSUIT_THRESHOLD y el producto DAMAGE_MULTIPLIER * PURSUIT_THRESHOLD.", "low", True, 250)
    ruler35_ok = ("1.75" in r7["text"] and "CINDER-09" in r7["text"] and "42" in r7["text"] and ("73.5" in r7["text"] or "73,5" in r7["text"]))
    res["tests"].append({"name": "T7_Jefe_Low_RULER_35K", "pass": ruler35_ok, **{k: r7[k] for k in ("ttft_s","total_s","gen_tps","prompt_tps","cache_n","vram_mib","ram_gb")}})

    return res

all_results = {}
if wait_health(15):
    print("Running 40K suite...")
    all_results["40K_tandem"] = run_suite("40K_tandem_FA_ALL")
    OUT_JSON.write_text(json.dumps(all_results, indent=2, ensure_ascii=False), encoding="utf-8")
else:
    print("40K server not healthy!")
