import React, { useEffect, useRef } from "react";
import earthTextureUrl from "../../assets/earth-blue-marble.png";
import nightTextureUrl from "../../assets/earth-night-lights.jpg";

const VERT_SRC = `
attribute vec2 a_pos;
varying vec2 v_uv;
void main() {
  v_uv = a_pos;
  gl_Position = vec4(a_pos, 0.0, 1.0);
}
`;

const FRAG_SRC = `
precision highp float;
varying vec2 v_uv;
uniform vec2 u_res;
uniform float u_rot;
uniform float u_time;
uniform vec2 u_pointer;
uniform sampler2D u_tex;
uniform float u_hasTex;
uniform sampler2D u_nightTex;
uniform float u_hasNightTex;

const float PI = 3.14159265359;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

void main() {
  float minDim = min(u_res.x, u_res.y);
  // Subtle pointer parallax for cinematic 3D depth
  vec2 parallax = (u_pointer - 0.5) * 0.025;
  vec2 center = vec2(u_res.x * (0.62 + parallax.x), u_res.y * (0.50 + parallax.y));
  float radius = minDim * 0.455;
  vec2 p = (gl_FragCoord.xy - vec2(center.x, u_res.y - center.y)) / radius;
  float r2 = dot(p, p);

  // Deep-space starfield background with gentle twinkling
  vec2 starGrid = floor(gl_FragCoord.xy * 0.32);
  float s = hash(starGrid);
  vec3 bg = vec3(0.0118, 0.0157, 0.0275);
  if (s > 0.9960 && r2 > 1.03) {
    float twinkle = 0.45 + 0.55 * sin(u_time * 1.4 + s * 62.0);
    vec3 starCol = mix(vec3(0.60, 0.72, 1.0), vec3(1.0, 0.90, 0.75), hash(starGrid + 13.7));
    bg += starCol * twinkle * 0.75;
  }

  // Outer atmospheric Rayleigh halo (vivid sapphire limb glow)
  if (r2 >= 1.0) {
    float dist = sqrt(r2) - 1.0;
    float innerGlow = exp(-dist * 14.0) * 0.85;
    float outerGlow = exp(-dist * 4.5) * 0.24;
    float leftBias = smoothstep(0.6, -0.8, p.x);
    vec3 atmo = mix(vec3(0.10, 0.38, 0.92), vec3(0.32, 0.72, 1.0), leftBias) * (innerGlow * (0.45 + 0.55 * leftBias) + outerGlow);
    gl_FragColor = vec4(bg + atmo, 1.0);
    return;
  }

  float z = sqrt(max(0.0, 1.0 - r2));
  vec3 n = normalize(vec3(p.x, p.y, z));

  // Axial tilt + subtle interactive pitch toward India/South Asia
  float tilt = 0.32 + (u_pointer.y - 0.5) * 0.08;
  float ct = cos(tilt);
  float st = sin(tilt);
  vec3 nt = vec3(n.x, n.y * ct - n.z * st, n.y * st + n.z * ct);

  // Spherical coordinates -> equirectangular UV
  float lon = atan(nt.x, nt.z) + u_rot;
  float lat = asin(clamp(nt.y, -1.0, 1.0));
  float u = fract(lon / (2.0 * PI) + 0.5);
  float v = 0.5 - lat / PI;

  vec3 dayTex = vec3(0.06, 0.16, 0.28);
  if (u_hasTex > 0.5) {
    dayTex = texture2D(u_tex, vec2(u, v)).rgb;
  }
  vec3 nightTex = dayTex * 0.15;
  if (u_hasNightTex > 0.5) {
    nightTex = texture2D(u_nightTex, vec2(u, v)).rgb;
  }

  // Dramatic sunlit crescent from the left (matches night-earth reference aesthetic)
  vec3 sunDir = normalize(vec3(-0.78, 0.28, 0.56));
  float ndotl = dot(n, sunDir);
  float diff = max(0.0, ndotl);
  float dayMix = smoothstep(-0.18, 0.36, ndotl);

  // Specular ocean glint on the sunlit crescent
  vec3 viewDir = vec3(0.0, 0.0, 1.0);
  vec3 halfDir = normalize(sunDir + viewDir);
  float spec = pow(max(dot(n, halfDir), 0.0), 42.0) * 0.28 * dayMix;

  // Crisp luminous sapphire Fresnel rim
  float fresnel = pow(1.0 - max(n.z, 0.0), 3.0);
  vec3 rimCol = vec3(0.28, 0.68, 1.0) * fresnel * (0.35 + 1.05 * diff);

  // Golden-amber city lights amplified cleanly on the night hemisphere
  float lum = dot(nightTex, vec3(0.299, 0.587, 0.114));
  vec3 cityGlow = nightTex * (1.85 + smoothstep(0.12, 0.55, lum) * 2.45);
  vec3 nightSide = cityGlow * (1.0 - 0.35 * dayMix) + vec3(0.015, 0.035, 0.075);

  vec3 daySide = dayTex * (0.28 + 0.92 * diff) + vec3(spec);
  vec3 finalCol = mix(nightSide, daySide, dayMix * 0.58) + rimCol;

  // Subtle warm atmospheric terminator tint
  float terminator = exp(-pow(ndotl * 4.5, 2.0)) * 0.14;
  finalCol += vec3(0.18, 0.42, 0.85) * terminator;

  gl_FragColor = vec4(finalCol, 0.95);
}
`;

