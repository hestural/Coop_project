import dis

file_path = "electrochem-env/Lib/site-packages/matplotlib/pyplot.py"

with open(file_path, encoding="utf-8") as f:
    source = f.read()

try:
    code = compile(source, file_path, "exec")
    for instr in dis.get_instructions(code):
        print(instr)
except Exception as e:
    print(f"❌ Error: {e}")