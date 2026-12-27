import { Sandbox, ROI, type Exposure } from "./lab";
import { useState, useEffect, useMemo, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUpRight,
  ArrowRight,
  Download,
  Undo2,
  Check,
  FileText,
  ChevronRight,
  X,
  RotateCcw,
  GitBranch,
  LockKeyhole,
  Ship,
} from "lucide-react";
import Harbor from "../src/Harbor";
import { amount } from "../src/files";
import { inspect, prices, receipt, shipments } from "./desk-engine";
import "./showcase.css";

const repo = "https://github.com/Qidianyan/portclear-ai-dubai";
const context = [
  "Reconcile count, net mass and terms one at a time. Watch which estimates each discrepancy blocks.",
  "The invoice says USD. The packing list says EUR. Test a correction without changing the original.",
  "Repacking does not establish Gulf origin. Even matching documents leave the UAE extension unresolved.",
  "Packing gross mass is below net. Correcting the mass leaves the sensitive end use on hold.",
  "Two heat numbers disagree. Match the lot, then add one gram of prior imports to cross 50 tonnes.",
  "The report predates 2026 and its reference is pending. Test both conditions for a supplier comparison.",
];
function App() {
  const [risk, setRisk] = useState<Exposure>();
  const [tab, openTab] = useState(0);
  const [index, pick] = useState(1),
    [mask, setMask] = useState(0),
    [quarter, setQuarter] = useState(0),
    [prior, setPrior] = useState(false);
  const [focus, highlight] = useState(0);
  const [result, save] = useState<{
    state: object;
    payload?: Record<string, any>;
  }>();
  const modal = useRef<HTMLDialogElement>(null);
  const s = shipments[index];
  const state = useMemo(
    () => inspect(s, mask, prices[quarter], prior ? "0.000001" : "0"),
    [s, mask, quarter, prior],
  );
  const { d, h, c, g, price, lines } = state;
  const payload = result?.state === state ? result.payload : null;
  const r = payload?.dossier;
  const revision = r?.receipt.revision;
  useEffect(() => {
    let live = true;
    receipt(state)
      .then((payload) => {
        if (live) save({ state, payload });
      })
      .catch(() => {
        if (live) save({ state });
      });
    return () => {
      live = false;
    };
  }, [state]);
  function select(i: number) {
    pick(i);
    setMask(0);
    setPrior(false);
    setQuarter(0);
  }
  function source(line: number) {
    highlight(line);
    const el = modal.current!;
    el.showModal();
    requestAnimationFrame(() => {
      if (line)
        document
          .getElementById("line-" + line)
          ?.scrollIntoView({ block: "center" });
      else el.scrollTop = 0;
    });
  }
  function download() {
    if (!payload) return;
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "PortClear-" + s.port + "-" + r.reference + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }
  const lineLink = (line: number) => (
    <button
      key={line}
      className="line"
      onClick={() => source(line)}
      aria-label={"View line " + line}
    >
      L{line}
      <ArrowUpRight />
    </button>
  );
  const usd = (v: any) => (v == null ? "Withheld" : amount(v, "$"));
  const eur = (v: any) => (v == null ? "Withheld" : amount(v));
  const active = !!c.threshold_exceeded;
  const delta = c.evidence_delta;
  const held = g.status === "Hold";
  return (
    <>
      <header>
        <div className="wrap">
          <div className="brand">
            <svg viewBox="0 0 36 36" width="30">
              <path
                fill="currentColor"
                d="M1 5h20l8 7H16v6h19l-8 9H9L1 18h8V12H1zM2 29h31l-5 4H7z"
              />
            </svg>
            PortClear <span>AI</span>
          </div>
          <span className="mode">Browser Interactive Showcase</span>
          <a className="repo" href={repo} target="_blank" rel="noreferrer">
            <GitBranch /> <span>Full FastAPI PDF engine in </span>Repo{" "}
            <ArrowUpRight />
          </a>
        </div>
      </header>
      <main className="wrap">
        <div className="switch">
          {["Case desk", "Try your documents", "D33 · ROI"].map((label, i) => (
            <button
              aria-pressed={tab === i}
              key={label}
              onClick={() => openTab(i)}
            >
              {label}
            </button>
          ))}
        </div>
        <div hidden={tab !== 1}>
          <Sandbox seed={s.text} report={setRisk} />
        </div>
        <div hidden={tab !== 2}>
          <ROI
            risk={risk}
            review={() => {
              openTab(1);
              window.scrollTo(0, 0);
            }}
          />
        </div>
        <div hidden={tab !== 0}>
          <section className="hero">
            <div>
              <div className="eyebrow">
                Trade compliance &nbsp; / &nbsp; 6 synthetic cases &nbsp; /
                &nbsp; 2026
              </div>
              <h1>Shipment review</h1>
              <div className="lane">
                {s.city}
                <ArrowRight />
                <b>Jebel Ali</b>
                <ArrowRight />
                {d.values.destination === "NL" ? "Rotterdam" : "UAE mainland"}
              </div>
            </div>
            <Harbor />
          </section>
          <nav aria-label="Six synthetic shipments">
            {shipments.map((item, i) => (
              <button
                key={item.port}
                className="case"
                aria-pressed={index === i}
                onClick={() => select(i)}
              >
                <strong>{item.city}</strong>
                <span>{item.title}</span>
              </button>
            ))}
          </nav>
          <div className="board">
            <section className="card evidence">
              <div className="bar">
                <h2>Test the evidence</h2>
                <button
                  className="outline"
                  onClick={() => select(index)}
                  disabled={!mask && !quarter && !prior}
                >
                  <RotateCcw />
                  Reset
                </button>
              </div>
              <p className="prompt">
                {index === 1 && mask
                  ? [
                      "",
                      "USD now matches on both lines. Duty is a preview until the issuer signs the correction.",
                      "The supplier estimate is withheld. The independent EU default remains available.",
                      "The USD preview restores duty. The missing reference still blocks supplier pricing.",
                    ][mask]
                  : context[index]}
              </p>
              <div className="quick" aria-live="polite">
                <div>
                  Duty<b>{usd(h.mainland)}</b>
                </div>
                <div>
                  Default
                  <b>{c.status === "UAE destination" ? "N/A" : eur(c.cost)}</b>
                </div>
                <div>
                  Supplier
                  <b>
                    {c.status === "UAE destination"
                      ? "N/A"
                      : eur(c.supplier_cost)}
                  </b>
                </div>
              </div>
              <div className="choices">
                {s.options.map(([title, n, before, after], i) => {
                  const selected = !!(mask & (1 << i));
                  return (
                    <div className="row" key={title}>
                      <div>
                        {lineLink(n)}
                        <span>
                          {selected
                            ? after || "Reference removed"
                            : before.replace(/^ \| /, "")}
                        </span>
                      </div>
                      <button
                        className="option"
                        aria-pressed={selected}
                        onClick={() => setMask(mask ^ (1 << i))}
                      >
                        {selected ? <Undo2 /> : null}
                        {selected
                          ? s.port === "CNSZX"
                            ? i
                              ? "Restore verification"
                              : "Restore original"
                            : "Undo " + title.toLowerCase()
                          : title}
                        {!selected && <ArrowRight />}
                      </button>
                    </div>
                  );
                })}
              </div>
              <div className="sourcebar">
                <button className="text" onClick={() => source(0)}>
                  <FileText />
                  Inspect {lines.length} lines
                  <ChevronRight />
                </button>
                <span>{mask ? "Simulated changes" : "Original evidence"}</span>
              </div>
              <div className="settings">
                <span>EU price · €/t</span>
                <div>
                  {prices.map((v, i) => (
                    <button
                      key={i}
                      className="price"
                      aria-pressed={quarter === i}
                      onClick={() => setQuarter(i)}
                    >
                      Q{i + 1} · {v}
                    </button>
                  ))}
                </div>
              </div>
              {s.port === "OMSOH" && (
                <button
                  className="prior"
                  aria-pressed={prior}
                  onClick={() => setPrior(!prior)}
                >
                  {prior ? <Check /> : null}
                  {prior ? "Remove prior 1 g" : "Add prior 1 g"}
                </button>
              )}
            </section>
            <section className="card financial" aria-live="polite">
              <div className="bar">
                <h2>Financial exposure</h2>
                <b className={held ? "hold" : "review"}>
                  {g.status} · {g.score}/100
                </b>
              </div>
              <div className="headline">
                <div className="eyebrow">
                  {active && delta != null
                    ? "Conditional evidence gap"
                    : active
                      ? "Default CBAM estimate"
                      : c.default
                        ? "At or below 50 t YTD"
                        : h.mainland == null
                          ? "Evidence required"
                          : "Mainland duty scenario"}
                </div>
                <strong>
                  {c.default
                    ? eur(active && delta != null ? delta : c.cost)
                    : usd(h.mainland)}
                </strong>
                <div>
                  {active && delta != null
                    ? "Subject to accredited verification. No realised savings."
                    : c.default
                      ? c.ytd_t + " t YTD · " + c.status
                      : c.status}
                </div>
              </div>
              <dl>
                <div>
                  <dt>UAE mainland duty</dt>
                  <dd data-id="duty">{usd(h.mainland)}</dd>
                </div>
                <div>
                  <dt>EU default</dt>
                  <dd data-id="default">
                    {c.status === "UAE destination"
                      ? "Out of route"
                      : eur(c.cost)}
                  </dd>
                </div>
                <div>
                  <dt>Supplier scenario</dt>
                  <dd data-id="supplier">
                    {c.status === "UAE destination"
                      ? "Out of route"
                      : eur(c.supplier_cost)}
                  </dd>
                </div>
              </dl>
              <details>
                <summary>Calculation &amp; sources</summary>
                <p>
                  {h.mainland != null
                    ? usd(h.cif) +
                      " CIF × " +
                      Number(h.standard_rate) * 100 +
                      "% base. " +
                      (h.supervised_reexport === 0
                        ? "Supervised re-export scenario $0.00 if eligible."
                        : "")
                    : "Duty blocked by " + h.blocked_by.join(", ")}{" "}
                  Confirm the GCC12 line and relief.
                </p>
                {h.general_5pct && h.mainland == null && (
                  <p>{usd(h.general_5pct)} at 5% is a sensitivity only.</p>
                )}
                {c.default ? (
                  <>
                    <p>
                      {c.tonnes} t × ({c.base} × 1.10 − {c.benchmark} × 0.975) ×
                      €{price} = {eur(c.default.cost)} above threshold.{" "}
                      {c.source.sheet} row {c.source.row}, benchmark B row{" "}
                      {c.source.bm_row}. No origin credit. Recheck the full year
                      if over 50 t.
                    </p>
                    {c.supplier && (
                      <p>
                        {c.supplier.certificates} certificates × €{price} ={" "}
                        {eur(c.supplier.cost)} if eligible. Direct emissions
                        only.
                      </p>
                    )}
                  </>
                ) : (
                  <p>{c.status}</p>
                )}
                <p>
                  CN {h.cn8 || "pending"} · HS {h.hs6} · UAE base{" "}
                  {h.uae_base_line || "unresolved"}
                </p>
                {r && (
                  <p className="refs">
                    {["UAE base", "Tables", "ETS"].map((k) => (
                      <a
                        href={r.sources[k]}
                        key={k}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {k}
                        <ArrowUpRight />
                      </a>
                    ))}
                  </p>
                )}
              </details>
            </section>
          </div>
          <section className="receipt">
            <div>
              <small>
                {revision
                  ? "Linked preview"
                  : mask
                    ? "Scenario receipt"
                    : "Original receipt"}
              </small>
              <strong>
                {revision && revision.parent_sha256.slice(0, 12) + " → "}
                {r?.reference ||
                  (result?.state === state
                    ? "Use HTTPS or localhost to export"
                    : "Preparing…")}
              </strong>
            </div>
            <button onClick={download} disabled={!payload}>
              <Download />
              Download JSON
            </button>
          </section>
          <section className="card queue">
            <div className="bar">
              <h2>Review queue</h2>
              <span>Human sign-off required</span>
            </div>
            {g.actions.map((a: any, i: number) => (
              <div className="issue" key={i}>
                <div>
                  <b>{a.field.replaceAll("_", " ")}</b>
                  {a.lines.map(lineLink)}
                </div>
                <div>{a.detail}</div>
                <div>{a.action}</div>
                <strong>+{a.points}</strong>
              </div>
            ))}
            <p>
              Internal priority only. Unresolved inputs can trigger a hold below
              40 points. No customs filing or registry submission.
            </p>
          </section>
        </div>
        <footer>
          <Ship />
          Synthetic examples · Local processing only. Amounts and receipts
          update in your browser. The repo reads searchable PDFs. Scans require
          separate OCR.
        </footer>
      </main>
      <dialog ref={modal} aria-label="Evidence lines">
        <div className="bar">
          <h2>
            {s.city} · {s.port}
          </h2>
          <button aria-label="Close" onClick={() => modal.current?.close()}>
            <X />
          </button>
        </div>
        <p>Original document lines with simulated amendments marked below.</p>
        {lines.map((line, i) => {
          const original = s.text.split("\n")[i];
          return (
            <div
              key={i}
              className={"docline" + (focus === i + 1 ? " focused" : "")}
              id={"line-" + (i + 1)}
            >
              <b>L{i + 1}</b>
              <div>
                {line !== original && <del>{original}</del>}
                <span>{line}</span>
              </div>
            </div>
          );
        })}
      </dialog>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
