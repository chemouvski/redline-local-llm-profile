import json
import os
import pathlib
import re
import subprocess
import tempfile
import time
import urllib.request

EXE = r"E:\IA\tandem.cpp\build\bin\Release\llama-server.exe"
MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
MTP_Q3 = r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q3_K_M.gguf"
MAPA = pathlib.Path(r"E:\IA\mapa_redline_ligero.txt").read_text(encoding="utf-8")
C8 = pathlib.Path(r"E:\IA\bench_redline\ctx_trabajo_8k.txt").read_text(encoding="utf-8")
POST_PSP_SRC = pathlib.Path(r"E:\redline-omega-psp-cloud\app\src\main\assets\www\js\render\post_psp.js").read_text(encoding="utf-8")
OUT = pathlib.Path(r"E:\IA\bench_redline\fase3_cached_jump.json")
PORT = 8089

TOOLS_UNIFIED = [
    {"type": "function", "function": {"name": "read_file", "description": "Lee un archivo por rango de lineas", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "start": {"type": "integer"}, "end": {"type": "integer"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "edit_file", "description": "Aplica parche SEARCH/REPLACE a un archivo", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}}, "required": ["path", "old", "new"]}}},
    {"type": "function", "function": {"name": "run_bash", "description": "Ejecuta comando de validacion (node --check, git status)", "parameters": {"type": "object", "properties": {"cmd": {"type": "string"}}, "required": ["cmd"]}}},
]

SYS = (
    "Eres el sistema Triple de desarrollo de REDLINE: OMEGA (PSP/Three.js).\n"
    "REGLA DE ORO: Sigue estrictamente el [ROL] indicado al final del turno.\n"
    "- [ROL: JEFE_LOW]: SOLO lectura, planificacion y revision; PROHIBIDO editar archivos o ejecutar bash.\n"
    "- [ROL: OBRERO]: Directo al grano: piensa maximo 1 linea corta (<12 palabras) en <think> y entrega codigo ES6 o bloque SEARCH/REPLACE minimo (<200 tokens).\n\n"
    + MAPA
)


def stop():
    subprocess.run(["powershell", "-NoProfile", "-Command", "Stop-Process -Name llama-server -Force -ErrorAction SilentlyContinue"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)


def node_check(code):
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as tf:
        tf.write(code); p = tf.name
    try:
        r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
        return r.returncode == 0
    finally:
        pathlib.Path(p).unlink(missing_ok=True)


def stream_call(user_msg, max_tok=250):
    p = {
        "model": "qwen4-local",
        "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": user_msg}],
        "tools": TOOLS_UNIFIED, "tool_choice": "none",
        "max_tokens": max_tok, "temperature": 0.15, "stream": True,
        "reasoning_effort": "low",
        "chat_template_kwargs": {"enable_thinking": True},
    }
    t0 = time.perf_counter(); ttft = None; parts = []; rparts = []; tm = {}
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", data=json.dumps(p).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        for rl in resp:
            s = rl.decode("utf-8", errors="replace").strip()
            if not s.startswith("data:"): continue
            ds = s[5:].strip()
            if ds == "[DONE]": break
            c = json.loads(ds)
            if c.get("timings"): tm = c["timings"]
            ch = (c.get("choices") or [{}])[0].get("delta") or {}
            if (ch.get("content") or ch.get("reasoning_content")) and ttft is None:
                ttft = time.perf_counter() - t0
            if ch.get("content"): parts.append(ch["content"])
            if ch.get("reasoning_content"): rparts.append(ch["reasoning_content"])
    wall = time.perf_counter() - t0
    pn, cn = tm.get("prompt_n", 0), tm.get("cache_n", 0)
    tot = pn + cn
    return {
        "ttft_s": round(ttft or wall, 2),
        "wall_s": round(wall, 2),
        "prompt_n": pn,
        "cache_n": cn,
        "cache_pct": round((cn / tot) * 100.0, 1) if tot else 0.0,
        "gen_n": tm.get("predicted_n", 0),
        "gen_tps": round(tm.get("predicted_per_second", 0.0), 2),
        "rlen": len("".join(rparts)),
        "content": "".join(parts),
    }


def main():
    stop()
    env = os.environ.copy()
    env["LLAMA_MTP_DRAFT_VOCAB"] = "100000"
    lf = open(r"E:\IA\bench_redline\diag_cached_jump.log", "w", encoding="utf-8", errors="replace")
    cmd = [
        EXE, "-m", MODEL, "--alias", "qwen4-local", "--host", "127.0.0.1", "--port", str(PORT),
        "-c", "40960", "-fit", "off", "-ngl", "99", "-cmoe", "--moe-cache-mib", "1850",
        "-ot", "per_layer_token_embd=CPU", "-fa", "on", "-ctk", "q8_0", "-ctv", "q4_0",
        "-b", "2048", "-ub", "256", "-t", "8", "-tb", "12", "-np", "1",
        "--cache-ram", "0", "--no-mmproj", "--no-reasoning-preserve",
        "--slot-save-path", r"E:\IA\slot_cache",
        "--spec-type", "draft-mtp", "-md", MTP_Q3, "--spec-draft-ngl", "999", "--spec-draft-p-min", "0.75", "--spec-draft-n-max", "6",
    ]
    proc = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env)
    for _ in range(90):
        try:
            if urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1).status == 200:
                break
        except Exception:
            time.sleep(1)

    base_8k = C8[len(MAPA):]
    try:
        t1 = stream_call(base_8k + "\n\n[ROL: JEFE_LOW] Resume en 3 lineas el flujo de `post_psp.js` y ordena al Obrero preparar `clampDt`.", 160)
        t2_jefe = stream_call(base_8k + "\n\n[ROL: JEFE_LOW] Planifica en 5 lineas tocar `js/core/main.js`, `js/render/camera_psp.js` y `js/render/post_psp.js` para pixel snap.", 220)
        t3_patch = stream_call(base_8k + "\n\n[ROL: OBRERO] T3 PARCHE (<180 tok): En `js/render/post_psp.js` anade `export const RETRO_PIXEL_SNAP = true;` tras `RETRO_HEIGHT = 272;`. Devuelve SOLO:\n<<<SEARCH\nexport const RETRO_WIDTH = 480;\nexport const RETRO_HEIGHT = 272;\n===\nexport const RETRO_WIDTH = 480;\nexport const RETRO_HEIGHT = 272;\nexport const RETRO_PIXEL_SNAP = true;\n>>>", 180)
        m = re.search(r"<<<SEARCH\s*(.*?)\s*===\s*(.*?)\s*>>>", t3_patch["content"], re.S)
        ok_p = False
        if m and m.group(1) in POST_PSP_SRC:
            ok_p = node_check(POST_PSP_SRC.replace(m.group(1), m.group(2), 1))
        t3_patch["patch_ok"] = ok_p
        res = {
            "T1_warm": {k: v for k, v in t1.items() if k != "content"},
            "T2_jefe_cached": {k: v for k, v in t2_jefe.items() if k != "content"},
            "T3_obrero_patch_cached": {k: v for k, v in t3_patch.items() if k != "content"},
        }
        OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(res, indent=2, ensure_ascii=False), flush=True)
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        lf.close()


if __name__ == "__main__":
    main()
