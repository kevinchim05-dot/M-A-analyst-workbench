// Placeholder home page for Phase 0. The deal tracker, deal pages and the
// valuation workbench replace this in Phase 3.

const SECTORS = [
  "TMT (Technology, Media, Telecom)",
  "Energy, Power & Infrastructure",
  "Financial Services & Fintech",
  "Healthcare & Life Sciences",
  "Industrials, Manufacturing & Defense",
  "Consumer & Retail",
];

const MODELS = [
  "DCF",
  "Trading comps",
  "Precedent transactions",
  "LBO",
  "Accretion / dilution",
  "Football field",
];

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-10 px-4 py-16 sm:px-8">
      <header className="flex flex-col gap-3">
        <p className="text-sm font-medium uppercase tracking-wide text-zinc-500">In development</p>
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">M&amp;A Analyst Workbench</h1>
        <p className="text-lg text-zinc-600 dark:text-zinc-400">
          AI-assisted M&amp;A deal tracking and valuation. Pick a real deal, value it with
          Python models, read the AI memo and download the Excel.
        </p>
      </header>

      <section className="grid gap-8 sm:grid-cols-2">
        <div>
          <h2 className="mb-3 font-semibold">Sectors covered</h2>
          <ul className="space-y-1 text-zinc-600 dark:text-zinc-400">
            {SECTORS.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </div>
        <div>
          <h2 className="mb-3 font-semibold">Valuation models</h2>
          <ul className="space-y-1 text-zinc-600 dark:text-zinc-400">
            {MODELS.map((m) => (
              <li key={m}>{m}</li>
            ))}
          </ul>
        </div>
      </section>

      <footer className="mt-auto flex flex-col gap-2 border-t border-zinc-200 pt-6 text-sm text-zinc-500 dark:border-zinc-800">
        <a
          className="underline underline-offset-4 hover:text-zinc-900 dark:hover:text-zinc-100"
          href="https://github.com/kevinchim05-dot/M-A-analyst-workbench"
        >
          Source code on GitHub (MIT)
        </a>
        <p>Educational project. Not investment advice.</p>
      </footer>
    </main>
  );
}
