
from pathlib import Path
import shutil

app_file = Path("app.py")
content = app_file.read_text(encoding="utf-8")

marker = 'RWANDA_TZ = ZoneInfo("Africa/Kigali")'
wallet_marker = '@app.route("/wallet", methods=["GET", "POST"])'

first = content.find(marker)

if first == -1:
    raise SystemExit("ERROR: First timezone declaration not found.")

second = content.find(marker, first + len(marker))

if second == -1:
    raise SystemExit("ERROR: Duplicate timezone declaration not found.")

wallet_start = content.find(wallet_marker, second)

if wallet_start == -1:
    raise SystemExit("ERROR: Wallet route not found after duplicate quiz code.")

backup = Path("app.before_remove_duplicate_quiz.py")
shutil.copy2(app_file, backup)

cleaned = content[:second] + content[wallet_start:]
app_file.write_text(cleaned, encoding="utf-8")

print("SUCCESS: Duplicate Daily Quiz implementation removed.")
print("First Daily Quiz implementation preserved.")
print("Wallet and other routes preserved.")
print("Backup:", backup)
