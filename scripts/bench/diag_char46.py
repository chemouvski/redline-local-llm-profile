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
PORT = 8089

TOOLS_UNIFIED = [
    {"type": "function", "function": {"name": "read_file", "description": "Lee archivo", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "edit_file", "description": "Edita archivo", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}}, "required": ["path", "old", "new"]}}},
    {"type": "function", "function": {"name": "run_bash", "description": "Ejecuta comando", "parameters": {"type": "object", "properties": {"cmd": {"type": "string"}}, "required": ["cmd"]}}},
]

SYS = (
    "Eres el sistema Triple de desarrollo de REDLINE: OMEGA (PSP/Three.js).\n"
    "REGLA DE ORO: Sigue el [ROL] al final del turno.\n\n" + MAPA
)


def stop():
    subprocess.run(["powershell", "-NoProfile", "-Command", "Stop-Process -Name llama-server -Force -ErrorAction SilentlyContinue"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)


def post(path, obj):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(obj).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))


def node_check(code):
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as tf:
        tf.write(code); p = tf.name
    try:
        r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
        return r.returncode == 0, (r.stderr or "").strip()[:120]
    finally:
        pathlib.Path(p).unlink(missing_ok=True)


def main():
    stop()
    env = os.environ.copy()
    env["LLAMA_MTP_DRAFT_VOCAB"] = "100000"
    lf = open(r"E:\IA\bench_redline\diag_char46.log", "w", encoding="utf-8", errors="replace")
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

    try:
        base_8k = C8[len(MAPA):]
        t_false = post("/apply-template", {"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": base_8k}], "tools": TOOLS_UNIFIED, "chat_template_kwargs": {"enable_thinking": False}})["prompt"]
        t_true = post("/apply-template", {"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": base_8k}], "tools": TOOLS_UNIFIED, "chat_template_kwargs": {"enable_thinking": True}})["prompt"]
        print("HEAD false[:180]:", repr(t_false[:180]))
        print("HEAD true [:180]:", repr(t_true[:180]))
        print("TAIL false[-100:]:", repr(t_false[-100:]))
        print("TAIL true [-100:]:", repr(t_true[-100:]))

        # Test role jump keeping enable_thinking=True on BOTH, vs reasoning_effort changing!
        def ask_stream(name, thinking, effort, user_suffix, max_tok=250):
            p = {
                "model": "qwen4-local",
                "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": base_8k + "\n\n" + user_suffix}],
                "tools": TOOLS_UNIFIED, "tool_choice": "none",
                "max_tokens": max_tok, "temperature": 0.15, "stream": True,
                "chat_template_kwargs": {"enable_thinking": thinking},
            }
            if effort:
                p["reasoning_effort"] = effort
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
            txt = "".join(parts)
            print(f"{name}: ttft={round(ttft or wall,2)}s wall={round(wall,2)}s prompt_n={tm.get('prompt_n')} cache_n={tm.get('cache_n')} gen_n={tm.get('predicted_n')} gen_tps={round(tm.get('predicted_per_second',0),2)} rlen={len(''.join(rparts))} content={txt[:140]!r}")
            return txt

        # Warm T1 (enable_thinking=True, prompt directs no-think / direct answer via <think> 1-liner or reasoning_effort='none' vs shared true!)
        ask_stream("S1_warm_true_low", True, "low", "[ROL: JEFE_LOW] Planifica en 4 lineas tocar `post_psp.js` para pixel snap.", 220)
        ask_stream("S2_jump_true_none_effort", True, "none", "[ROL: OBRERO] Sin razonar largo, di OK.", 40)
        txt3 = ask_stream("S3_jump_true_same_patch", True, "low",
                          "[ROL: OBRERO - MODO DIRECTO: piensa maximo 1 linea corta en <think> y da SOLO el parche] T3: En `post_psp.js` anade `export const RETRO_PIXEL_SNAP = true;` tras `RETRO_HEIGHT = 272;`. Formato obligatorio:\n<<<SEARCH\nexport const RETRO_WIDTH = 480;\nexport const RETRO_HEIGHT = 272;\n===\nexport const RETRO_WIDTH = 480;\nexport const RETRO_HEIGHT = 272;\nexport const RETRO_PIXEL_SNAP = true;\n>>>", 200)
        m = re.search(r"<<<SEARCH\s*(.*?)\s*===\s*(.*?)\s*>>>", txt3, re.S)
        ok_p = False
        if m and m.group(1) in POST_PSP_SRC:
            ok_p, _ = node_check(POST_PSP_SRC.replace(m.group(1), m.group(2), 1))
        print("T3_PATCH_OK:", ok_p)
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        lf.close()


if __name__ == "__main__":
    main()
