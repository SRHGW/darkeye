
import home from "./home.js";

const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "X-Robots-Tag": "index, follow",
  "Content-Security-Policy":
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
};

function errorPage(status, title, message) {
  return new Response(
    `<!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>${status} — DarkEye</title>
      <style>
        body {
          margin:0;
          background:#eaf5fa;
          color:#14284f;
          font-family:Arial,sans-serif;
          display:grid;
          place-items:center;
          min-height:100vh
        }

        main {
          text-align:center;
          padding:30px
        }

        h1 {
          font-size:64px;
          margin:0;
          color:#20a9b7
        }

        p {
          font-size:17px
        }

        a {
          color:#20a9b7
        }
      </style>
    </head>
    <body>
      <main>
        <h1>${status}</h1>
        <h2>${title}</h2>
        <p>${message}</p>
        <a href="/">Return to DarkEye</a>
      </main>
    </body>
    </html>`,
    {
      status,
      headers: { "Content-Type": "text/html; charset=UTF-8" },
    }
  );
}

function secure(response) {
  const headers = new Headers(response.headers);

  for (const [key, value] of Object.entries(SECURITY_HEADERS)) {
    headers.set(key, value);
  }

  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

export default {
  async fetch(request, env, ctx) {
    try {
      const url = new URL(request.url);
      const path = url.pathname.replace(/\/+$/, "") || "/";

      if (request.method !== "GET" && request.method !== "HEAD") {
        return secure(errorPage(405, "Method Not Allowed", "This request method is not supported."));
      }

      if (path === "/") {
        return secure(await home(request, env, ctx));
      }

      return secure(errorPage(404, "Page Not Found", "The requested page does not exist."));
    } catch (error) {
      console.error("DarkEye Worker error:", error);

      return secure(
        errorPage(500, "Internal Server Error", "DarkEye encountered an unexpected error.")
      );
    }
  },
};