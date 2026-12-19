from pathlib import Path
import re

p = Path("frontend/src/pages/StateCityWorkspacePage.tsx")
text = p.read_text(encoding="utf-8")
pattern = re.compile(
    r'          \{page === "risk" && \(\s*<article className="card" data-testid="heat-risk-intelligence-panel".*?</article>\s*\)\}\s*',
    re.S,
)
matches = list(pattern.finditer(text))
print("found:", len(matches))
if len(matches) > 1:
    first_block = matches[0].group(0)
    cleaned = pattern.sub("", text)
    insert_at = cleaned.find('          {page === "environmental" && (')
    result = cleaned[:insert_at] + first_block + cleaned[insert_at:]
    p.write_text(result, encoding="utf-8")
    print("after dedup:", result.count("heat-risk-intelligence-panel"))
