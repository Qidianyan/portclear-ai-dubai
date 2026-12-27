import { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  ArrowUpRight,
  ChevronRight,
  Download,
  FileText,
  Play,
  Printer,
  Upload,
  ScanLine,
  Layers,
  ShieldCheck,
  Leaf,
  BookOpen,
  SlidersHorizontal,
  X,
  RotateCw,
  Check,
} from "lucide-react";
import {
  amount as money,
  download,
  readRun,
  flatten,
  type Entry,
} from "./files";
import Harbor from "./Harbor";
import "./style.css";
type Case = { city: string; title: string; port: string; text: string };
const stages = [
  "Document cross-check",
  "HS & GCC tariff",
  "CBAM emissions",
  "Policy guard",
  "Executive dossier",
];
const icons = [ScanLine, Layers, Leaf, ShieldCheck, BookOpen];
const fmt = (v: any, n = 2) =>
  v == null
    ? "—"
    : Number(v).toLocaleString("en-US", {
        minimumFractionDigits: n,
        maximumFractionDigits: n,
      });
function App() {
  const [cases, setCases] = useState<Case[]>([]),
    [idx, index] = useState(1),
    [raw, edit] = useState(""),
    [trace, setTrace] = useState<Entry[]>([]);
  const [busy, wait] = useState(true),
    [err, error] = useState(""),
    [detail, show] = useState(-1),
    [price, change] = useState("75.36"),
    [prior, ytd] = useState("0"),
    [settings, toggle] = useState(false);
  const [focus, setFocus] = useState<number>();
  const dialog = useRef<HTMLDialogElement>(null);
  const [d, h, c, g, r] = trace.map((t) => t.data);
  const current = cases[idx],
    v = d?.values,
    custom = idx < 0,
    ready = !!r && !busy && !err;
  const currency =
    h?.currency === "USD"
      ? "$"
      : h?.currency === "EUR"
        ? "€"
        : (h?.currency || "") + " ";
  const fix = d?.proposal,
    revision = r?.receipt.revision;
  const delta = c?.evidence_delta ?? c?.markup_effect;
  const summary = [
    d &&
      d.evidence.length +
        " fields · " +
        (d.issues.length
          ? d.issues
              .map((a: any) => a.field.replace("_kg", ""))
              .slice(0, 3)
              .join(" / ") + " flagged"
          : "no conflicts"),
    h && "HS " + (h.hs6 || "pending") + (h.cn8 ? " / CN " + h.cn8 : ""),
    c?.default ? fmt(c.default.direct, 3) + " tCO₂e · default" : c?.status,
    g && g.status + " · " + g.score + " / 100 risk",
    r && "Draft " + r.reference.toUpperCase(),
  ];
  async function audit(text: string, confirm?: string) {
    wait(true);
    error("");
    setTrace([]);
    try {
      const res = await fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, price, prior, confirm }),
        signal: AbortSignal.timeout(20000),
      });
      await readRun(res, (rows) => {
        const [doc, tax, carbon, guard, dossier] = rows.map((row) => row.data);
        if (
          !Array.isArray(doc.evidence) ||
          !Array.isArray(doc.issues) ||
          !doc.values ||
          !Array.isArray(doc.normalizations) ||
          (tax && !Array.isArray(tax.blocked_by)) ||
          (carbon && typeof carbon.status !== "string") ||
          (guard &&
            (!Array.isArray(guard.actions) ||
              guard.actions.some((a: any) => !Array.isArray(a.lines)))) ||
          (dossier && (!dossier.receipt || !dossier.reference))
        )
          throw Error("Invalid record. Check the engine version.");
        setTrace(rows);
      });
    } catch (e) {
      error(String(e));
      setTrace([]);
    } finally {
      wait(false);
    }
  }
  function pick(i: number, a = cases) {
    if (!a[i]) return;
    index(i);
    edit(a[i].text);
    audit(a[i].text);
  }
  useEffect(() => {
    fetch("/api/cases", { signal: AbortSignal.timeout(10000) })
      .then((x) => {
        if (!x.ok) throw Error();
        return x.json();
      })
      .then((a) => {
        if (!Array.isArray(a) || !a[1]?.text) throw Error();
        setCases(a);
        pick(1, a);
      })
      .catch(() => {
        error("Cannot reach the trade engine. Start the local API and reload.");
        wait(false);
      });
  }, []);
  function dirty() {
    setTrace([]);
    error("");
  }
  async function upload(files: FileList | null) {
    if (!files?.length) return;
    dirty();
    wait(true);
    try {
      let data = raw;
      for (const f of Array.from(files)) {
        if (f.size > 2000000) throw Error("Each file must be under 2 MB.");
        const res = await fetch("/api/read", {
            method: "POST",
            body: f,
            signal: AbortSignal.timeout(20000),
          }),
          body = await res.json();
        if (!res.ok) throw Error(body.detail);
        data += (data ? "\n" : "") + body.text;
        if (data.length > 60000)
          throw Error("Limit the bundle to 60,000 characters.");
      }
      edit(data);
    } catch (e) {
      error(String(e));
    } finally {
      wait(false);
    }
  }
  const inspect = (i: number, line?: number) => {
    show(i);
    setFocus(line);
    dialog.current?.showModal();
    if (dialog.current) dialog.current.scrollTop = 0;
    if (line)
      requestAnimationFrame(() =>
        document
          .getElementById("line-" + line)
          ?.scrollIntoView({ block: "center" }),
      );
  };
  const destination =
    v?.destination === "AE"
      ? "UAE mainland"
      : v?.destination === "NL"
        ? "Rotterdam"
        : v?.destination || "Destination";
  return (
    <>
      <header>
        <div className="wrap">
          <strong className="logo">
            <svg viewBox="0 0 36 36" width="34">
              <path
                fill="currentColor"
                d="M1 5h20l8 7H16v6h19l-8 9H9L1 18h8V12H1zM2 29h31l-5 4H7z"
              />
            </svg>
            PortClear <i>AI</i>
          </strong>
          <span className="desk">Trade desk</span>
          <small className="mode">Local processing</small>
          <button className="plain" onClick={() => toggle(!settings)}>
            <SlidersHorizontal /> Assumptions
          </button>
        </div>
      </header>
      <main className="wrap">
        {settings && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              toggle(false);
              audit(raw);
            }}
          >
            <label>
              2026 certificate price · EUR/t
              <input
                required
                type="number"
                min=".01"
                max="10000"
                step=".01"
                disabled={busy}
                value={price}
                onChange={(e) => {
                  dirty();
                  change(e.target.value);
                }}
              />
            </label>
            <label>
              Prior covered imports · tonnes
              <input
                required
                type="number"
                min="0"
                step=".000001"
                max="1000000000"
                disabled={busy}
                value={prior}
                onChange={(e) => {
                  dirty();
                  ytd(e.target.value);
                }}
              />
            </label>
            <div className="prices">
              <small>Published 2026 · EUR</small>
              <div>
                {Object.entries({ Q1: "75.36", Q2: "75.28", Q3: "82.32" }).map(
                  ([label, v]) => (
                    <button
                      type="button"
                      key={label}
                      disabled={busy}
                      aria-pressed={price === v}
                      onClick={() => {
                        dirty();
                        change(v);
                      }}
                    >
                      {label} · {v}
                    </button>
                  ),
                )}
              </div>
              <em>
                Choose import quarter or enter a scenario. No origin credit.
              </em>
            </div>
            <button
              className="primary"
              disabled={busy || raw.trim().length < 4 || raw.length > 60000}
            >
              Recalculate
            </button>
          </form>
        )}
        <section className="mast">
          <div>
            <small>
              Jebel Ali &nbsp; / &nbsp; Trade compliance &nbsp; / &nbsp; 2026
            </small>
            <h1>Shipment review</h1>
            <div className="lane">
              {current?.city || v?.origin || "Origin"}
              <ArrowRight />
              <b>Jebel Ali</b>
              <ArrowRight />
              {destination}
            </div>
          </div>
          <Harbor />
        </section>
        {err && <p role="alert">{err}</p>}
        <section
          className={"decision " + (g?.status === "Hold" ? "hold" : "")}
          role="status"
        >
          <b>{busy ? "Checking…" : g?.status || "Draft"}</b>
          <div>
            {ready && fix ? (
              <>
                Packing line {fix.line} · {fix.before} conflicts with invoice{" "}
                {fix.after}
                <em>
                  Duty withheld. Preview the change only. Ask the issuer for a
                  signed correction.
                </em>
              </>
            ) : revision ? (
              <>
                Line {revision.line} · {revision.before} → {revision.after} ·
                scenario only
                <em>
                  Parent {revision.parent_sha256.slice(0, 12)} → {r.reference} ·
                  Original retained. Verification still required.
                </em>
              </>
            ) : ready ? (
              <>
                {g.actions[0]?.action || "Broker review required"}
                <em>
                  {h.blocked_by.length
                    ? "Duty withheld · " + h.blocked_by.join(" / ")
                    : "Base schedule only · verify GCC12"}{" "}
                  · {c.status}
                </em>
              </>
            ) : busy ? (
              "Reading shipment evidence"
            ) : (
              "Run to review the current documents."
            )}
          </div>
          {ready && fix && (
            <button
              className="primary"
              onClick={() => audit(raw, r.receipt_sha256)}
            >
              Preview {fix.after} correction <ArrowRight />
            </button>
          )}
          {ready && revision && (
            <button className="primary" onClick={() => audit(raw)}>
              Restore original
            </button>
          )}
          {ready && !fix && !revision && (
            <button className="link" onClick={() => inspect(0)}>
              {d.normalizations.length} normalizations <ArrowUpRight />
            </button>
          )}
        </section>
        <div className="grid">
          <section className="panel input">
            <h2>
              <span>01</span> Manifest
            </h2>
            <div className="tabs">
              <button
                disabled={busy || !cases[1]}
                className={!custom ? "sel" : ""}
                onClick={() => pick(1)}
              >
                Case files
              </button>
              <button
                disabled={busy}
                className={custom ? "sel" : ""}
                onClick={() => {
                  if (!custom) {
                    index(-1);
                    edit("");
                    dirty();
                  }
                }}
              >
                Custom input
              </button>
            </div>
            {!custom ? (
              <>
                {cases.map((a, i) => (
                  <button
                    className={"case " + (i === idx ? "picked" : "")}
                    disabled={busy}
                    key={i}
                    onClick={() => pick(i)}
                  >
                    <span>
                      <b>{a.title}</b>
                      <em>
                        {a.city} · {a.port}
                      </em>
                    </span>
                    {i === idx ? <Check /> : <ChevronRight />}
                  </button>
                ))}
                <div className="hint">
                  Synthetic records{" "}
                  <button
                    className="link"
                    disabled={busy}
                    onClick={() => {
                      index(-1);
                      if (revision) audit(raw);
                    }}
                  >
                    Inspect & edit <ArrowUpRight />
                  </button>
                </div>
              </>
            ) : (
              <>
                {revision && <em>Original input below · run to restore</em>}
                <textarea
                  aria-label="Trade documents"
                  disabled={busy}
                  value={raw}
                  onChange={(e) => {
                    edit(e.target.value);
                    dirty();
                  }}
                  dir="auto"
                  title="One invoice line. Use labelled fields separated by pipes or new lines."
                />
                {raw.length > 60000 && (
                  <p role="alert">
                    Over 60,000 characters. Split the document before running.
                  </p>
                )}
                <div className="hint">
                  <label className="link">
                    <Upload /> Append PDF / TXT
                    <input
                      disabled={busy}
                      type="file"
                      multiple
                      accept=".txt,.pdf"
                      onChange={(e) => {
                        upload(e.target.files);
                        e.target.value = "";
                      }}
                    />
                  </label>
                  <button
                    className="link"
                    disabled={busy}
                    onClick={() => {
                      edit("");
                      dirty();
                    }}
                  >
                    Clear
                  </button>
                </div>
              </>
            )}
            <button
              className="primary run"
              disabled={busy || raw.trim().length < 4 || raw.length > 60000}
              onClick={() => audit(raw)}
            >
              {busy ? <RotateCw className="spin" /> : <Play />}
              {busy ? "Processing…" : "Run analysis"}
              <ArrowRight />
            </button>
          </section>
          <section className="panel trace">
            <h2>
              <span>02</span> Decision trace <small>{trace.length} / 5</small>
            </h2>
            {stages.map((label, i) => {
              const Icon = icons[i],
                t = trace[i];
              return (
                <button
                  key={label}
                  className="stage"
                  disabled={!ready || !t}
                  onClick={() => inspect(i)}
                >
                  <span className="sig">
                    <Icon />
                  </span>
                  <div>
                    <b>{label}</b>
                    <em>
                      {summary[i] ||
                        (busy && trace.length === i
                          ? "Running…"
                          : "Awaiting input")}
                    </em>
                  </div>
                  <code>{t ? t.ms.toFixed(3) + " ms" : "—"}</code>
                  <ChevronRight />
                </button>
              );
            })}
            <div className="hint">
              <span>Measured compute</span>
              <b>
                {trace.length
                  ? trace.reduce((s, t) => s + t.ms, 0).toFixed(3) + " ms"
                  : "—"}
              </b>
            </div>
          </section>
          <section className="panel cost">
            <h2>
              <span>03</span> Financial exposure
            </h2>
            <div className="hero">
              <small>
                {!c?.default
                  ? h?.mainland == null
                    ? "Evidence required"
                    : "UAE mainland scenario"
                  : c.supplier
                    ? "Conditional evidence gap"
                    : "Default mark-up effect"}
              </small>
              <strong>
                {!c?.default
                  ? h && h.mainland == null
                    ? "Withheld"
                    : money(h?.mainland, currency)
                  : money(delta)}
              </strong>
              <em>
                {!c?.default
                  ? h?.standard_rate === "0"
                    ? "Check GCC12 · 5% sensitivity " +
                      money(h?.general_5pct, currency)
                    : c?.status || "Awaiting shipment data"
                  : c.supplier
                    ? "If supplier evidence is accepted"
                    : "2026 uplift vs unmarked factor"}
                {c?.default && !c.threshold_exceeded
                  ? " · if threshold crossed"
                  : ""}
              </em>
            </div>
            <div className="ledger">
              <b>
                EU CBAM <i>·</i>{" "}
                {(
                  {
                    "75.36": "Q1 2026",
                    "75.28": "Q2 2026",
                    "82.32": "Q3 2026",
                  } as Record<string, string>
                )[price] || "Scenario"}
              </b>
              <p>
                Default estimate <b>{money(c?.cost)}</b>
              </p>
              <p>
                Supplier scenario <b>{money(c?.supplier_cost)}</b>
              </p>
              {c?.default && (
                <em>
                  {c.ytd_t} t YTD ·{" "}
                  {c.threshold_exceeded
                    ? "Review full year"
                    : "≤ 50 t · monitor year"}{" "}
                  · €{price}/t
                </em>
              )}
              <div className="bar" aria-hidden="true">
                <div
                  style={{
                    width: c?.default
                      ? Math.min(
                          100,
                          (100 * (c.supplier?.cost ?? c.default.cost)) /
                            Math.max(0.01, c.default.cost),
                        ) + "%"
                      : "0",
                  }}
                />
              </div>
              <b>
                UAE duty <i>·</i> {h?.currency || "CIF"} ·{" "}
                {h?.standard_rate == null
                  ? "Pending"
                  : Number(h.standard_rate) * 100 + "% base"}
              </b>
              <p>
                Mainland release <b>{money(h?.mainland, currency)}</b>
              </p>
              <p>
                Supervised re-export{" "}
                <b>{money(h?.supervised_reexport, currency)}</b>
              </p>
              <button
                className="link"
                disabled={!ready}
                onClick={() => inspect(c?.default ? 2 : 1)}
              >
                Calculation & sources <ArrowUpRight />
              </button>
            </div>
          </section>
        </div>
        <section className="strip">
          <FileText />
          <div>
            <b>Clearance dossier</b>
            <em>
              {revision ? "Correction preview" : "Working papers"} · human
              sign-off required
            </em>
          </div>
          <div className="actions">
            {["json", "csv", "xml"].map((x) => (
              <button
                disabled={!ready}
                key={x}
                onClick={() => download(trace, x)}
              >
                <Download />
                {x.toUpperCase()}
              </button>
            ))}
            <button disabled={!ready} onClick={() => window.print()}>
              <Printer /> Print report
            </button>
          </div>
        </section>
        {ready && (
          <aside className="print">
            <h2>
              PortClear AI · {r.reference} · {r.decision}
            </h2>
            <p>
              {r.created} · {r.scope}
            </p>
            <h3>{v.goods}</h3>
            <p>
              {v.seller} → {v.buyer} · {v.origin} · {v.net_kg} kg · {v.terms}
            </p>
            <b>
              HS {h.hs6 || "pending"} / UAE base {h.uae_base_line || "pending"}{" "}
              / EU CN {h.cn8 || "pending"}
            </b>
            <p>
              {h.currency} · CIF {fmt(h.cif)} · Mainland {fmt(h.mainland)} ·
              Re-export {fmt(h.supervised_reexport)} · General 5%{" "}
              {fmt(h.general_5pct)}
            </p>
            <b>
              CBAM · {c.status} · Default exposure {money(c.cost)}
            </b>
            {c.default && (
              <p>
                {fmt(c.default.direct, 4)} tCO₂e direct ·{" "}
                {fmt(c.default.certificates, 4)} certificates × €{price} ·
                Supplier exposure {money(c.supplier_cost)} · If above threshold,
                conditional difference {money(c.evidence_delta)}
              </p>
            )}
          </aside>
        )}
        <section aria-live="polite" className="issues">
          <h2>
            Review queue{" "}
            <small>{g ? g.status + " · " + g.score + "/100" : "Pending"}</small>
          </h2>
          {g?.actions.map((a: any, i: number) => (
            <div className="issue" key={i}>
              <b>
                {a.field.replaceAll("_", " ")}
                {a.lines.length > 0 && (
                  <button
                    disabled={!ready}
                    className="link"
                    onClick={() => inspect(0, a.lines[0])}
                  >
                    L{a.lines.join(", ")} <ArrowUpRight />
                  </button>
                )}
              </b>
              <span>{a.detail}</span>
              <span>{a.action}</span>
              <code>+{a.points}</code>
            </div>
          ))}
          {ready && (
            <p>
              {r.broker} {r.importer} {g.policy}
            </p>
          )}
        </section>
        <footer>
          PortClear AI &nbsp; / &nbsp; 2026 working papers · No customs or
          registry submission
        </footer>
        {ready && (
          <section className="print">
            <h2>Evidence and calculations</h2>
            {trace.map((t) => (
              <article key={t.stage}>
                <h3>
                  {t.stage} · {t.ms} ms · {t.basis.join(" / ")}
                </h3>
                <Fields data={t.data} />
              </article>
            ))}
          </section>
        )}
        <dialog ref={dialog}>
          <button
            className="close"
            aria-label="Close"
            onClick={() => dialog.current?.close()}
          >
            <X />
          </button>
          {trace[detail] && (
            <>
              <small>Audit record / 0{detail + 1}</small>
              <h2>{stages[detail]}</h2>
              {detail === 2 && c.default && (
                <p>
                  Net tonnes × max(0, direct intensity − SEFA) × €/t. Default
                  SEFA = benchmark × 0.975 × 1. Indirect emissions appear in the
                  footprint only.
                </p>
              )}
              {detail === 2 && c.default && (
                <section className="formula">
                  <b>
                    {c.tonnes} t × ({c.base} × 1.10 − {c.benchmark} × 0.975)
                  </b>
                  <p>
                    {c.default.certificates} certificates × €{price} ={" "}
                    {money(c.default.cost)} if above threshold
                  </p>
                  <em>
                    {c.source.sheet} · default row {c.source.row} · benchmark B{" "}
                    {c.source.bm_row} {c.route}
                  </em>
                </section>
              )}
              <div className="links">
                {trace[detail].basis.map((k) =>
                  r?.sources[k] ? (
                    <a
                      key={k}
                      target="_blank"
                      rel="noreferrer"
                      href={r.sources[k]}
                    >
                      {k} ↗
                    </a>
                  ) : (
                    <b key={k}>{k}</b>
                  ),
                )}
              </div>
              {detail === 0 && (
                <div className="linebook">
                  {raw.split(/\r\n?|\n/).map((line, i) => (
                    <p
                      key={i}
                      id={"line-" + (i + 1)}
                      className={
                        (focus ?? (fix || revision)?.line) === i + 1
                          ? "marked"
                          : ""
                      }
                    >
                      <b>{i + 1}</b>
                      {line}
                    </p>
                  ))}
                  {revision && (
                    <p>
                      Original shown above. Scenario applies {revision.before} →{" "}
                      {revision.after} on line {revision.line}.
                    </p>
                  )}
                </div>
              )}
              <Fields data={trace[detail].data} />
            </>
          )}
        </dialog>
      </main>
    </>
  );
}
function Fields({ data }: { data: any }) {
  return (
    <>
      {flatten(data).map(([k, v]) => (
        <div key={k} className="field">
          <code>{k}</code>
          <span>{v || "—"}</span>
        </div>
      ))}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
