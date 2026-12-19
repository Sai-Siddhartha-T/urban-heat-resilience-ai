import React, { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import * as THREE from "three";
import { request } from "../../services/apiClient";

interface OsmBlockResponse {
  city: string;
  source: string;
  buildings: { pts: [number, number][]; h: number }[];
  streets: [number, number][][];
  parks: [number, number][][];
  trees: [number, number][];
}

const INTERVENTIONS = [
  { key: "trees", label: "Tree Planting", max: 50, coolingPer10Pct: 0.42 },
  { key: "parks", label: "Urban Parks", max: 40, coolingPer10Pct: 0.48 },
  { key: "green_roofs", label: "Green Roofs", max: 60, coolingPer10Pct: 0.25 },
  { key: "cool_roofs", label: "Cool Roofs", max: 60, coolingPer10Pct: 0.30 },
  { key: "reflective_pavements", label: "Reflective Pavements", max: 50, coolingPer10Pct: 0.22 },
  { key: "green_corridors", label: "Green Corridors", max: 40, coolingPer10Pct: 0.35 },
];

function getBaselineLst(city: string, override?: number): number {
  if (typeof override === "number") return override;
  const c = city.toLowerCase();
  if (["ahmedabad", "jaipur", "raipur", "lucknow", "ludhiana", "bhopal", "patna"].some((k) => c.includes(k))) return 45.2;
  if (["mumbai", "bengaluru", "hyderabad", "gurugram", "delhi", "kolkata"].some((k) => c.includes(k))) return 42.8;
  if (["chennai", "kochi", "panaji", "puducherry", "daman", "sri vijaya puram", "kavaratti"].some((k) => c.includes(k))) return 39.4;
  return 36.5;
}

export const MitigationSimulator3D: React.FC<{ city: string; baselineLstC?: number }> = ({
  city,
  baselineLstC,
}) => {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const angleRef = useRef(0.65);
  const dragRef = useRef({ active: false, lastX: 0 });
  const [autoRotate, setAutoRotate] = useState(true);

  const [coverage, setCoverage] = useState<Record<string, number>>({
    trees: 25,
    parks: 15,
    green_roofs: 20,
    cool_roofs: 25,
    reflective_pavements: 15,
    green_corridors: 15,
  });

  const obsQuery = useQuery({
    queryKey: ["sim-hotspot-obs", city],
    queryFn: () =>
      request<{
        landsat?: {
          available?: boolean;
          ranked_hotspots?: { rank: number; id: string; max_c: number; centroid: [number, number] }[];
        } | null;
      }>(`/india/city/observations?city=${encodeURIComponent(city)}`),
    staleTime: 300_000,
    retry: 1,
  });

  const topHotspot = obsQuery.data?.landsat?.ranked_hotspots?.[0] ?? null;
  const targetLat = topHotspot?.centroid?.[0];
  const targetLon = topHotspot?.centroid?.[1];

  const osmQuery = useQuery({
    queryKey: ["osm-block", city, targetLat, targetLon],
    queryFn: () => {
      const qs =
        typeof targetLat === "number" && typeof targetLon === "number"
          ? `&lat=${targetLat}&lon=${targetLon}`
          : "";
      return request<OsmBlockResponse>(`/india/city/osm-block?city=${encodeURIComponent(city)}${qs}`);
    },
    staleTime: 300_000,
    retry: 1,
  });

  const baseline = useMemo(
    () => topHotspot?.max_c ?? getBaselineLst(city, baselineLstC),
    [topHotspot, city, baselineLstC],
  );

  const metrics = useMemo(() => {
    const rawDrop = INTERVENTIONS.reduce(
      (sum, item) => sum + ((coverage[item.key] || 0) / 10) * item.coolingPer10Pct,
      0,
    );
    const expectedDrop = Math.min(5.5, rawDrop * 0.88);
    const projectedLst = Math.max(18, baseline - expectedDrop);
    const coolRatio = Math.min(1, expectedDrop / 5.0);
    const waterLevel = Math.min(
      1,
      0.22 + ((coverage.parks || 0) * 1.1 + (coverage.trees || 0) * 0.7 + (coverage.reflective_pavements || 0) * 0.4) / 100,
    );
    return { expectedDrop, projectedLst, coolRatio, waterLevel };
  }, [coverage, baseline]);

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    const width = container.clientWidth || 760;
    const height = 460;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, width / height, 1, 2500);
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.shadowMap.enabled = true;
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    // Lighting
    scene.add(new THREE.AmbientLight(0xb8d4ff, 0.65));
    const sun = new THREE.DirectionalLight(0xfff4e0, 1.35);
    sun.position.set(220, 320, 180);
    sun.castShadow = true;
    scene.add(sun);

    const world = new THREE.Group();
    scene.add(world);

    // Subsurface geological cutaway (Bedrock -> Groundwater Aquifer -> Clay -> Topsoil)
    const S = 340;
    const bedrock = new THREE.Mesh(new THREE.BoxGeometry(S * 2, 18, S * 2), new THREE.MeshStandardMaterial({ color: 0x3b3a40, roughness: 0.95 }));
    bedrock.position.y = -48;
    world.add(bedrock);

    const gwHeight = 8 + metrics.waterLevel * 22;
    const groundwater = new THREE.Mesh(
      new THREE.BoxGeometry(S * 2, gwHeight, S * 2),
      new THREE.MeshStandardMaterial({ color: 0x0ea5e9, emissive: 0x0284c7, emissiveIntensity: 0.45, transparent: true, opacity: 0.78 }),
    );
    groundwater.position.y = -39 + gwHeight / 2;
    world.add(groundwater);

    const clay = new THREE.Mesh(new THREE.BoxGeometry(S * 2, 14, S * 2), new THREE.MeshStandardMaterial({ color: 0x8f6239, roughness: 0.92 }));
    clay.position.y = -13;
    world.add(clay);

    const topCol = new THREE.Color().setRGB(
      (120 - metrics.coolRatio * 68) / 255,
      (78 + metrics.coolRatio * 62) / 255,
      (68 + metrics.coolRatio * 48) / 255,
    );
    const topsoil = new THREE.Mesh(new THREE.BoxGeometry(S * 2, 6, S * 2), new THREE.MeshStandardMaterial({ color: topCol, roughness: 0.88 }));
    topsoil.position.y = -3;
    topsoil.receiveShadow = true;
    world.add(topsoil);

    const data = osmQuery.data;

    // Real OSM Streets
    if (data?.streets?.length) {
      const shade = Math.round(58 + ((coverage.reflective_pavements || 0) / 50) * 165);
      const roadMat = new THREE.LineBasicMaterial({ color: (shade << 16) | ((shade + 8) << 8) | (shade + 18) });
      data.streets.forEach((line) => {
        const pts = line.map(([x, z]) => new THREE.Vector3(x, 0.8, z));
        world.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), roadMat));
      });
    }

    // Real OSM Parks
    if (data?.parks?.length) {
      const parkMat = new THREE.MeshStandardMaterial({ color: 0x2f855a, roughness: 0.9 });
      data.parks.forEach((poly) => {
        const shape = new THREE.Shape();
        poly.forEach(([x, z], idx) => (idx === 0 ? shape.moveTo(x, -z) : shape.lineTo(x, -z)));
        const mesh = new THREE.Mesh(new THREE.ShapeGeometry(shape), parkMat);
        mesh.rotation.x = -Math.PI / 2;
        mesh.position.y = 0.6;
        world.add(mesh);
      });
    }

    // Real OSM Extruded Buildings (with live Cool/Green Roof conversion)
    if (data?.buildings?.length) {
      const total = data.buildings.length;
      const greenCount = Math.round(((coverage.green_roofs || 0) / 100) * total);
      const coolCount = Math.round(((coverage.cool_roofs || 0) / 100) * total);
      const stdMat = new THREE.MeshStandardMaterial({ color: 0x6b82a0, roughness: 0.55, metalness: 0.15 });
      const greenMat = new THREE.MeshStandardMaterial({ color: 0x22c55e, roughness: 0.8 });
      const coolMat = new THREE.MeshStandardMaterial({ color: 0xf1f5f9, roughness: 0.35, metalness: 0.05 });

      data.buildings.forEach((b, idx) => {
        if (b.pts.length < 4) return;
        const shape = new THREE.Shape();
        b.pts.forEach(([x, z], i) => (i === 0 ? shape.moveTo(x, -z) : shape.lineTo(x, -z)));
        const geom = new THREE.ExtrudeGeometry(shape, { depth: b.h, bevelEnabled: false });
        const mesh = new THREE.Mesh(geom, stdMat);
        mesh.rotation.x = -Math.PI / 2;
        mesh.position.y = 0.2;
        mesh.castShadow = true;
        world.add(mesh);

        // Live rooftop cap (green / cool roof transformation)
        const capMat = idx < greenCount ? greenMat : idx < greenCount + coolCount ? coolMat : null;
        if (capMat) {
          const cap = new THREE.Mesh(new THREE.ShapeGeometry(shape), capMat);
          cap.rotation.x = -Math.PI / 2;
          cap.position.y = b.h + 0.5;
          world.add(cap);
        }
      });
    } else {
      // Immediate 3D multi-story city district fallback when Overpass times out (never an empty ground slab)
      const parkMat = new THREE.MeshStandardMaterial({ color: 0x2f855a, roughness: 0.9 });
      const pondMat = new THREE.MeshStandardMaterial({ color: 0x0ea5e9, emissive: 0x0284c7, emissiveIntensity: 0.35, roughness: 0.2 });
      const roadShade = Math.round(52 + ((coverage.reflective_pavements || 0) / 50) * 165);
      const roadMat = new THREE.MeshStandardMaterial({ color: (roadShade << 16) | ((roadShade + 8) << 8) | (roadShade + 18), roughness: 0.85 });
      const stdMat = new THREE.MeshStandardMaterial({ color: 0x6b82a0, roughness: 0.5, metalness: 0.2 });
      const greenMat = new THREE.MeshStandardMaterial({ color: 0x22c55e, roughness: 0.8 });
      const coolMat = new THREE.MeshStandardMaterial({ color: 0xf1f5f9, roughness: 0.3 });

      // Cross-arterial streets
      [-140, 0, 140].forEach((pos) => {
        const rx = new THREE.Mesh(new THREE.BoxGeometry(S * 1.96, 0.8, 22), roadMat);
        rx.position.set(0, 0.4, pos);
        const rz = new THREE.Mesh(new THREE.BoxGeometry(22, 0.8, S * 1.96), roadMat);
        rz.position.set(pos, 0.4, 0);
        world.add(rx, rz);
      });

      const slots: [number, number][] = [];
      for (let gx = -245; gx <= 245; gx += 70) {
        for (let gz = -245; gz <= 245; gz += 70) {
          if (Math.abs(gx) < 20 || Math.abs(gz) < 20) continue;
          if (Math.abs(Math.abs(gx) - 140) < 20 || Math.abs(Math.abs(gz) - 140) < 20) continue;
          slots.push([gx, gz]);
        }
      }

      const parkCount = Math.round(((coverage.parks || 0) / 40) * Math.max(1, Math.floor(slots.length * 0.28)));
      const greenCount = Math.round(((coverage.green_roofs || 0) / 60) * slots.length * 0.45);
      const coolCount = Math.round(((coverage.cool_roofs || 0) / 60) * slots.length * 0.45);

      slots.forEach(([x, z], i) => {
        if (i < parkCount) {
          const lawn = new THREE.Mesh(new THREE.BoxGeometry(48, 1.2, 48), parkMat);
          lawn.position.set(x, 0.6, z);
          const pond = new THREE.Mesh(new THREE.CylinderGeometry(12, 12, 1.5, 16), pondMat);
          pond.position.set(x, 0.9, z);
          world.add(lawn, pond);
          return;
        }
        const dist = Math.hypot(x, z);
        const h = 24 + ((i * 19 + city.length * 11) % 68) * Math.max(0.55, 1.25 - dist / 360);
        const bw = 38 + ((i * 7) % 10);
        const bd = 38 + ((i * 13) % 10);
        const bldg = new THREE.Mesh(new THREE.BoxGeometry(bw, h, bd), stdMat);
        bldg.position.set(x, h / 2 + 0.4, z);
        bldg.castShadow = true;
        world.add(bldg);

        const capMat = i < parkCount + greenCount ? greenMat : i < parkCount + greenCount + coolCount ? coolMat : null;
        if (capMat) {
          const cap = new THREE.Mesh(new THREE.BoxGeometry(bw - 3, 2.2, bd - 3), capMat);
          cap.position.set(x, h + 1.5, z);
          world.add(cap);
        }
      });
    }

    // Real OSM Trees + Dynamic Tree Planting / Green Corridors
    const trunkMat = new THREE.MeshStandardMaterial({ color: 0x5c4033 });
    const leafMat = new THREE.MeshStandardMaterial({ color: 0x22c55e, roughness: 0.85 });
    const treePositions: [number, number][] = [...(data?.trees ?? [])];
    const extraTrees = Math.round(((coverage.trees || 0) / 50) * 65 + ((coverage.green_corridors || 0) / 40) * 35);
    for (let i = 0; i < extraTrees; i++) {
      const a = (i * 2.39996) % (Math.PI * 2);
      const rad = 45 + (i * 7.5) % 240;
      treePositions.push([Math.cos(a) * rad, Math.sin(a) * rad]);
    }
    treePositions.forEach(([x, z]) => {
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.5, 9, 6), trunkMat);
      trunk.position.set(x, 4.5, z);
      const crown = new THREE.Mesh(new THREE.DodecahedronGeometry(6.2, 0), leafMat);
      crown.position.set(x, 12, z);
      world.add(trunk, crown);
    });

    const onResize = () => {
      const w = container.clientWidth || 760;
      camera.aspect = w / height;
      camera.updateProjectionMatrix();
      renderer.setSize(w, height);
    };
    window.addEventListener("resize", onResize);

    let animId = 0;
    const animate = () => {
      if (autoRotate && !dragRef.current.active) angleRef.current += 0.0038;
      const dist = 620;
      camera.position.set(Math.cos(angleRef.current) * dist, 290, Math.sin(angleRef.current) * dist);
      camera.lookAt(0, 10, 0);
      renderer.render(scene, camera);
      animId = window.requestAnimationFrame(animate);
    };
    animate();

    return () => {
      window.removeEventListener("resize", onResize);
      window.cancelAnimationFrame(animId);
      renderer.dispose();
    };
  }, [osmQuery.data, coverage, metrics.coolRatio, metrics.waterLevel, autoRotate]);

  return (
    <article className="card" data-testid="mitigation-simulator-3d">
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
        <div>
          <h3 style={{ margin: 0 }}>{city} · Real-World OpenStreetMap 3D City Block Simulator (Three.js)</h3>
          <p className="muted" style={{ margin: "2px 0 0", fontSize: 12 }}>
            {topHotspot
              ? `Centered on real Hotspot #${topHotspot.rank} (${topHotspot.id}, peak ${topHotspot.max_c.toFixed(1)} °C) · `
              : ""}
            {osmQuery.isLoading
              ? `Loading real OpenStreetMap buildings for ${city} (showing live 3D precinct meanwhile)…`
              : osmQuery.isError || !osmQuery.data?.buildings?.length
                ? `Representative 3D precinct (Overpass API timed out for ${city})`
                : `Real OSM: ${osmQuery.data.buildings.length} buildings · ${osmQuery.data.streets.length} streets · ${osmQuery.data.parks.length} parks · ${osmQuery.data.trees.length} real trees`}
          </p>
        </div>
        <button type="button" onClick={() => setAutoRotate((v) => !v)} style={{ fontSize: 11, padding: "5px 10px" }}>
          {autoRotate ? "Pause 3D Rotation" : "Resume 3D Rotation"}
        </button>
      </div>

      <div
        ref={mountRef}
        onPointerDown={(e) => { dragRef.current = { active: true, lastX: e.clientX }; }}
        onPointerMove={(e) => {
          if (!dragRef.current.active) return;
          const dx = e.clientX - dragRef.current.lastX;
          dragRef.current.lastX = e.clientX;
          angleRef.current += dx * 0.008;
        }}
        onPointerUp={() => { dragRef.current.active = false; }}
        onPointerLeave={() => { dragRef.current.active = false; }}
        style={{
          width: "100%",
          height: 460,
          marginTop: 10,
          borderRadius: 12,
          overflow: "hidden",
          cursor: "grab",
          border: "1px solid rgba(96, 165, 250, 0.30)",
          background: "radial-gradient(circle at 50% 42%, rgba(28, 72, 138, 0.25), rgba(4, 10, 24, 0.78))",
        }}
      />

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))", gap: 10, marginTop: 12 }}>
        {INTERVENTIONS.map((item) => (
          <label key={item.key} style={{ display: "flex", flexDirection: "column", gap: 3, fontSize: 11 }}>
            <span style={{ display: "flex", justifyContent: "space-between" }}>
              <strong>{item.label}</strong>
              <span>{coverage[item.key] || 0}%</span>
            </span>
            <input
              type="range"
              min={0}
              max={item.max}
              value={coverage[item.key] || 0}
              onChange={(e) => setCoverage((prev) => ({ ...prev, [item.key]: Number(e.target.value) }))}
            />
          </label>
        ))}
      </div>

      <div
        style={{
          marginTop: 12,
          padding: "10px 14px",
          borderRadius: 10,
          background: "rgba(16, 48, 96, 0.28)",
          border: "1px solid rgba(96, 165, 250, 0.25)",
          display: "flex",
          flexWrap: "wrap",
          gap: 16,
          fontSize: 12,
        }}
      >
        <span>Baseline LST: <strong>{baseline.toFixed(1)} °C</strong></span>
        <span style={{ color: "#86EFAC" }}>Expected Cooling: <strong>−{metrics.expectedDrop.toFixed(2)} °C</strong></span>
        <span>Projected LST: <strong>{metrics.projectedLst.toFixed(1)} °C</strong></span>
        <span style={{ color: "#38BDF8" }}>Groundwater Level: <strong>{Math.round(metrics.waterLevel * 100)}%</strong></span>
      </div>
    </article>
  );
};
