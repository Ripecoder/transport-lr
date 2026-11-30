import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const distDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "dist");
const backendUrl = new URL(process.env.BACKEND_URL || "http://127.0.0.1:8000");
const port = Number(process.env.PORT || 5173);

const mimeTypes = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".ico": "image/x-icon",
  ".json": "application/json; charset=utf-8",
  ".woff2": "font/woff2",
};

function sendFile(filePath, req, res) {
  fs.readFile(filePath, (err, data) => {
    if (err) {
      res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Not found");
      return;
    }
    const type = mimeTypes[path.extname(filePath).toLowerCase()] || "application/octet-stream";
    res.writeHead(200, { "Content-Type": type, "Content-Length": data.length });
    res.end(req.method === "HEAD" ? undefined : data);
  });
}

function proxyApi(req, res) {
  const options = {
    hostname: backendUrl.hostname,
    port: backendUrl.port || 80,
    method: req.method,
    path: req.url,
    headers: { ...req.headers, host: backendUrl.host },
  };
  const upstream = http.request(options, (upstreamRes) => {
    const headers = { ...upstreamRes.headers };
    if (headers.location && headers.location.startsWith(backendUrl.origin)) {
      headers.location = headers.location.replace(backendUrl.origin, "");
    }
    delete headers["transfer-encoding"];
    res.writeHead(upstreamRes.statusCode || 502, headers);
    upstreamRes.pipe(res);
  });
  upstream.on("error", (error) => {
    res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ detail: `Backend unavailable: ${error.message}` }));
  });
  req.pipe(upstream);
}

const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, "http://localhost").pathname;
  if (pathname.startsWith("/api/") || pathname === "/api") {
    proxyApi(req, res);
    return;
  }

  const requested = path.resolve(distDir, "." + decodeURIComponent(pathname));
  if (requested !== distDir && !requested.startsWith(distDir + path.sep)) {
    res.writeHead(403);
    res.end("Forbidden");
    return;
  }
  fs.stat(requested, (err, stats) => {
    if (!err && stats.isFile()) {
      sendFile(requested, req, res);
    } else {
      sendFile(path.join(distDir, "index.html"), req, res);
    }
  });
});

server.listen(port, () => {
  console.log(`Serving transport-lr at http://localhost:${port} (API -> ${backendUrl.origin})`);
});
