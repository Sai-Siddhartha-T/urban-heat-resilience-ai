from pathlib import Path
import re

p = Path("frontend/src/pages/StateCityWorkspacePage.tsx")
text = p.read_text(encoding="utf-8")
pattern = re.compile(
    r'\s*\{page === "risk" && \(\s*<article className="card" data-testid="heat-risk-intelligence-panel".*?</article>\s*\)}\s*',
    re.S,
)
matches = list(pattern.finditer(text))
print("matches:", len(matches))
assert len(matches) >= 1
first_block = "\n" + matches[0].group(0).strip() + "\n\n          "
cleaned = pattern.sub("\n          ", text)
insert_at = cleaned.find('{page === "environmental" && (')
result = cleaned[:insert_at] + first_block + cleaned[insert_at:]
p.write_text(result, encoding="utf-8")
print("final count:", result.count("heat-risk-intelligence-panel"))
