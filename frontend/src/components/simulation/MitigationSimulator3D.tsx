import brick from "./materials/brick_wall_001.jpg";
import clay from "./materials/clay_plaster.jpg";
import blue from "./materials/blue_plaster_wall.jpg";
import asphaltUrl from "./materials/asphalt_02.jpg";
import concreteUrl from "./materials/concrete_wall_007.jpg";
import tileUrl from "./materials/pavement_02.jpg";
import React, { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { request } from "../../services/apiClient";

import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { interventions } from "./plan";
import "./block.css";
type XY = [number, number];
type Building = {
  sourceHeight?: [number, string, number];
  pts: XY[];
  prior?: number;
  h: number | null;
};
type Block = {
  city: string;
  lat: number;
  lon: number;
  island: boolean;
  core?: Block & { rgb: string };
  reference: { product: string; maximum: number; name: string };
  soil: (number | null)[];
  well: null | { km: number; date: string; depth: number };
  crowns?: [number, number, number][];
  treeNodes?: [number, number, number][];
  canopy?: XY[];
  lamps?: XY[];
  planting?: XY[];
  streets: [XY[], string][];
  parks: XY[][];
  water: XY[][];
  buildings: Building[];
};
const soilNames = [
  "Unavailable",
  "Clay",
  "Silty clay",
  "Sandy clay",
  "Clay loam",
  "Silty clay loam",
  "Sandy clay loam",
  "Loam",
  "Silt loam",
  "Sandy loam",
  "Silt",
  "Loamy sand",
  "Sand",
];
const colors = [
  0x455363, 0x884b3e, 0x95624c, 0xb07553, 0xa6714b, 0x925b49, 0xcb8952,
  0x895e43, 0x8d745d, 0xc39766, 0xb19674, 0xccac7b, 0xe7c991,
];
const blank: Record<string, number> = {};
function makeFacadeTexture(
  base: string,
  winColor: string,
  trimColor: string,
  cols: number,
  rows: number,
  finish: string,
  glassStyle = false,
): THREE.CanvasTexture {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 512;
  const ctx = c.getContext("2d")!;
  ctx.fillStyle = base;
  ctx.fillRect(0, 0, c.width, c.height);

  // Subtle concrete/glass grain
  for (let i = 0; i < 1800; i++) {
    ctx.fillStyle = `rgba(255,255,255,${i % 3 === 0 ? 0.035 : 0.015})`;
    ctx.fillRect((i * 73) % 256, (i * 137) % 512, 3, 2);
  }

  const cw = c.width / cols;
  const rh = c.height / rows;
  for (let r = 0; r < rows; r++) {
    // Horizontal floor slab / spandrel
    ctx.fillStyle = trimColor;
    ctx.fillRect(0, r * rh, c.width, glassStyle ? 4 : 6);
    for (let col = 0; col < cols; col++) {
      const inset = glassStyle ? 2 : cols + (base.charCodeAt(2) % 8);
      const px = col * cw + inset;
      const py = r * rh + (glassStyle ? 5 : 8);
      const pw = cw - inset * 2;
      const ph = rh - (glassStyle ? 7 : 14 + inset);
      ctx.fillStyle = winColor;
      ctx.fillRect(px, py, pw, ph);
      // Sky reflection sheen on glass
      const grad = ctx.createLinearGradient(px, py, px + pw, py + ph);
      grad.addColorStop(
        0,
        glassStyle ? "rgba(180,220,245,0.22)" : "rgba(255,255,255,0.08)",
      );
      grad.addColorStop(1, "rgba(0,0,0,0.18)");
      ctx.fillStyle = grad;
      ctx.fillRect(px, py, pw, ph);
      // Occasional subtle interior highlight
      if ((r * 13 + col * 7) % 11 === 0) {
        ctx.fillStyle = "rgba(235, 225, 200, 0.22)";
        ctx.fillRect(px, py, pw, ph);
      }
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  // Blend photographic masonry under the window frames.
  const photo = new Image();
  photo.onload = () => {
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, c.width, c.height);
    for (let r = 0; r < rows; r++)
      for (let col = 0; col < cols; col++) {
        const inset = glassStyle ? 2 : cols + (base.charCodeAt(2) % 8);
        const x = col * cw + inset,
          y = r * rh + (glassStyle ? 5 : 8),
          w = cw - inset * 2,
          h = rh - (glassStyle ? 7 : 14 + inset);
        ctx.fillStyle = "rgba(230,235,232,.52)";
        ctx.fillRect(x + w * 0.55, y, 1.25, h);
        ctx.fillRect(x - 1, y + h, w + 2, 1.5);
        ctx.rect(x, y, w, h);
      }
    ctx.clip("evenodd");
    ctx.globalAlpha = 0.6;
    for (let y = 0; y < 512; y += 128)
      for (let x = 0; x < 256; x += 128) ctx.drawImage(photo, x, y, 128, 128);
    ctx.restore();
    tex.needsUpdate = true;
  };
  photo.src = finish;
  return tex;
}

function shapeOf(pts: XY[]) {
  return new THREE.Shape(pts.map(([x, z]) => new THREE.Vector2(x, -z)));
}
function buildSurface(
  data: Block,
  mix: Record<string, number>,
  url: string,
  fail: () => void,
  proposal = false,
) {
  const group = new THREE.Group();
  const batches = new Map<THREE.Material, THREE.BufferGeometry[]>();
  function add(g: THREE.BufferGeometry, m: THREE.Material) {
    const v = g.index ? g.toNonIndexed() : g;
    if (!batches.has(m)) batches.set(m, []);
    batches.get(m)!.push(v);
  }
  const material = (color: number) =>
    new THREE.MeshStandardMaterial({
      color,
      roughness: 0.88,
      side: THREE.DoubleSide,
    });
  if (!proposal) {
    const satellite = new THREE.TextureLoader().load(
      url,
      undefined,
      undefined,
      fail,
    );
    satellite.colorSpace = THREE.SRGBColorSpace;
    satellite.anisotropy = 4;
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(640, 640),
      new THREE.MeshStandardMaterial({ map: satellite, roughness: 1 }),
    );
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    group.add(ground);
    const water = material(0x287e99),
      grass = material(0x507957);
    // Waterway outlines can include dry seasonal riverbeds. Keep the observed surface visible.
    water.transparent = true;
    water.opacity = 0.16;
    grass.transparent = true;
    grass.opacity = 0.28;
    for (const [polys, mat] of [
      [data.parks, grass],
      [data.water, water],
    ] as const) {
      for (const pts of polys)
        if (pts.length > 2)
          add(
            new THREE.ShapeGeometry(shapeOf(pts))
              .rotateX(-Math.PI / 2)
              .translate(0, 0.08, 0),
            mat,
          );
    }
  }
  function surface(url: string, repeat: number) {
    const map = new THREE.TextureLoader().load(url);
    map.wrapS = map.wrapT = THREE.RepeatWrapping;
    map.repeat.set(repeat, repeat);
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 4;
    return map;
  }
  const road = material(0xd1d1d1),
    bright = material(0xb2bac0),
    paint = material(0xf6ddb0),
    edge = material(0x898582);
  if (!proposal) {
    road.map = surface(asphaltUrl, 1 / 5);
    edge.map = surface(tileUrl, 1 / 4);
    edge.color.setHex(0xffffff);
  }
  const segment = (
    x: number,
    z: number,
    length: number,
    width: number,
    angle: number,
    y: number,
    m: THREE.Material,
  ) => {
    const plane = new THREE.PlaneGeometry(length, width);
    if (m === road || m === edge) {
      const uv = plane.attributes.uv;
      for (let n = 0; n < uv.count; n++)
        uv.setXY(n, uv.getX(n) * length, uv.getY(n) * width);
    }
    add(
      plane
        .rotateX(-Math.PI / 2)
        .rotateY(-angle)
        .translate(x, y, z),
      m,
    );
  };
  const nodes = data.treeNodes ?? [];
  const trees: XY[] = proposal
    ? []
    : data.crowns
      ? [...nodes, ...data.crowns].map(([x, z]) => [x, z])
      : [...(data.canopy ?? [])];
  const existing = trees.length;
  const planting = data.planting ?? [];
  const count = Math.ceil((planting.length * (mix.trees || 0)) / 100);
  const corridor = Math.ceil(
    (planting.length * (mix.green_corridors || 0)) / 100,
  );
  // Continuous runs for corridors, dispersed sites for individual planting.
  trees.push(...planting.slice(0, corridor));
  const rest = planting.slice(corridor);
  for (let i = 0; i < Math.min(count, rest.length); i++)
    trees.push(rest[Math.floor((i * rest.length) / count)]);

  data.streets.forEach(([line, k], index) => {
    const wide = ["motorway", "trunk", "primary", "secondary"].includes(k);
    const width = wide ? 10 : k === "path" ? 1.8 : k === "service" ? 3.6 : 5.5;
    const treated = (index * 37) % 100 < (mix.reflective_pavements || 0);
    for (let i = 1; i < line.length; i++) {
      const [x, z] = line[i - 1],
        dx = line[i][0] - x,
        dz = line[i][1] - z,
        L = Math.hypot(dx, dz);
      if (L < 0.1) continue;
      const angle = Math.atan2(dz, dx),
        cx = x + dx / 2,
        cz = z + dz / 2;
      if (proposal) {
        if (treated) segment(cx, cz, L + 0.9, width, angle, 0.218, bright);
        continue;
      }
      segment(cx, cz, L + 1, width + 1.2, angle, 0.14, edge);
      segment(cx, cz, L + 0.9, width, angle, 0.19, treated ? bright : road);
      if (width >= 5 && L > 12) {
        for (const side of [-1, 1]) {
          const offset = side * (width / 2 - 0.28);
          segment(
            cx - (dz / L) * offset,
            cz + (dx / L) * offset,
            L - 0.6,
            0.13,
            angle,
            0.245,
            paint,
          );
        }
        if (L > 42 && i === 1)
          for (let stripe = -2; stripe <= 2; stripe++)
            segment(
              x + (dx / L) * (7 + stripe * 0.66),
              z + (dz / L) * (7 + stripe * 0.66),
              0.32,
              width - 0.85,
              angle,
              0.27,
              paint,
            );
      }
      if (wide)
        for (let j = 3; j < L - 1; j += 9)
          segment(
            x + (j * dx) / L,
            z + (j * dz) / L,
            3,
            0.3,
            angle,
            0.26,
            paint,
          );
    }
  });
  const walls = proposal
    ? []
    : [
        ["#eee7d9", "#314251", "#c4bbad"],
        ["#ce9676", "#303c46", "#f2d3b3"],
        ["#afbfc7", "#193b51", "#eef0e6"],
        ["#747980", "#1c3342", "#b5b9bb"],
        ["#dfd7cb", "#475764", "#988574"],
        ["#e5c895", "#244357", "#fff0d4"],
      ].map(([base, glass, trim], i) => {
        const map = makeFacadeTexture(
          base,
          glass,
          trim,
          5,
          8,
          [clay, brick, blue, concreteUrl, clay, brick][i],
          i === 2,
        );
        map.repeat.set(1 / 14, 1 / 25);
        map.anisotropy = 8;
        return new THREE.MeshStandardMaterial({ map, side: THREE.DoubleSide });
      });
  const steel = material(0x596670),
    concrete = material(0xdad6c8);
  // Repeated architectural details share one draw call per finish.
  const fixtures = new Map<THREE.Material, THREE.Matrix4[]>();
  function box(
    m: THREE.Material,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    a = 0,
  ) {
    if (!fixtures.has(m)) fixtures.set(m, []);
    fixtures.get(m)!.push(
      new THREE.Matrix4()
        .makeRotationY(-a)
        .scale(new THREE.Vector3(w, h, d))
        .setPosition(x, y, z),
    );
  }
  const roofs = [0xe0c19b, 0xb7b5ae, 0xb67856, 0x9eb3b9, 0xe8d9be].map(
    material,
  );
  if (!proposal) {
    const roofMap = surface(concreteUrl, 1 / 7);
    for (const m of roofs) {
      m.map = roofMap;
      m.color.multiplyScalar(1.65);
    }
    const light = material(0xfff3ca);
    light.emissive.setHex(0xffe9ba);
    for (const [x, z] of data.lamps ?? []) {
      box(steel, x, 2.9, z, 0.13, 5.8, 0.13);
      box(steel, x, 0.43, z, 0.29, 0.86, 0.29);
      box(steel, x, 5.85, z, 0.86, 0.18, 0.54);
      box(light, x, 5.71, z, 0.72, 0.13, 0.43);
    }
  }
  const green = material(0x60a659),
    cool = material(0xf7fcff),
    trim = material(0xe6dccc);
  data.buildings.forEach(({ pts, h, prior, sourceHeight }, i) => {
    if (pts.length < 3) return;
    const height = h ?? prior ?? sourceHeight?.[0] ?? 4;
    const outline = shapeOf(pts);
    if (proposal) {
      const portion =
        ((((i * 7919) % data.buildings.length) + 0.5) * 100) /
        data.buildings.length;
      const planted = mix.green_roofs || 0;
      if (portion < planted + (mix.cool_roofs || 0))
        add(
          new THREE.ShapeGeometry(outline)
            .rotateX(-Math.PI / 2)
            .translate(0, height + 0.19, 0),
          portion < planted ? green : cool,
        );
      return;
    }
    const sides = new THREE.ExtrudeGeometry(outline, {
      depth: height,
      bevelEnabled: false,
    }).rotateX(-Math.PI / 2);
    add(sides, walls[(i * 17 + Math.round(height)) % walls.length]);
    // Use an interior triangle so rooftop equipment follows irregular outlines.
    const triangles = THREE.ShapeUtils.triangulateShape(
      outline.getPoints(),
      [],
    );
    let radius = 0,
      center: XY = [0, 0];
    for (const [a, b, c] of triangles) {
      const [x, z] = pts[a],
        [u, v] = pts[b],
        [r, t] = pts[c];
      const size =
        Math.abs((u - x) * (t - z) - (v - z) * (r - x)) /
        (3 *
          Math.max(
            0.1,
            Math.hypot(u - x, v - z),
            Math.hypot(r - x, t - z),
            Math.hypot(u - r, v - t),
          ));
      if (size > radius) {
        radius = size;
        center = [(x + u + r) / 3, (z + v + t) / 3];
      }
    }
    if (radius > 0.88 && i % 4 !== 0) {
      const [x, z] = center,
        w = Math.min(3.6, radius * 1.36);
      box(concrete, x, height + 0.72, z, w, 1.3, w * 0.82);
      box(steel, x, height + 1.43, z, w + 0.1, 0.15, w * 0.86);
      box(trim, x, height + 1.54, z, w * 0.7, 0.1, w * 0.6);
    }
    add(
      new THREE.ShapeGeometry(outline)
        .rotateX(-Math.PI / 2)
        .translate(0, height + 0.09, 0),
      roofs[i % 5],
    );
    if (height >= 3) {
      for (let a = 0; a < pts.length; a++) {
        const [x, z] = pts[a],
          [u, v] = pts[(a + 1) % pts.length];
        const length = Math.hypot(u - x, v - z),
          angle = Math.atan2(v - z, u - x);
        box(
          trim,
          (x + u) / 2,
          height + 0.32,
          (z + v) / 2,
          length,
          0.54,
          0.23,
          angle,
        );
        if (length > 6 && height > 6 && i % 3 !== 0) {
          for (let y = 3.15; y < height - 0.7; y += 3.15)
            box(
              i % 2 ? concrete : steel,
              (x + u) / 2,
              y,
              (z + v) / 2,
              length * 0.97,
              0.19,
              i % 2 ? 1.12 : 0.48,
              angle,
            );
        }
        segment(
          (x + u) / 2,
          (z + v) / 2,
          Math.hypot(u - x, v - z),
          0.35,
          Math.atan2(v - z, u - x),
          height + 0.2,
          trim,
        );
      }
    }
  });
  if (mix.parks)
    for (let i = 0; i < Math.ceil(mix.parks / 5); i++) {
      const line = data.streets[i % data.streets.length]?.[0];
      if (!line?.length) continue;
      const [x, z] = line[Math.floor(line.length / 2)];
      add(
        new THREE.CircleGeometry(9, 20)
          .rotateX(-Math.PI / 2)
          .translate(x + 12, 0.13, z),
        green,
      );
      trees.push([x + 12, z], [x + 16, z + 3], [x + 7, z - 3]);
    }
  for (const [m, list] of batches) {
    const merged = mergeGeometries(list);
    const obj = new THREE.Mesh(merged, m);
    obj.castShadow = walls.some((w) => w === m);
    obj.receiveShadow = true;
    group.add(obj);
    list.forEach((g) => g.dispose());
  }
  fixtures.forEach((transforms, mat) => {
    const mesh = new THREE.InstancedMesh(
      new THREE.BoxGeometry(),
      mat,
      transforms.length,
    );
    transforms.forEach((matrix, i) => mesh.setMatrixAt(i, matrix));
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
  });
  if (trees.length) {
    const trunk = new THREE.InstancedMesh(
      new THREE.CylinderGeometry(0.34, 0.48, 5, 7),
      material(0x634637),
      trees.length,
    );
    const crown = new THREE.InstancedMesh(
      new THREE.IcosahedronGeometry(2.35, 1),
      material(0xffffff),
      trees.length * 4,
    );
    trees.forEach(([x, z], i) => {
      const treeH =
        i < existing ? (data.crowns?.[i - nodes.length]?.[2] ?? 9) : 9;
      const scale = treeH / 9;
      trunk.setMatrixAt(
        i,
        new THREE.Matrix4()
          .makeScale(Math.sqrt(scale), scale, Math.sqrt(scale))
          .setPosition(x, 2.5 * scale, z),
      );
      const size =
        (0.72 + Math.abs(Math.sin(x * 3 + z)) * 0.55) *
        Math.min(1.4, Math.sqrt(scale));
      for (let j = 0; j < 4; j++) {
        const angle = j * 2.094 + x,
          r = j === 3 ? 0 : 1.42 * size;
        const m = new THREE.Matrix4()
          .makeRotationY(angle)
          .scale(
            new THREE.Vector3(size, scale * (j === 3 ? 1.16 : 0.86), size),
          );
        crown.setMatrixAt(
          i * 4 + j,
          m.setPosition(
            x + Math.cos(angle) * r,
            4.9 * scale + (j === 3 ? 1.9 : 0) * size,
            z + Math.sin(angle) * r,
          ),
        );
        crown.setColorAt(
          i * 4 + j,
          new THREE.Color().setHSL(
            i < existing ? 0.225 + (i % 5) * 0.011 : 0.345,
            i < existing ? 0.39 : 0.68,
            (i < existing ? 0.235 : 0.38) + 0.024 * j + 0.011 * (i % 6),
          ),
        );
      }
    });
    trunk.castShadow = crown.castShadow = true;
    group.add(trunk, crown);
  }
  return group;
}
function release(group: THREE.Object3D) {
  const mats = new Set<THREE.Material>();
  group.traverse((o) => {
    if (o instanceof THREE.Mesh || o instanceof THREE.Line) {
      o.geometry.dispose();
      if (o instanceof THREE.InstancedMesh) o.dispose();
      for (const m of [o.material].flat()) mats.add(m);
    }
  });
  mats.forEach((m) => {
    if (m instanceof THREE.MeshStandardMaterial) m.map?.dispose();
    m.dispose();
  });
}
function Viewer({
  data,
  mix,
  image,
}: {
  data: Block;
  mix: Record<string, number>;
  image: string;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [visible, show] = useState([true, true, true]);
  const [split, separate] = useState(true);
  const [rotate, spin] = useState(false);
  const [error, report] = useState("");
  const sceneRef = useRef<
    | {
        scene: THREE.Scene;
        groups: THREE.Group[];
        controls: OrbitControls;
        reset: (top: boolean) => void;
        detail: () => void;
      }
    | undefined
  >(undefined);
  useEffect(() => {
    const el = host.current!;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        alpha: true,
        antialias: true,
        powerPreference: "high-performance",
      });
    } catch {
      report("WebGL unavailable. Satellite view only.");
      return;
    }
    renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.12;
    el.appendChild(renderer.domElement);
    const camera = new THREE.PerspectiveCamera(37, 1, 1, 5000);
    const scene = new THREE.Scene();
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.autoRotateSpeed = 0.55;
    controls.minDistance = 50;
    controls.maxDistance = 2700;
    controls.maxPolarAngle = Math.PI * 0.495;
    const reset = (top = false) => {
      const k = Math.max(1, 1.05 / camera.aspect);
      camera.position.set(
        ...((top ? [0, 1090 * k, 0.1] : [830 * k, 680 * k, 930 * k]) as [
          number,
          number,
          number,
        ]),
      );
      controls.target.set(0, top ? 0 : -55, 0);
      controls.update();
    };
    const observer = new ResizeObserver(() => {
      if (!el.clientWidth) return;
      renderer.setSize(el.clientWidth, el.clientHeight);
      camera.aspect = el.clientWidth / el.clientHeight;
      camera.updateProjectionMatrix();
    });
    observer.observe(el);
    const sun = new THREE.DirectionalLight(0xffe0b5, 2.5);
    sun.position.set(-380, 460, 270);
    sun.castShadow = true;
    Object.assign(sun.shadow.camera, {
      left: -480,
      right: 480,
      bottom: -480,
      top: 480,
      near: 1,
      far: 1500,
    });
    sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.normalBias = 0.18;
    scene.add(sun, new THREE.HemisphereLight(0xd7edff, 0xbbaba2, 1.9));
    const groups = [new THREE.Group(), new THREE.Group(), new THREE.Group()];
    groups.forEach((g) => scene.add(g));
    function slab(
      group: THREE.Group,
      y: number,
      h: number,
      col: number,
      opacity = 1,
    ) {
      const m = new THREE.Mesh(
        new THREE.BoxGeometry(640, h, 640),
        new THREE.MeshStandardMaterial({
          color: col,
          transparent: opacity < 1,
          opacity,
          roughness: opacity < 1 ? 0.22 : 0.92,
        }),
      );
      m.position.y = y;
      group.add(m);
      const lines = new THREE.LineSegments(
        new THREE.EdgesGeometry(m.geometry),
        new THREE.LineBasicMaterial({
          color: 0xd0e8fa,
          transparent: true,
          opacity: 0.23,
        }),
      );
      lines.position.y = y;
      group.add(lines);
    }
    slab(groups[0], -2.5, 4.8, 0x3c4340);
    data.soil.forEach((t, i) => slab(groups[1], -5 - i * 9, 9, colors[t ?? 0]));
    slab(groups[2], -13, 26, data.well ? 0x1189b0 : 0x49576a, 0.78);
    if (data.well)
      for (let i = 0; i < 4; i++)
        slab(groups[2], -4 - i * 6, 0.25, 0x5bdbec, 0.35);
    const detail = () => {
      const tiles = new Map<string, { x: number; z: number; count: number }>();
      for (const building of data.buildings) {
        const [x, z] = building.pts[0];
        const key = Math.floor(x / 95) + "," + Math.floor(z / 95);
        const tile = tiles.get(key) ?? { x: 0, z: 0, count: 0 };
        tile.x += x;
        tile.z += z;
        tile.count++;
        tiles.set(key, tile);
      }
      // Frame a built cluster near a mapped street, preferring the hotspot centre.
      const anchors: XY[] = [];
      for (const [line, k] of data.streets) {
        if (k === "path") continue;
        for (let j = 1; j < line.length; j++) {
          const [x, z] = line[j - 1],
            dx = line[j][0] - x,
            dz = line[j][1] - z;
          const n = Math.ceil(Math.hypot(dx, dz) / 20);
          for (let a = 0; a < n; a++)
            anchors.push([x + (dx * a) / n, z + (dz * a) / n]);
        }
      }
      const score = (t: { x: number; z: number; count: number }) => {
        const x = t.x / t.count,
          z = t.z / t.count;
        let street = 100;
        for (const [u, v] of anchors)
          street = Math.min(street, Math.hypot(x - u, z - v));
        return Math.sqrt(t.count) / (1 + Math.hypot(x, z) / 175 + street / 42);
      };
      const cluster = [...tiles.values()].sort(
        (a, b) => score(b) - score(a),
      )[0];
      if (!cluster) return;
      // Curated local sightlines avoid foreground warehouses and empty lots.
      const framing: Record<string, [number, number, number, number]> = {
        Delhi: [-48, 143, 94, 74],
        "Sri Vijaya Puram": [-218, -221, 82, 78],
        Shillong: [-225, 146, 64, -71],
        Kavaratti: [-145, 152, 65, -68],
        Kolkata: [15, -213, -73, 81],
        Dehradun: [163, 225, -75, -66],
        Leh: [47, 226, 68, -74],
      };
      const [x, z, dx, dz] = framing[data.city] ?? [
        cluster.x / cluster.count,
        cluster.z / cluster.count,
        cluster.x > 0 ? -81 : 81,
        cluster.z > 0 ? -103 : 103,
      ];
      controls.target.set(x, 5, z);
      camera.position.set(x + dx, 76, z + dz);
      controls.update();
    };
    detail();
    sceneRef.current = { scene, groups, controls, reset, detail };
    let active = true;
    const io = new IntersectionObserver((entries) => {
      active = entries[0].isIntersecting;
    });
    io.observe(el);
    let lastFrame = 0;
    renderer.setAnimationLoop((time) => {
      if (active && time - lastFrame >= 30) {
        lastFrame = time;
        controls.update();
        renderer.render(scene, camera);
      }
    });
    return () => {
      observer.disconnect();
      io.disconnect();
      renderer.setAnimationLoop(null);
      controls.dispose();
      release(scene);
      sun.shadow.dispose();
      renderer.dispose();
      renderer.domElement.remove();
      sceneRef.current = undefined;
    };
  }, [data]);
  useEffect(() => {
    const root = sceneRef.current?.groups[0];
    if (!root) return;
    const group = buildSurface(data, {}, image, () =>
      report("Satellite image unavailable."),
    );
    root.add(group);

    return () => {
      root.remove(group);
      release(group);
    };
  }, [data, image]);
  // Keep all baseline geometry and imagery resident while sliders move.
  useEffect(() => {
    const root = sceneRef.current?.groups[0];
    if (!root || !Object.values(mix).some((v) => v > 0)) return;
    const group = buildSurface(data, mix, image, () => {}, true);
    root.add(group);
    return () => {
      root.remove(group);
      release(group);
    };
  }, [data, mix, image]);
  useEffect(() => {
    const state = sceneRef.current;
    if (!state) return;
    state.controls.autoRotate = rotate;
    state.groups.forEach((g, i) => {
      g.visible = visible[i];
      g.position.y =
        i === 0 ? 0 : i === 1 ? (split ? -44 : -5) : split ? -138 : -60;
    });
  }, [visible, split, rotate, data]);
  return (
    <>
      <div className="ex-controls">
        {["Buildings & roads", "Soil", "Groundwater"].map((s, i) => (
          <button
            key={s}
            aria-pressed={visible[i]}
            onClick={() => {
              show(visible.map((v, j) => (i === j ? !v : v)));
              sceneRef.current?.reset(false);
            }}
          >
            {s}
          </button>
        ))}
        <button
          aria-pressed={split}
          onClick={() => {
            separate(!split);
            sceneRef.current?.reset(false);
          }}
        >
          {split ? "Stack layers" : "Separate layers"}
        </button>
        <button
          onClick={() => {
            spin(false);
            show((v) => [true, v[1], v[2]]);
            sceneRef.current?.detail();
          }}
        >
          Street detail
        </button>
        <button onClick={() => sceneRef.current?.reset(true)}>Top view</button>
        <button onClick={() => sceneRef.current?.reset(false)}>
          Reset view · Overview
        </button>
        <button aria-pressed={rotate} onClick={() => spin(!rotate)}>
          {rotate ? "Pause" : "Orbit"}
        </button>
        <button
          onClick={() =>
            host.current
              ?.requestFullscreen?.()
              .catch(() => report("Fullscreen unavailable."))
          }
        >
          Fullscreen
        </button>
      </div>
      <div ref={host} className="block-stage">
        {error.includes("WebGL") && (
          <img alt="Sentinel-2 surface" src={image} />
        )}
      </div>
      {error && <p role="status">{error}</p>}
    </>
  );
}
export const MitigationSimulator3D: React.FC<{
  city: string;
  site?: { lat: number; lon: number; name: string };
  product?: string;
  saved?: Record<string, number>;
  onMix?: (v: Record<string, number>) => void;
  onPreview?: (before: boolean) => void;
  allocation?: Record<string, number>;
  baselineLstC?: number;
}> = ({ city, site, allocation, product, onMix, onPreview, saved }) => {
  const [draft, setDraft] = useState<Record<string, number>>({});
  const url =
    "/india/city/osm-block/miniature?city=" + encodeURIComponent(city);
  const q = useQuery({
    queryKey: ["city-miniature", city],
    queryFn: () => request<Block>(url),
    staleTime: Infinity,
    retry: false,
  });
  const [peakCity, choosePeak] = useState("");
  const core = q.data?.core;
  const useCore = !!core && peakCity !== city;
  const b = useCore ? core : q.data;
  if (!b)
    return (
      <section className="card" role="status">
        {q.error
          ? "City block unavailable. No substitute geometry shown."
          : "Loading mapped city block…"}
      </section>
    );
  const match =
    !site ||
    (!b.island &&
      product === b.reference.product &&
      Math.abs(b.lat - site.lat) < 0.00001 &&
      Math.abs(b.lon - site.lon) < 0.00001);
  const mix = allocation ?? draft;
  const sliders = saved ?? mix;
  const extra = b.buildings.filter((v) => v.sourceHeight).length;
  const prior = b.buildings.filter((v) => v.prior != null).length;
  const heights = b.buildings.filter((v) => v.h != null).length;
  return (
    <article className="card miniature" data-testid="mitigation-simulator-3d">
      <small>
        {city} · 640 × 640 m ·{" "}
        {Object.values(mix).some((v) => v > 0) ? "PROPOSAL" : "BASELINE"}
      </small>
      <h3>
        {b.island
          ? "Island centre reference"
          : b.reference.name +
            " · " +
            b.reference.maximum.toFixed(2) +
            " °C peak surface temperature"}
      </h3>
      <p>
        {b.lat.toFixed(5)}, {b.lon.toFixed(5)} · {b.buildings.length} footprints
        · {b.streets.length} road and path segments. Drag to orbit, scroll to
        zoom and right-drag to pan.
      </p>
      {b.buildings.length < 20 && (
        <p className="block-note">
          Sparse footprint coverage around the peak. The hottest surface may be
          open ground. Inspect the satellite image before choosing roof
          treatments.
        </p>
      )}
      {b.island && (
        <p>
          No qualifying hotspot. The study maximum lies away from the
          settlement. No offshore reading is assigned to this block.
        </p>
      )}
      {!match && (
        <p className="block-note">
          This city reference block differs from {site?.name}. The mix is shown
          here for illustration only. The plan and costs still refer to location
          A.
        </p>
      )}
      {core && (
        <div className="ex-controls">
          <button aria-pressed={useCore} onClick={() => choosePeak("")}>
            Built-up core · {core.reference.name}
          </button>
          <button aria-pressed={!useCore} onClick={() => choosePeak(city)}>
            Highest peak · Hotspot 1
          </button>
        </div>
      )}
      <Viewer
        key={city + b.reference.name}
        data={b}
        mix={mix}
        image={useCore ? core.rgb : "/api" + url + "&image=true"}
      />
      <div className="live-tools">
        <div>
          <strong>Live 3D preview</strong> · {b.treeNodes?.length ?? 0} mapped
          trees · {b.crowns?.length ?? 0} estimated crowns · bright green shows
          proposed planting
        </div>
        {onPreview && (
          <button
            onClick={() => onPreview(Object.values(mix).some((v) => v > 0))}
          >
            {Object.values(mix).some((v) => v > 0)
              ? "Show baseline"
              : "Restore proposal"}
          </button>
        )}
      </div>
      <div className="live-sliders">
        {(!allocation || onMix) &&
          interventions.map((i) => (
            <label key={i.key}>
              {i.label} · {sliders[i.key] ?? 0}%
              <input
                type="range"
                aria-label={"Preview " + i.label}
                min="0"
                max={Math.min(
                  i.max,
                  100 -
                    interventions
                      .filter((v) => v.group === i.group && v.key !== i.key)
                      .reduce((n, v) => n + (sliders[v.key] ?? 0), 0),
                )}
                value={sliders[i.key] ?? 0}
                onChange={(e) =>
                  (onMix ?? setDraft)({
                    ...sliders,
                    [i.key]: Number(e.target.value),
                  })
                }
              />
            </label>
          ))}
      </div>
      <div className="block-stats">
        <div>
          <b>01 · Built environment</b>
          <p>
            {heights} modelled heights (2023) · {prior} earlier estimates
            (2020–22) · {extra} additional height records ·{" "}
            {b.buildings.length - heights - prior - extra} footprints drawn at
            an assumed 4 m. Mapped water outlines may include dry riverbeds.
            Additional heights use matched OSM tags or 2016–23 satellite
            estimates. Tree points come from OSM and estimated crown peaks from
            Meta/WRI CHMv2. These are not surveyed inventories. Poly Haven
            textures, lamps, façades, roof fixtures, road markings, widths and
            proposed placements are illustrative.
          </p>
        </div>
        <div>
          <b>02 · Soil texture</b>
          <p>
            {b.soil.some(Boolean)
              ? b.soil
                  .map(
                    (v, i) =>
                      [0, 10, 30, 60, 100, 200][i] +
                      " cm · " +
                      soilNames[v ?? 0],
                  )
                  .join(" / ")
              : "No soil classification at this pixel."}
          </p>
        </div>
        <div>
          <b>03 · Groundwater context</b>
          <p>
            {b.well
              ? b.well.depth.toFixed(2) +
                " m below ground at a monitoring location " +
                b.well.km +
                " km away · " +
                b.well.date +
                ". Site depth unknown."
              : "No qualifying monitoring location within 25 km. Site depth unknown."}
          </p>
        </div>
      </div>
      <p>
        Layer spacing and thickness are diagrammatic. Grey indicates missing
        subsurface data. Proposed changes do not predict recharge or
        temperature.
      </p>
      <details>
        <summary>Block sources and limitations</summary>
        <p>
          <a href="https://sites.research.google/gr/open-buildings/">
            Google Open Buildings v3
          </a>{" "}
          · confidence ≥ 0.70 ·{" "}
          <a href="https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1">
            2023 height model
          </a>{" "}
          · <a href="https://openfreemap.org/">OpenFreeMap</a> ©{" "}
          <a href="https://www.openstreetmap.org/copyright">
            OpenStreetMap contributors
          </a>{" "}
          ·{" "}
          <a href="https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED">
            Copernicus Sentinel-2
          </a>{" "}
          2024–25 composite.
        </p>
        <p>
          <a href="https://developers.google.com/earth-engine/datasets/catalog/OpenLandMap_SOL_SOL_TEXTURE-CLASS_USDA-TT_M_v02">
            OpenLandMap texture model
          </a>{" "}
          · 250 m sample ·{" "}
          <a href="https://huggingface.co/datasets/therajasekhar/india-public-groundwater-levels">
            CGWB-derived well records
          </a>{" "}
          · nearest coordinate with a 2020–25 record, latest depth there. Layers
          differ in date and resolution. Sparse mapping can omit structures.
          Verify sites before construction.
        </p>
        <small>Landsat target · {b.reference.product}</small>
      </details>
    </article>
  );
};
