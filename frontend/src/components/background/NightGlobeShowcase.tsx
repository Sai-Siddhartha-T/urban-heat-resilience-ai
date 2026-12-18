import React from "react";
import earthNightIndiaUrl from "../../assets/earth-night-india.jpg";

export const NightGlobeShowcase: React.FC<{ city?: string }> = ({ city = "India" }) => {
  return (
    <div
      data-testid="night-globe-hero"
      style={{
        position: "relative",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 24,
        flexWrap: "wrap",
        padding: "22px 26px",
        marginBottom: 18,
        borderRadius: 16,
        overflow: "hidden",
        background:
          "radial-gradient(circle at 78% 50%, rgba(28, 92, 200, 0.28), rgba(5, 8, 15, 0.94) 60%)",
        border: "1px solid rgba(112, 162, 255, 0.24)",
        boxShadow:
          "0 24px 60px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.08)",
      }}
    >
      <div style={{ maxWidth: 480, zIndex: 2 }}>
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            fontSize: 11,
            fontWeight: 700,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "#7CC4FA",
            padding: "4px 10px",
            borderRadius: 999,
            background: "rgba(56, 140, 255, 0.14)",
            border: "1px solid rgba(124, 196, 250, 0.32)",
            marginBottom: 12,
          }}
        >
          <span
            style={{
              width: 7,
              height: 7,
              borderRadius: "50%",
              background: "#F7C948",
              boxShadow: "0 0 10px #F7C948",
            }}
          />
          Orbital Thermal Intelligence · {city}
        </div>
        <h2
          style={{
            margin: 0,
            fontSize: "clamp(1.35rem, 2.2vw, 1.95rem)",
            lineHeight: 1.2,
            fontWeight: 700,
            color: "#F0F6FC",
            letterSpacing: "-0.02em",
          }}
        >
          See the heat. Understand the cause. Cool the city.
        </h2>
        <p
          style={{
            margin: "10px 0 0",
            fontSize: 13.5,
            lineHeight: 1.55,
            color: "rgba(218, 228, 242, 0.78)",
          }}
        >
          Real Landsat 8/9 thermal imagery, verified municipal ward boundaries,
          and ML/DL decision intelligence across India&apos;s major urban centres.
        </p>
      </div>

      {/* Rotating 3D Night-Lights Earth Visual */}
      <div
        style={{
          position: "relative",
          width: 230,
          height: 230,
          flexShrink: 0,
          margin: "0 auto",
          display: "grid",
          placeItems: "center",
        }}
      >
        {/* Outer rotating orbital ring */}
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            inset: -8,
            borderRadius: "50%",
            border: "1px dashed rgba(124, 196, 250, 0.38)",
            animation: "hw-orbit-spin 28s linear infinite",
          }}
        />
        {/* Inner tilted glowing halo */}
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            inset: 6,
            borderRadius: "50%",
            boxShadow:
              "0 0 42px rgba(48, 132, 255, 0.45), 0 0 90px rgba(48, 132, 255, 0.22)",
          }}
        />
        {/* Crisp watermark-free India at night Earth sphere */}
        <img
          src={earthNightIndiaUrl}
          alt="Earth at night centered on India and South Asia showing glowing city lights"
          style={{
            width: 212,
            height: 212,
            objectFit: "cover",
            borderRadius: "50%",
            border: "1px solid rgba(124, 196, 250, 0.35)",
            boxShadow: "inset -18px -18px 40px rgba(0,0,0,0.65)",
            animation: "hw-globe-float 7s ease-in-out infinite",
            zIndex: 1,
          }}
        />
      </div>
    </div>
  );
};
