from pathlib import Path
p = Path("frontend/src/pages/StateCityWorkspacePage.tsx")
text = p.read_text(encoding="utf-8")
marker = '          {page === "risk" && (\n            <article className="card" data-testid="heat-risk-intelligence-panel"'
end_marker = '            </article>\n          )}\n\n          {page === "environmental" && ('
idx = text.find(marker)
end = text.find(end_marker, idx)
assert idx != -1 and end != -1, f"markers not found: {idx}, {end}"
block = text[idx:end + len('            </article>\n          )}\n\n')]
cleaned = text.replace(block, "")
first_env = cleaned.find('          {page === "environmental" && (')
result = cleaned[:first_env] + block + cleaned[first_env:]
p.write_text(result, encoding="utf-8")
print("Occurrences of heat-risk-intelligence-panel:", result.count("heat-risk-intelligence-panel"))
