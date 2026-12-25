function escapeHtml(value = "") {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[char]);
}

function page(title, content) {
  return new Response(`<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#14284f">
<title>${escapeHtml(title)} — DarkEye</title>
<style>
:root{--navy:#14284f;--navy2:#0d1c3b;--teal:#20a9b7;--pale:#eaf5fa;--muted:#71819a}
*{box-sizing:border-box}
body{margin:0;background:var(--pale);color:#263b5c;font-family:Arial,Helvetica,sans-serif}
header{height:76px;background:var(--navy);display:flex;align-items:center;padding:0 7%;box-shadow:0 3px 14px #0d1c3b20}
.brand{display:flex;align-items:center;gap:12px;color:white;text-decoration:none;font-size:23px;font-weight:800}
.logo{width:39px;height:39px;border-radius:11px;background:var(--teal);display:grid;place-items:center;color:white}
main{max-width:900px;margin:45px auto;padding:0 22px 70px}
h1{color:var(--navy);font-size:30px}
.search{display:flex;gap:8px;background:white;padding:7px;border:1px solid #d5e4ed;border-radius:12px}
input{flex:1;min-width:0;border:0;outline:0;padding:13px;font-size:15px}
button{border:0;border-radius:8px;padding:0 22px;background:var(--teal);color:white;font-weight:700;cursor:pointer}
.meta{color:var(--muted);font-size:13px;margin:22px 0}
.result{background:white;border:1px solid #dce9f0;border-radius:12px;padding:20px;margin:13px 0}
.result h2{font-size:18px;margin:0 0 8px;color:var(--navy)}
.result h2 a{color:inherit;text-decoration:none}
.url{color:#168e9b;font-size:12px;overflow-wrap:anywhere}
.description{font-size:14px;line-height:1.6;color:#52647d}
.empty{background:white;border:1px solid #dce9f0;border-radius:12px;padding:25px;color:var(--muted)}
footer{text-align:center;color:var(--muted);font-size:12px;padding:25px}
@media(max-width:600px){header{padding:0 20px}main{margin-top:30px}.search{flex-direction:column}.search button{padding:13px}}
</style>
</head>
<body>
<header><a class="brand" href="/"><span class="logo">D</span><span>DarkEye</span></a></header>
<main>
<h1>Search DarkEye</h1>
<form class="search" action="/search" method="GET">
<input type="search" name="q" value="${escapeHtml(content.query || "")}" placeholder="Search indexed pages..." aria-label="Search indexed pages" required>
<button type="submit">Search</button>
</form>
${content.body}
</main>
<footer>© 2026 DarkEye · CFRM Campus Intelligence</footer>
</body>
</html>`, {
    status: 200,
    headers: {
      "Content-Type": "text/html; charset=UTF-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "no-referrer",
      "X-Frame-Options": "DENY"
    }
  });
}

function decodeValue(value) {
  if (value && typeof value === "object" && "value" in value) {
    return value.value;
  }
  return value;
}

export default async function handleSearch(request, env) {
  const url = new URL(request.url);
  const query = (url.searchParams.get("q") || "").trim().slice(0, 120);

  if (!query) {
    return page("Search", {
      query: "",
      body: '<p class="meta">Enter a search term to explore indexed pages.</p>'
    });
  }

  const databaseUrl = env.DARKEYE_TURSO_DATABASE_URL || env.TURSO_DATABASE_URL;
  const authToken = env.DARKEYE_TURSO_AUTH_TOKEN || env.TURSO_AUTH_TOKEN;

  if (!databaseUrl || !authToken) {
    console.error("[DarkEye] Missing Turso database configuration.");
    return page("Search unavailable", {
      query,
      body: '<div class="empty">Search is temporarily unavailable. Please try again later.</div>'
    });
  }

  try {
    const host = databaseUrl
      .replace(/^libsql:\/\//i, "https://")
      .replace(/^https?:\/\//i, "")
      .replace(/\/$/, "");
    const endpoint = `https://${host}/v2/pipeline`;

    const statement = {
      sql: `SELECT url, title, description, category
            FROM pages
            WHERE status = 'active'
              AND (
                instr(lower(coalesce(title, '')), lower(?)) > 0
                OR instr(lower(coalesce(description, '')), lower(?)) > 0
                OR instr(lower(coalesce(body_text, '')), lower(?)) > 0
                OR instr(lower(url), lower(?)) > 0
              )
            ORDER BY
              CASE WHEN instr(lower(coalesce(title, '')), lower(?)) > 0 THEN 0 ELSE 1 END,
              last_checked_at DESC
            LIMIT 30`,
      args: [query, query, query, query, query].map((value) => ({
        type: "text",
        value
      }))
    };

    const response = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${authToken}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        requests: [
          { type: "execute", stmt: statement },
          { type: "close" }
        ]
      })
    });

    if (!response.ok) {
      throw new Error(`Turso returned HTTP ${response.status}`);
    }

    const payload = await response.json();
    const result = payload.results?.[0]?.response?.result;
    if (!result || result.type === "error") {
      throw new Error(result?.error?.message || "Invalid Turso response");
    }

    const rows = (result.rows || []).map((row) => row.map(decodeValue));
    const resultsHtml = rows.length
      ? rows.map((row) => {
          const [pageUrl, title, description, category] = row;
          const safeUrl = escapeHtml(pageUrl || "");
          const safeTitle = escapeHtml(title || pageUrl || "Untitled page");
          const safeDescription = escapeHtml(description || "No description available.");
          const safeCategory = escapeHtml(category || "Uncategorized");
          return `<article class="result">
            <h2><a href="${safeUrl}" rel="nofollow noopener">${safeTitle}</a></h2>
            <div class="url">${safeUrl}</div>
            <p class="description">${safeDescription}</p>
            <div class="meta">${safeCategory}</div>
          </article>`;
        }).join("")
      : '<div class="empty">No indexed pages matched your search.</div>';

    return page("Search results", {
      query,
      body: `<p class="meta">${rows.length} result(s) found (maximum 30).</p>${resultsHtml}`
    });
  } catch (error) {
    console.error("[DarkEye] Search error:", error);
    return page("Search unavailable", {
      query,
      body: '<div class="empty">Search is temporarily unavailable. Please try again later.</div>'
    });
  }
}