export const EarthBackground3D: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

    const gl = canvas.getContext("webgl", { alpha: true, antialias: true });
    if (!gl) return;

    const compile = (type: number, src: string) => {
      const sh = gl.createShader(type);
      if (!sh) return null;
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
        gl.deleteShader(sh);
        return null;
      }
      return sh;
    };

    const vs = compile(gl.VERTEX_SHADER, VERT_SRC);
    const fs = compile(gl.FRAGMENT_SHADER, FRAG_SRC);
    if (!vs || !fs) return;

    const prog = gl.createProgram();
    if (!prog) return;
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return;
    gl.useProgram(prog);

    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(
      gl.ARRAY_BUFFER,
      new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]),
      gl.STATIC_DRAW,
    );
    const aPos = gl.getAttribLocation(prog, "a_pos");
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

    const uRes = gl.getUniformLocation(prog, "u_res");
    const uRot = gl.getUniformLocation(prog, "u_rot");
    const uTime = gl.getUniformLocation(prog, "u_time");
    const uPointer = gl.getUniformLocation(prog, "u_pointer");
    const uTex = gl.getUniformLocation(prog, "u_tex");
    const uHasTex = gl.getUniformLocation(prog, "u_hasTex");
    const uNightTex = gl.getUniformLocation(prog, "u_nightTex");
    const uHasNightTex = gl.getUniformLocation(prog, "u_hasNightTex");

    const makeTexture = (unit: number, fallback: number[]) => {
      gl.activeTexture(gl.TEXTURE0 + unit);
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(fallback));
      return t;
    };

    const tex = makeTexture(0, [15, 42, 74, 255]);
    const nightTex = makeTexture(1, [5, 10, 22, 255]);

    let hasTex = 0.0;
    const img = new Image();
    img.onload = () => {
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, 0);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      hasTex = 1.0;
    };
    img.src = earthTextureUrl;

    let hasNightTex = 0.0;
    const nightImg = new Image();
    nightImg.onload = () => {
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, nightTex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, 0);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, nightImg);
      hasNightTex = 1.0;
    };
    nightImg.src = nightTextureUrl;

    let pointerX = 0.5;
    let pointerY = 0.5;
    let targetX = 0.5;
    let targetY = 0.5;
    const onPointerMove = (e: PointerEvent) => {
      targetX = e.clientX / Math.max(window.innerWidth, 1);
      targetY = e.clientY / Math.max(window.innerHeight, 1);
    };
    window.addEventListener("pointermove", onPointerMove, { passive: true });

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = window.innerWidth;
      const h = window.innerHeight;
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      gl.viewport(0, 0, canvas.width, canvas.height);
    };
    resize();
    window.addEventListener("resize", resize);

    let animId = 0;
    // Start centered near India (~78 deg E)
    let rot = -1.36;
    let t = 0;

    const render = () => {
      pointerX += (targetX - pointerX) * 0.04;
      pointerY += (targetY - pointerY) * 0.04;
      gl.uniform2f(uRes, canvas.width, canvas.height);
      gl.uniform1f(uRot, rot);
      gl.uniform1f(uTime, t);
      gl.uniform2f(uPointer, pointerX, pointerY);
      gl.uniform1i(uTex, 0);
      gl.uniform1f(uHasTex, hasTex);
      gl.uniform1i(uNightTex, 1);
      gl.uniform1f(uHasNightTex, hasNightTex);
      gl.drawArrays(gl.TRIANGLES, 0, 6);

      if (!prefersReducedMotion) {
        rot += 0.0014;
        t += 0.016;
        animId = window.requestAnimationFrame(render);
      }
    };
    render();

    return () => {
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onPointerMove);
      if (animId) window.cancelAnimationFrame(animId);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      data-testid="earth-background-3d"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 0,
        pointerEvents: "none",
        opacity: 0.72,
      }}
    />
  );
};
