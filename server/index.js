const path = require("path");
const fs = require("fs");
const express = require("express");
const { createProxyMiddleware } = require("http-proxy-middleware");

const app = express();
const PORT = Number(process.env.PORT || 3000);
const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";
const DIST_DIR = path.resolve(__dirname, "..", "frontend", "dist");

// Security headers
app.use((_req, res, next) => {
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("X-Frame-Options", "SAMEORIGIN");
  res.setHeader("Referrer-Policy", "strict-origin-when-cross-origin");
  next();
});

// Lightweight request logging
app.use((req, res, next) => {
  const start = Date.now();
  res.on("finish", () => {
    const ms = Date.now() - start;
    console.log(`${req.method} ${req.originalUrl} ${res.statusCode} ${ms}ms`);
  });
  next();
});

// Gateway health check
app.get("/health", (_req, res) => {
  res.json({
    status: "ok",
    gateway: "express",
    backend: BACKEND_URL,
    frontendBuilt: fs.existsSync(path.join(DIST_DIR, "index.html")),
  });
});

// Proxy /api/* to the FastAPI ML/geospatial backend (preserving /api prefix)
app.use(
  createProxyMiddleware({
    pathFilter: "/api",
    target: BACKEND_URL,
    changeOrigin: true,
    on: {
      error: (_err, _req, res) => {
        if (!res.headersSent) {
          res.status(502).json({
            error: "Backend API unavailable",
            backend: BACKEND_URL,
          });
        }
      },
    },
  })
);

// Serve built React frontend
if (fs.existsSync(DIST_DIR)) {
  app.use(express.static(DIST_DIR));
  app.get("*", (_req, res) => {
    res.sendFile(path.join(DIST_DIR, "index.html"));
  });
} else {
  app.get("*", (_req, res) => {
    res.status(503).send(
      "Frontend build not found. Run `npm --prefix frontend run build` first."
    );
  });
}

app.listen(PORT, () => {
  console.log(
    `Express gateway listening on http://127.0.0.1:${PORT} -> FastAPI ${BACKEND_URL}`
  );
});
