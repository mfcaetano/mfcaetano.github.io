#!/usr/bin/env node
/**
 * Small static server for the built site.
 *
 * Local preview:
 *   node scripts/serve.mjs --root dist --port 4321
 *
 * Sandbox (ports 80/443, same certificate as the previous service):
 *   node scripts/serve.mjs --root dist --host :: --port 80 --https-port 443 \
 *     --cert /home/mfcaetano/aprender-notas/certs/fullchain.pem \
 *     --key  /home/mfcaetano/aprender-notas/certs/key.pem
 */

import http from "node:http";
import https from "node:https";
import fs from "node:fs";
import path from "node:path";
import { createGzip } from "node:zlib";

const args = process.argv.slice(2);
const option = (name, fallback = "") => {
  const index = args.indexOf(`--${name}`);
  return index >= 0 && args[index + 1] ? args[index + 1] : fallback;
};

const root = path.resolve(option("root", "dist"));
const host = option("host", "0.0.0.0");
const port = Number(option("port", "4321"));
const httpsPort = Number(option("https-port", "0"));
const certPath = option("cert", "");
const keyPath = option("key", "");
const noRedirect = args.includes("--no-redirect");

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".xml": "application/xml; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
  ".bib": "application/x-bibtex; charset=utf-8",
  ".svg": "image/svg+xml",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".webp": "image/webp",
  ".avif": "image/avif",
  ".ico": "image/x-icon",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".pdf": "application/pdf",
  ".map": "application/json; charset=utf-8",
};

const securityHeaders = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Cross-Origin-Opener-Policy": "same-origin",
  "Content-Security-Policy":
    "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; " +
    "script-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; " +
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'",
};

function safePath(urlPath) {
  const decoded = decodeURIComponent(urlPath.split("?")[0].split("#")[0]);
  if (decoded.includes("\0")) return null;
  const candidate = path.resolve(root, `.${decoded}`);
  if (!candidate.startsWith(root + path.sep) && candidate !== root) return null;
  return candidate;
}

function resolveFile(urlPath) {
  if (urlPath === "/") return { file: path.join(root, "index.html"), redirect: false };
  const base = safePath(urlPath);
  if (!base) return { file: null, redirect: false };

  const ext = path.extname(base);
  if (ext) {
    return { file: base, redirect: false };
  }

  if (!urlPath.endsWith("/")) {
    const directory = base;
    if (fs.existsSync(directory) && fs.statSync(directory).isDirectory()) {
      return { file: null, redirect: true, location: `${urlPath}/` };
    }
  }

  const indexPath = path.join(base, "index.html");
  if (fs.existsSync(indexPath)) return { file: indexPath, redirect: false };

  const htmlPath = `${base}.html`;
  if (fs.existsSync(htmlPath)) return { file: htmlPath, redirect: false };

  return { file: null, redirect: false };
}

function cacheControl(file) {
  if (file.includes(`${path.sep}_astro${path.sep}`)) return "public, max-age=31536000, immutable";
  if (file.endsWith(".html")) return "no-cache";
  if (/\.(jpg|jpeg|png|webp|avif|svg|ico)$/i.test(file)) return "public, max-age=604800";
  return "public, max-age=3600";
}

function send(req, res, status, headers, body) {
  const output = { ...securityHeaders, ...headers };
  const type = output["Content-Type"] ?? "";
  const compressible =
    /^(text\/|application\/(json|xml|javascript|x-bibtex))/.test(type) || type === "image/svg+xml";
  const accept = String(req.headers["accept-encoding"] ?? "");

  if (body != null && req.method !== "HEAD" && compressible && body.length > 1024 && accept.includes("gzip")) {
    output["Content-Encoding"] = "gzip";
    output["Vary"] = "Accept-Encoding";
    res.writeHead(status, output);
    const gzip = createGzip({ level: 6 });
    gzip.pipe(res);
    gzip.end(body);
    return;
  }

  if (body != null) output["Content-Length"] = body.length;
  res.writeHead(status, output);
  if (req.method === "HEAD" || body == null) {
    res.end();
    return;
  }
  res.end(body);
}

function serve(req, res, secure) {
  if (req.method !== "GET" && req.method !== "HEAD") {
    send(req, res, 405, { "Content-Type": "text/plain; charset=utf-8", Allow: "GET, HEAD" }, "Method Not Allowed");
    return;
  }

  const urlPath = req.url || "/";
  const resolved = resolveFile(urlPath);

  if (resolved.redirect && resolved.location) {
    res.writeHead(308, { ...securityHeaders, Location: resolved.location });
    res.end();
    return;
  }

  let file = resolved.file;
  let status = 200;
  if (!file || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
    file = path.join(root, "404.html");
    status = 404;
  }

  if (!fs.existsSync(file)) {
    send(req, res, 404, { "Content-Type": "text/plain; charset=utf-8" }, "Not found");
    return;
  }

  const stat = fs.statSync(file);
  const etag = `W/"${stat.size.toString(16)}-${Math.floor(stat.mtimeMs).toString(16)}"`;
  if (req.headers["if-none-match"] === etag) {
    res.writeHead(304, { ...securityHeaders, ETag: etag });
    res.end();
    return;
  }

  const type = MIME[path.extname(file).toLowerCase()] ?? "application/octet-stream";
  const headers = {
    "Content-Type": type,
    "Cache-Control": cacheControl(file),
    ETag: etag,
    ...(secure
      ? { "Strict-Transport-Security": "max-age=31536000; includeSubDomains" }
      : {}),
  };
  const body = fs.readFileSync(file);
  send(req, res, status, headers, body, file);

  if (status === 404) {
    console.log(`404 ${req.method} ${urlPath}`);
  }
}

const httpServer = http.createServer((req, res) => {
  if (httpsPort > 0 && certPath && keyPath && !noRedirect) {
    const hostHeader = String(req.headers.host ?? "ia-sandbox").split(":")[0];
    res.writeHead(308, {
      Location: `https://${hostHeader}${req.url ?? "/"}`,
      "Cache-Control": "no-store",
    });
    res.end();
    return;
  }
  serve(req, res, false);
});

httpServer.listen(port, host, () => {
  console.log(`HTTP  http://${host === "::" ? "localhost" : host}:${port} serving ${root}`);
});

let httpsServer;
if (httpsPort > 0) {
  if (!certPath || !keyPath || !fs.existsSync(certPath) || !fs.existsSync(keyPath)) {
    console.error("HTTPS requested but --cert/--key are missing; HTTPS disabled.");
  } else {
    httpsServer = https.createServer(
      { cert: fs.readFileSync(certPath), key: fs.readFileSync(keyPath) },
      (req, res) => serve(req, res, true),
    );
    httpsServer.listen(httpsPort, host, () => {
      console.log(`HTTPS https://${host === "::" ? "localhost" : host}:${httpsPort} serving ${root}`);
    });
  }
}

const shutdown = () => {
  httpServer.close();
  httpsServer?.close();
  setTimeout(() => process.exit(0), 200);
};
process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
