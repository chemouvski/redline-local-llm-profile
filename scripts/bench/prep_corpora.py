import pathlib
import subprocess

c14 = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_14k.txt").read_text(encoding="utf-8")
c45 = pathlib.Path(r"E:\IA\bench_redline\ctx_redline_45k.txt").read_text(encoding="utf-8")

# 15302 tokens -> ~6440 chars for ~2000 tokens
lines14 = c14.splitlines()
buf = []
chars = 0
for l in lines14:
    buf.append(l)
    chars += len(l) + 1
    if chars >= 6350:
        break
txt2k = "\n".join(buf)
pathlib.Path(r"E:\IA\bench_redline\ctx_rapido_2k.txt").write_text(txt2k, encoding="utf-8")
print("ctx_rapido_2k.txt chars:", len(txt2k), "lines:", len(buf))

# 43524 tokens in 137669 chars -> ~3.163 chars/tok -> 34000 * 3.163 = ~107540 chars
clean_lines = [
    l for l in c45.splitlines()
    if "OMEGA_RULE_" not in l
    and "DAMAGE_MULT_CONST" not in l
    and "DISTRICT_SECURE_CODE" not in l
    and "PURSUIT_ESCALATION_THRESHOLD" not in l
]
buf35 = []
chars35 = 0
for l in clean_lines:
    buf35.append(l)
    chars35 += len(l) + 1
    if chars35 >= 107500:
        break
n = len(buf35)
buf35.insert(int(n * 0.88), "// [OMEGA_RULE_35K_C] PURSUIT_ESCALATION_THRESHOLD = 520;")
buf35.insert(int(n * 0.55), '// [OMEGA_RULE_35K_B] DISTRICT_SECURE_CODE = "UMBRA-314";')
buf35.insert(int(n * 0.15), "// [OMEGA_RULE_35K_A] DAMAGE_MULT_CONST = 3.85;")
txt35 = "\n".join(buf35)
pathlib.Path(r"E:\IA\bench_redline\ctx_redline_35k.txt").write_text(txt35, encoding="utf-8")
print("ctx_redline_35k.txt chars:", len(txt35), "lines:", len(buf35))
