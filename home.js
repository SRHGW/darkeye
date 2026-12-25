export default async function home(request, env, ctx) {
  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#14284f">
  <meta name="description" content="DarkEye — Search and discover onion services.">
  <title>DarkEye — Onion Intelligence Search</title>
  <style>
    :root {
      --navy: #14284f;
      --navy2: #0d1c3b;
      --teal: #20a9b7;
      --pale: #eaf5fa;
      --white: #ffffff;
      --text: #263b5c;
      --muted: #71819a;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      min-height: 100vh;
      background: var(--pale);
      color: var(--text);
      font-family: Arial, Helvetica, sans-serif;
    }

    header {
      height: 76px;
      background: var(--navy);
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 7%;
      box-shadow: 0 3px 14px #0d1c3b20;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
      color: white;
      text-decoration: none;
      font-size: 23px;
      font-weight: 800;
      letter-spacing: .3px;
    }

    .logo {
      width: 39px;
      height: 39px;
      border-radius: 11px;
      background: var(--teal);
      display: grid;
      place-items: center;
      color: white;
      font-size: 22px;
      font-weight: 900;
    }

    nav { display: flex; gap: 27px; }

    nav a {
      color: #dce8f7;
      text-decoration: none;
      font-size: 14px;
      transition: color .2s;
    }

    nav a:hover { color: var(--teal); }

    main {
      max-width: 1050px;
      margin: auto;
      padding: 95px 24px 70px;
      text-align: center;
    }

    .eyebrow {
      display: inline-block;
      color: #168d9b;
      background: #d5f0f2;
      border: 1px solid #b9e5e9;
      padding: 8px 15px;
      border-radius: 30px;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 1.2px;
      text-transform: uppercase;
    }

    h1 {
      color: var(--navy);
      font-size: clamp(42px, 7vw, 68px);
      margin: 24px 0 12px;
      letter-spacing: -2px;
    }

    h1 span { color: var(--teal); }

    .subtitle {
      max-width: 610px;
      margin: 0 auto;
      color: var(--muted);
      font-size: 17px;
      line-height: 1.7;
    }

    .search-box {
      display: flex;
      max-width: 680px;
      margin: 42px auto 16px;
      padding: 7px;
      background: white;
      border: 1px solid #d5e4ed;
      border-radius: 13px;
      box-shadow: 0 12px 35px #14284f12;
    }

    .search-box input {
      flex: 1;
      min-width: 0;
      border: 0;
      outline: 0;
      padding: 14px 16px;
      color: var(--navy);
      font-size: 15px;
      background: transparent;
    }

    .search-box button {
      border: 0;
      border-radius: 9px;
      padding: 0 27px;
      background: var(--teal);
      color: white;
      font-weight: 700;
      cursor: pointer;
      transition: background .2s;
    }

    .search-box button:hover { background: #168e9b; }

    .hint {
      color: #8998aa;
      font-size: 12px;
    }

    .features {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 18px;
      margin-top: 85px;
      text-align: left;
    }

    .feature {
      background: white;
      border: 1px solid #dce9f0;
      border-radius: 13px;
      padding: 25px;
      box-shadow: 0 5px 20px #14284f08;
    }

    .feature-icon {
      width: 42px;
      height: 42px;
      display: grid;
      place-items: center;
      border-radius: 11px;
      background: #e0f5f6;
      color: #168e9b;
      font-size: 20px;
      margin-bottom: 17px;
    }

    .feature h3 {
      color: var(--navy);
      margin: 0 0 9px;
      font-size: 16px;
    }

    .feature p {
      color: var(--muted);
      font-size: 13px;
      line-height: 1.7;
      margin: 0;
    }

    footer {
      background: var(--navy2);
      color: #aabbd2;
      padding: 25px 7%;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 15px;
      font-size: 12px;
    }

    footer a {
      color: #63d1d8;
      text-decoration: none;
    }

    @media (max-width: 650px) {
      header { padding: 0 20px; }
      nav { gap: 13px; }
      nav a { font-size: 12px; }
      main { padding-top: 65px; }
      .features { grid-template-columns: 1fr; margin-top: 55px; }
      .search-box button { padding: 0 15px; }
      footer { flex-direction: column; text-align: center; }
    }

    @media (max-width: 390px) {
      nav a:last-child { display: none; }
    }
  </style>
</head>
<body>
  <header>
    <a class="brand" href="/">
      <span class="logo">D</span>
      <span>DarkEye</span>
    </a>
    <nav>
      <a href="/">Home</a>
      <a href="/about">About</a>
      <a href="/submit">Submit a site</a>
    </nav>
  </header>

  <main>
    <span class="eyebrow">CFRM Intelligence Project</span>

    <h1>See beyond the <span>surface.</span></h1>

    <p class="subtitle">
      Discover and explore onion services through an independent search
      index built to organize publicly accessible information.
    </p>

    <form class="search-box" action="/search" method="GET">
      <input
        type="search"
        name="q"
        placeholder="Search onion services..."
        aria-label="Search onion services"
        required
      >
      <button type="submit">Search</button>
    </form>

    <p class="hint">Search indexed onion services and publicly available information.</p>

    <section class="features">
      <article class="feature">
        <div class="feature-icon">⌕</div>
        <h3>Search</h3>
        <p>Find indexed onion services using a simple and organized search interface.</p>
      </article>

      <article class="feature">
        <div class="feature-icon">◎</div>
        <h3>Explore</h3>
        <p>Discover site information, descriptions and available indexed content.</p>
      </article>

      <article class="feature">
        <div class="feature-icon">↗</div>
        <h3>Contribute</h3>
        <p>Submit a publicly accessible onion address for review and possible indexing.</p>
      </article>
    </section>
  </main>

  <footer>
    <span>© 2026 DarkEye · CFRM Campus Intelligence</span>
    <span>Developed by <a href="https://cfrmcampus.pages.dev/">CFRM</a></span>
  </footer>
</body>
</html>`;

  return new Response(html, {
    headers: {
      "Content-Type": "text/html; charset=UTF-8"
    }
  });
}