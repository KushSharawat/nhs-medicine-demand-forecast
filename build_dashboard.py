"""Put outputs/dashboard_data.json into dashboard/template.html and write index.html (the live page)."""
import json
from pathlib import Path

B = Path(__file__).parent
d = json.loads((B / "outputs" / "dashboard_data.json").read_text())
for m in d["medicines"]:
    m["history"] = [h["items"] for h in m["history"]]
body = (B / "dashboard" / "template.html").read_text().replace("__DATA__", json.dumps(d, separators=(",", ":")))
page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
        '<meta name="description" content="Forecasting NHS England prescription demand for six winter-sensitive medicines.">\n'
        '</head>\n<body>\n' + body + '\n</body>\n</html>\n')
(B / "index.html").write_text(page)
print("index.html written")
