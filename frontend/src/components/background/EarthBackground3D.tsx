import React, { useEffect, useRef } from "react";
import earthTextureUrl from "../../assets/earth-blue-marble.png";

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
uniform sampler2D u_tex;
uniform float u_hasTex;

const float PI = 3.14159265359;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

void main() {
  float minDim = min(u_res.x, u_res.y);
  // Position Earth subtly to the right-center of the command center
  vec2 center = vec2(u_res.x * 0.63, u_res.y * 0.52);
  float radius = minDim * 0.44;
  vec2 p = (gl_FragCoord.xy - vec2(center.x, u_res.y - center.y)) / radius;
  float r2 = dot(p, p);

  // Subtle starfield background
  vec2 starGrid = floor(gl_FragCoord.xy * 0.35);
  float s = hash(starGrid);
  vec3 bg = vec3(0.0196, 0.0275, 0.0392); // #05070A
  if (s > 0.9965 && r2 > 1.02) {
    float twinkle = 0.5 + 0.5 * sin(u_time * 1.5 + s * 60.0);
    bg += vec3(0.55, 0.65, 0.85) * twinkle * 0.65;
  }

  // Outer atmospheric Rayleigh glow
  if (r2 >= 1.0) {
    float dist = sqrt(r2) - 1.0;
    float glow = exp(-dist * 10.0) * 0.48;
    vec3 atmo = vec3(0.24, 0.56, 0.98) * glow;
    gl_FragColor = vec4(bg + atmo, 1.0);
    return;
  }

  float z = sqrt(max(0.0, 1.0 - r2));
  vec3 n = normalize(vec3(p.x, p.y, z));

  // Axial tilt ~22 deg toward viewer so India/Eurasia is framed cleanly
  float tilt = 0.35;
  float ct = cos(tilt);
  float st = sin(tilt);
  vec3 nt = vec3(n.x, n.y * ct - n.z * st, n.y * st + n.z * ct);

  // Spherical coordinates -> equirectangular UV
  float lon = atan(nt.x, nt.z) + u_rot;
  float lat = asin(clamp(nt.y, -1.0, 1.0));
  float u = fract(lon / (2.0 * PI) + 0.5);
  float v = 0.5 - lat / PI;

  vec3 texCol = vec3(0.06, 0.16, 0.28);
  if (u_hasTex > 0.5) {
    texCol = texture2D(u_tex, vec2(u, v)).rgb;
  }

  // Sunlight direction from upper-left
  vec3 sunDir = normalize(vec3(-0.55, 0.42, 0.72));
  float diff = max(0.0, dot(n, sunDir));
  float dayLight = smoothstep(-0.15, 0.35, dot(n, sunDir));

  // Specular ocean reflection
  vec3 viewDir = vec3(0.0, 0.0, 1.0);
  vec3 halfDir = normalize(sunDir + viewDir);
  float spec = pow(max(dot(n, halfDir), 0.0), 36.0) * 0.24 * dayLight;

  // Atmospheric Fresnel rim (blue orbital halo)
  float fresnel = pow(1.0 - max(n.z, 0.0), 3.2);
  vec3 rimCol = vec3(0.28, 0.62, 1.0) * fresnel * (0.45 + 0.55 * diff);

  // Subtle night-side ambient + warm city-light tint on land
  vec3 nightAmbient = texCol * 0.16;
  vec3 litColor = texCol * (0.25 + 0.95 * diff) + vec3(spec) + rimCol;
  vec3 finalCol = mix(nightAmbient + rimCol * 0.5, litColor, dayLight);

  gl_FragColor = vec4(finalCol, 0.92);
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
    const uTex = gl.getUniformLocation(prog, "u_tex");
    const uHasTex = gl.getUniformLocation(prog, "u_hasTex");

    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texImage2D(
      gl.TEXTURE_2D,
      0,
      gl.RGBA,
      1,
      1,
      0,
      gl.RGBA,
      gl.UNSIGNED_BYTE,
      new Uint8Array([15, 42, 74, 255]),
    );

    let hasTex = 0.0;
    const img = new Image();
    img.onload = () => {
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, 0);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      hasTex = 1.0;
    };
    img.src = earthTextureUrl;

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
      gl.uniform2f(uRes, canvas.width, canvas.height);
      gl.uniform1f(uRot, rot);
      gl.uniform1f(uTime, t);
      gl.uniform1i(uTex, 0);
      gl.uniform1f(uHasTex, hasTex);
      gl.drawArrays(gl.TRIANGLES, 0, 6);

      if (!prefersReducedMotion) {
        rot += 0.0018;
        t += 0.016;
        animId = window.requestAnimationFrame(render);
      }
    };
    render();

    return () => {
      window.removeEventListener("resize", resize);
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
