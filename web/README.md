# Website

A Next.js site built as a fully static export (`npm run build` writes `out/`) and served from Cloudflare Pages. There is no server: deal data comes from JSON files produced by the weekly pipeline, and live valuations run in the browser through Pyodide.

```bash
npm install
npm run dev      # http://localhost:3000
npm run build    # static site in out/
```

This project uses Next.js 16. Read the guides bundled in `node_modules/next/dist/docs/` before relying on older Next.js knowledge (see `AGENTS.md`).
