import json
import os
import pathlib
import subprocess
import time
import urllib.request

EXE = r"E:\IA\tandem.cpp\build\bin\Release\llama-server.exe"
MODEL = r"E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
MTP_Q3 = r"E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q3_K_M.gguf"
MAPA = pathlib.Path(r"E:\IA\mapa_redline_ligero.txt").read_text(encoding="utf-8")
C8 = pathlib.Path(r"E:\IA\bench_redline\ctx_trabajo_8k.txt").read_text(encoding="utf-8")
PORT = 8089

TOOLS_UNIFIED = [
    {"type": "function", "function": {"name": "read_file", "description": "Lee archivo", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "edit_file", "description": "Edita archivo", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}}, "required": ["path", "old", "new"]}}},
]

SYS = "Eres sistema Triple REDLINE: OMEGA.\n\n" + MAPA


def stop():
    subprocess.run(["powershell", "-NoProfile", "-Command", "Stop-Process -Name llama-server -Force -ErrorAction SilentlyContinue"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)


def post(path, obj):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(obj).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    stop()
    env = os.environ.copy()
    env["LLAMA_MTP_DRAFT_VOCAB"] = "100000"
    lf = open(r"E:\IA\bench_redline\diag_cache.log", "w", encoding="utf-8", errors="replace")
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
        # 1) Compare /apply-template renders!
        t_false_notools = post("/apply-template", {"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": C8 + "\nT1"}], "chat_template_kwargs": {"enable_thinking": False}})["prompt"]
        t_true_notools = post("/apply-template", {"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": C8 + "\nT2"}], "chat_template_kwargs": {"enable_thinking": True}})["prompt"]
        t_false_tools = post("/apply-template", {"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": C8 + "\nT1"}], "tools": TOOLS_UNIFIED, "chat_template_kwargs": {"enable_thinking": False}})["prompt"]
        t_true_tools = post("/apply-template", {"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": C8 + "\nT2"}], "tools": TOOLS_UNIFIED, "chat_template_kwargs": {"enable_thinking": True}})["prompt"]

        def lcp(a, b):
            m = min(len(a), len(b))
            i = 0
            while i < m and a[i] == b[i]:
                i += 1
            return i, m, a[max(0, i-40):i+60], b[max(0, i-40):i+60]

        print("DIFF false vs true (no tools):", lcp(t_false_notools, t_true_notools)[:2])
        print("DIFF false vs true (with tools):", lcp(t_false_tools, t_true_tools)[:2])
        print("LENs:", len(t_false_notools), len(t_false_tools))

        # 2) Test actual cache_n with: (a) tools, false -> false; (b) tools, false -> true; (c) same-thinking true -> true with effort or auto!
        def ask(name, thinking, tools=None, effort=None, extra_end="Di OK."):
            p = {
                "model": "qwen4-local",
                "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": C8 + "\n" + extra_end}],
                "max_tokens": 30, "temperature": 0.15,
                "chat_template_kwargs": {"enable_thinking": thinking},
            }
            if tools is not None:
                p["tools"] = tools
            if effort:
                p["reasoning_effort"] = effort
            t0 = time.perf_counter()
            res = post("/v1/chat/completions", p)
            tm = res.get("timings", {})
            print(f"{name}: wall={round(time.perf_counter()-t0,2)}s prompt_n={tm.get('prompt_n')} cache_n={tm.get('cache_n')} content={res['choices'][0]['message'].get('content','')[:60]!r}")

        ask("A1_tools_false", False, TOOLS_UNIFIED, extra_end="T1 helper")
        ask("A2_tools_false_same", False, TOOLS_UNIFIED, extra_end="T2 otro helper")
        ask("A3_tools_true_low", True, TOOLS_UNIFIED, effort="low", extra_end="T3 plan")
        ask("A4_tools_true_same", True, TOOLS_UNIFIED, effort="low", extra_end="T4 otro plan")
        ask("A5_tools_false_back", False, TOOLS_UNIFIED, extra_end="T5 vuelta")
    finally:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        lf.close()


if __name__ == "__main__":
    main()
