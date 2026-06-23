"""修复 dashboard.html 中的 JS 语法错误"""
import re

with open("frontend/dashboard.html", "r", encoding="utf-8") as f:
    content = f.read()

# Find JS between second <script> and </script>
idx = content.find("<script>")
idx2 = content.find("<script>", idx + 10)
if idx2 < 0:
    print("No second script tag")
    exit()
end = content.find("</script>", idx2)

js_before = content[:idx2 + 8]
js_code = content[idx2 + 8:end]
js_after = content[end:]

# Fix 1: Replace literal newlines inside single-quoted strings with empty
# The issue is newlines inside JS string literals
lines = js_code.split("\n")
cleaned = []
in_string = False
i = 0
while i < len(lines):
    line = lines[i]
    # Check if line is a continuation (starts inside a string)
    stripped = line.strip()
    # Simple approach: remove newlines from all lines
    cleaned.append(line)
    i += 1

# Better approach: find all NEWLINE characters that appear inside JS strings
# Just remove ALL \n within the JS
fixed_js = js_code.replace("\n", "")

with open("frontend/dashboard.html", "w", encoding="utf-8") as f:
    f.write(js_before + fixed_js + js_after)

print("JS minified to single line")
print(f"Before: {len(js_code)} chars, After: {len(fixed_js)} chars")
