import React, { useEffect, useMemo, useRef, useState } from "react";

export interface InterventionConfig {
  key: string;
  label: string;
  max: number;
  coolingPer10Pct: number; // Literature-derived sensitivity coefficient (°C per 10% coverage)
  mechanism: string;
}

const INTERVENTIONS: InterventionConfig[] = [
  { key: "trees", label: "Tree Planting", max: 50, coolingPer10Pct: 0.42, mechanism: "Canopy shading + evapotranspiration" },
  { key: "parks", label: "Urban Parks", max: 40, coolingPer10Pct: 0.48, mechanism: "Permeable soil + park cool-island" },
  { key: "green_roofs", label: "Green Roofs", max: 60, coolingPer10Pct: 0.25, mechanism: "Rooftop substrate latent heat flux" },
  { key: "cool_roofs", label: "Cool Roofs", max: 60, coolingPer10Pct: 0.30, mechanism: "High solar reflectance (albedo)" },
  { key: "reflective_pavements", label: "Reflective Pavements", max: 50, coolingPer10Pct: 0.22, mechanism: "Reduced asphalt heat storage" },
  { key: "green_corridors", label: "Green Corridors", max: 40, coolingPer10Pct: 0.35, mechanism: "Connected shade & ventilation" },
];

interface MitigationSimulator3DProps {
  city: string;
  baselineLstC?: number;
}

