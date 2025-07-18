import pathlib
import dis

print("🔍 Scanning .py files for disassembly errors...\n")

for path in pathlib.Path('.').rglob('*.py'):
    try:
        source = path.read_text(encoding="utf-8")
        code = compile(source, str(path), "exec")
        list(dis.get_instructions(code))  # 尝试反汇编
    except Exception as e:
        print(f"❌ {path} ➜ {e}")
