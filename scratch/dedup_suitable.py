from pathlib import Path

p = Path("frontend/src/pages/StateCityWorkspacePage.tsx")
text = p.read_text(encoding="utf-8")
block = '''              <div style={{ marginTop: 14 }}>
                <h3 style={{ margin: "0 0 8px" }}>2. Suitable Locations ({ws.city})</h3>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(185px, 1fr))", gap: 10, fontSize: 12 }}>
                  {[
                    { type: "Rooftops", color: "#E2E8F0", note: "Flat commercial, institutional & residential roofs suitable for cool or green roofs." },
                    { type: "Roads & Footpaths", color: "#F59E0B", note: "High-albedo coatings & shaded street-tree pits along arterial corridors." },
                    { type: "Open Spaces & Vacant Lots", color: "#86EFAC", note: "Available municipal parcels for pocket parks, urban forests & permeable buffers." },
                    { type: "Shorelines & Water Edges", color: "#38BDF8", note: "Lake, river & canal fringes suited for restoration and cooling buffers." },
                  ].map((loc) => (
                    <div key={loc.type} style={{ padding: 10, borderRadius: 8, background: "rgba(255,255,255,0.03)", border: `1px solid ${loc.color}55` }}>
                      <strong style={{ color: loc.color }}>{loc.type}</strong>
                      <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>{loc.note}</div>
                    </div>
                  ))}
                </div>
                <p className="muted" style={{ marginTop: 6, fontSize: 11 }}>
                  Verify parcel ownership, structural roof load &amp; utility corridors locally before execution.
                </p>
              </div>
'''
first = text.find(block)
second = text.find(block, first + 1)
assert first != -1 and second != -1
result = text[:second] + text[second + len(block):]
p.write_text(result, encoding="utf-8")
print("remaining count:", result.count("2. Suitable Locations"))