export const MitigationSimulator3D: React.FC<MitigationSimulator3DProps> = ({
  city,
  baselineLstC = 43.5,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [coverage, setCoverage] = useState<Record<string, number>>({
    trees: 20,
    parks: 10,
    green_roofs: 15,
    cool_roofs: 25,
    reflective_pavements: 15,
    green_corridors: 10,
  });
  const [autoOrbit, setAutoOrbit] = useState(true);

  const estimate = useMemo(() => {
    const rawDrop = INTERVENTIONS.reduce(
      (sum, item) => sum + ((coverage[item.key] || 0) / 10) * item.coolingPer10Pct,
      0,
    );
    // Diminishing returns cap at 5.5 °C for physical plausibility
    const expectedDrop = Math.min(5.5, rawDrop * 0.88);
    const lowDrop = expectedDrop * 0.6;
    const highDrop = expectedDrop * 1.4;
    const projectedLst = Math.max(20, baselineLstC - expectedDrop);
    return { expectedDrop, lowDrop, highDrop, projectedLst };
  }, [coverage, baselineLstC]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

    let animId = 0;
    let t = 0;
    let angle = 0.65;

    const iso = (x: number, y: number, z: number, cx: number, cy: number, yaw: number) => {
      const cosA = Math.cos(yaw);
      const sinA = Math.sin(yaw);
      const rx = x * cosA - z * sinA;
      const rz = x * sinA + z * cosA;
      return {
        sx: cx + (rx - rz) * 0.86,
        sy: cy + (rx + rz) * 0.42 - y,
        depth: rx + rz,
      };
    };

    const drawBox = (
      cx: number,
      cy: number,
      yaw: number,
      x: number,
      z: number,
      w: number,
      d: number,
      h: number,
      topColor: string,
      leftColor: string,
      rightColor: string,
    ) => {
      const p000 = iso(x, 0, z, cx, cy, yaw);
      const p100 = iso(x + w, 0, z, cx, cy, yaw);
      const p110 = iso(x + w, 0, z + d, cx, cy, yaw);
      const p010 = iso(x, 0, z + d, cx, cy, yaw);

      const p001 = iso(x, h, z, cx, cy, yaw);
      const p101 = iso(x + w, h, z, cx, cy, yaw);
      const p111 = iso(x + w, h, z + d, cx, cy, yaw);
      const p011 = iso(x, h, z + d, cx, cy, yaw);

      // Left face
      ctx.beginPath();
      ctx.moveTo(p010.sx, p010.sy);
      ctx.lineTo(p110.sx, p110.sy);
      ctx.lineTo(p111.sx, p111.sy);
      ctx.lineTo(p011.sx, p011.sy);
      ctx.closePath();
      ctx.fillStyle = leftColor;
      ctx.fill();

      // Right face
      ctx.beginPath();
      ctx.moveTo(p100.sx, p100.sy);
      ctx.lineTo(p110.sx, p110.sy);
      ctx.lineTo(p111.sx, p111.sy);
      ctx.lineTo(p101.sx, p101.sy);
      ctx.closePath();
      ctx.fillStyle = rightColor;
      ctx.fill();

      // Top face
      ctx.beginPath();
      ctx.moveTo(p001.sx, p001.sy);
      ctx.lineTo(p101.sx, p101.sy);
      ctx.lineTo(p111.sx, p111.sy);
      ctx.lineTo(p011.sx, p011.sy);
      ctx.closePath();
      ctx.fillStyle = topColor;
      ctx.fill();
      ctx.strokeStyle = "rgba(252, 244, 234, 0.14)";
      ctx.lineWidth = 0.8;
      ctx.stroke();

      void p000;
    };

    const render = () => {
      const w = canvas.clientWidth || 640;
      const h = canvas.clientHeight || 340;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
        canvas.width = Math.floor(w * dpr);
        canvas.height = Math.floor(h * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);

      const cx = w * 0.5;
      const cy = h * 0.58;
      const yaw = angle;

      // Ground thermal base color shifts from critical heat (#A83232 / #C76B3D) toward cool sage (#3b6e5c)
      const coolRatio = Math.min(1, estimate.expectedDrop / 4.5);
      const r = Math.round(168 - coolRatio * 108);
      const g = Math.round(72 + coolRatio * 65);
      const b = Math.round(52 + coolRatio * 52);

      // Base city block slab
      drawBox(
        cx,
        cy,
        yaw,
        -115,
        -115,
        230,
        230,
        8,
        `rgba(${r}, ${g}, ${b}, 0.85)`,
        "#10151C",
        "#151D26",
      );

      // Reflective pavement roads (cross-streets)
      const pavRatio = (coverage.reflective_pavements || 0) / 50;
      const roadShade = Math.round(45 + pavRatio * 125);
      const roadColor = `rgb(${roadShade}, ${roadShade + 8}, ${roadShade + 16})`;
      drawBox(cx, cy - 8, yaw, -115, -16, 230, 32, 2, roadColor, "#202A34", "#202A34");
      drawBox(cx, cy - 8, yaw, -16, -115, 32, 230, 2, roadColor, "#202A34", "#202A34");

      // Urban Parks & Green Corridors
      const parkRatio = (coverage.parks || 0) / 40;
      const corrRatio = (coverage.green_corridors || 0) / 40;
      if (parkRatio > 0.05) {
        drawBox(
          cx,
          cy - 9,
          yaw,
          26,
          26,
          75 * Math.max(0.35, parkRatio),
          75 * Math.max(0.35, parkRatio),
          4,
          "#4d7c5b",
          "#2d4a36",
          "#365c42",
        );
      }
      if (corrRatio > 0.05) {
        drawBox(
          cx,
          cy - 9,
          yaw,
          -110,
          -24,
          220 * Math.max(0.3, corrRatio),
          6,
          3,
          "#5d8f68",
          "#35573c",
          "#3f6948",
        );
      }

      // Buildings with Cool Roof / Green Roof animations
      const greenRoofRatio = (coverage.green_roofs || 0) / 60;
      const coolRoofRatio = (coverage.cool_roofs || 0) / 60;
      const buildings = [
        { x: -95, z: -95, w: 58, d: 52, h: 42 },
        { x: -95, z: 32, w: 56, d: 56, h: 58 },
        { x: 32, z: -95, w: 62, d: 54, h: 48 },
        { x: -30, z: -85, w: 46, d: 42, h: 32 },
      ];
      buildings.forEach((bldg, idx) => {
        let roofColor = "#C76B3D"; // hot dark roof baseline
        if (greenRoofRatio > 0.15 && idx % 2 === 0) {
          roofColor = "#689f6b";
        } else if (coolRoofRatio > 0.15) {
          const lum = Math.round(160 + coolRoofRatio * 80);
          roofColor = `rgb(${lum}, ${lum + 4}, ${lum + 10})`;
        }
        drawBox(cx, cy - 8, yaw, bldg.x, bldg.z, bldg.w, bldg.d, bldg.h, roofColor, "#1d2631", "#263240");
      });

      // Animated 3D Trees
      const treeCount = Math.round(((coverage.trees || 0) / 50) * 18);
      const treeSpots: [number, number][] = [
        [-105, -24], [-75, -24], [-45, -24], [30, -24], [60, -24], [90, -24],
        [-105, 22], [-75, 22], [35, 35], [55, 55], [75, 42], [45, 72],
        [-22, -95], [-22, -65], [-22, 45], [-22, 75], [22, -65], [22, 65],
      ];
      for (let i = 0; i < treeCount && i < treeSpots.length; i++) {
        const [tx, tz] = treeSpots[i];
        const sway = prefersReducedMotion ? 0 : Math.sin(t * 1.8 + i) * 1.5;
        const base = iso(tx, 10, tz, cx, cy, yaw);
        const top = iso(tx + sway, 28, tz, cx, cy, yaw);
        ctx.strokeStyle = "#6b4f3a";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(base.sx, base.sy);
        ctx.lineTo(top.sx, top.sy);
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(top.sx, top.sy, 7.5, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(122, 168, 116, 0.9)";
        ctx.fill();
        ctx.strokeStyle = "rgba(252, 244, 234, 0.25)";
        ctx.lineWidth = 0.8;
        ctx.stroke();
      }

      // Animated cooling mist / thermal plume particles
      if (!prefersReducedMotion) {
        for (let p = 0; p < 12; p++) {
          const px = Math.sin(t * 0.7 + p * 1.3) * 85;
          const pz = Math.cos(t * 0.6 + p * 1.7) * 85;
          const py = 18 + ((t * 14 + p * 11) % 45);
          const pt = iso(px, py, pz, cx, cy, yaw);
          ctx.beginPath();
          ctx.arc(pt.sx, pt.sy, 2.2, 0, Math.PI * 2);
          ctx.fillStyle =
            coolRatio > 0.35 ? "rgba(161, 174, 141, 0.42)" : "rgba(199, 107, 61, 0.35)";
          ctx.fill();
        }
      }

      if (!prefersReducedMotion) {
        t += 0.03;
        if (autoOrbit) angle += 0.004;
        animId = window.requestAnimationFrame(render);
      }
    };

    render();
    return () => {
      if (animId) window.cancelAnimationFrame(animId);
    };
  }, [coverage, estimate.expectedDrop, autoOrbit]);

  return (
    <article className="card" data-testid="mitigation-simulator-3d" style={{ marginTop: 14 }}>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "center" }}>
        <div>
          <span className="pill" style={{ background: "rgba(199,107,61,0.16)", color: "#FCF4EA", border: "1px solid rgba(199,107,61,0.45)" }}>
            Hypothetical Scenario · 3D Mitigation Simulation
          </span>
          <h2 style={{ marginTop: 6 }}>{city} · 3D Urban Block &amp; Canopy Cooling Simulator</h2>
          <p className="muted">
            Interactive 3D neighborhood thermal response using literature-derived sensitivity coefficients (±40% uncertainty range).
          </p>
        </div>
        <button type="button" onClick={() => setAutoOrbit((v) => !v)}>
          {autoOrbit ? "Pause 3D orbit" : "Resume 3D orbit"}
        </button>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "minmax(280px, 1.3fr) minmax(240px, 1fr)", gap: 16, marginTop: 14 }}>
        <div style={{ background: "#0B0F14", border: "1px solid #202A34", borderRadius: 10, padding: 10 }}>
          <canvas
            ref={canvasRef}
            aria-label="3D animated urban heat mitigation simulation"
            style={{ width: "100%", height: 320, display: "block" }}
          />
          <div style={{ display: "flex", flexWrap: "wrap", gap: 14, marginTop: 8, fontSize: 13 }}>
            <span>Baseline LST: <strong>{baselineLstC.toFixed(2)} °C</strong></span>
            <span>Estimated drop: <strong style={{ color: "#A1AE8D" }}>-{estimate.expectedDrop.toFixed(2)} °C</strong> ({estimate.lowDrop.toFixed(2)}–{estimate.highDrop.toFixed(2)} °C)</span>
            <span>Scenario LST: <strong>{estimate.projectedLst.toFixed(2)} °C</strong></span>
          </div>
        </div>

        <div style={{ display: "grid", gap: 10, alignContent: "start" }}>
          {INTERVENTIONS.map((item) => (
            <label key={item.key} style={{ display: "grid", gap: 3 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span><strong>{item.label}</strong> · <span className="muted">{item.mechanism}</span></span>
                <span>{coverage[item.key] || 0}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={item.max}
                step={5}
                value={coverage[item.key] || 0}
                onChange={(e) =>
                  setCoverage((prev) => ({ ...prev, [item.key]: Number(e.target.value) }))
                }
              />
            </label>
          ))}
        </div>
      </div>
    </article>
  );
};
