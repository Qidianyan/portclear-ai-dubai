import { useEffect, useState, useRef } from "react";
import { shipments } from "./desk-engine";
import { amount } from "../src/files";
import { openFile, seal } from "./vault";
import { returns } from "./roi";
import { ShieldCheck, ArrowRight, Download } from "lucide-react";
import "./lab.css";
let seq = 0;
const pending = new Map<number, (r: any) => void>();
const worker = new Worker(new URL("runtime/worker.js", document.baseURI));
const online = new Promise<boolean>((resolve) => {
  worker.onmessage = ({ data }) => {
    if (data.ready || data.failed) {
      resolve(!!data.ready);
      return;
    }
    pending.get(data.id)?.(data);
    pending.delete(data.id);
  };
  worker.onerror = () => resolve(false);
});
async function call(input: object): Promise<any> {
  if (!(await online))
    return { error: "Could not load local engine. Reload while connected." };
  return new Promise((resolve) => {
    const id = ++seq;
    pending.set(id, resolve);
    worker.postMessage({ id, input });
  });
}
function download(data: any, name: string) {
  const href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  const el = document.createElement("a");
  el.href = href;
  el.download = "PortClear-" + name + ".json";
  el.click();
  setTimeout(() => URL.revokeObjectURL(href), 5000);
}
export type Exposure = {
  reference: string;
  base: string | null;
  supplier: string | null;
  delta: string | null;
};
export function Sandbox({
  seed,
  report,
}: {
  seed: string;
  report: (risk?: Exposure) => void;
}) {
  const [text, edit] = useState(seed),
    [price, setPrice] = useState("75.36"),
    [prior, setPrior] = useState("0");
  const [ready, loaded] = useState<boolean>(),
    [confirm, preview] = useState(""),
    [answer, save] = useState<any>(),
    [pass, password] = useState(""),
    [msg, note] = useState(""),
    [line, highlight] = useState(0);
  const box = useRef<HTMLTextAreaElement>(null);
  const key = JSON.stringify([text, price, prior, confirm]);
  const current = answer?.key === key ? answer : null;
  const data = current?.result,
    g = data?.policy,
    h = data?.tariff,
    c = data?.carbon,
    r = data?.dossier,
    d = data?.documents;
  function clear() {
    preview("");
    highlight(0);
    save(undefined);
    note("");
  }
  useEffect(() => {
    online.then(loaded);
  }, []);
  useEffect(() => {
    let live = true;
    const id = setTimeout(async () => {
      if (
        !text.trim() ||
        !/^\d{1,5}(\.\d{1,4})?$/.test(price) ||
        !/^\d{1,10}(\.\d{1,6})?$/.test(prior)
      ) {
        if (live)
          save({ key, error: "Enter labelled text, price and prior mass." });
        return;
      }
      const a = await call({ text, price, prior, confirm });
      if (live) save({ ...a, key });
    }, 160);
    return () => {
      live = false;
      clearTimeout(id);
    };
  }, [key]);
  function locate(n: number) {
    const rows = text.split("\n");
    const a = rows.slice(0, n - 1).reduce((sum, v) => sum + v.length + 1, 0);
    highlight(n);
    const e = box.current!;
    e.focus();
    e.setSelectionRange(a, a + (rows[n - 1]?.length || 0));
    e.scrollTop = Math.max(0, (n - 4) * 22);
  }
  const code = r?.reference;
  useEffect(() => {
    report(
      code
        ? {
            reference: code,
            base: c.cost,
            supplier: c.supplier_cost,
            delta: c.evidence_delta,
          }
        : undefined,
    );
  }, [code, c, report]);
  const decision = (v: any, symbol = "€") =>
    v == null ? "Withheld" : amount(v, symbol);
  return (
    <div className="lab">
      <div className="bar">
        <h2>Try a shipment</h2>
        <span className="runtime" data-ready={ready}>
          {ready === undefined
            ? "Loading offline engine…"
            : ready
              ? "Local engine ready"
              : "Engine unavailable"}
        </span>
      </div>
      <p>
        Paste one anonymised item with labelled fields. Use pipes or new lines.
        Text stays in this tab. Downloads contain the source.
      </p>
      <div className="board">
        <section className="card">
          <div className="bar">
            <b>Trade documents</b>
            <select
              aria-label="Load example"
              value=""
              onChange={(e) => {
                clear();
                edit(
                  e.target.value === "empty"
                    ? ""
                    : shipments[Number(e.target.value)].text,
                );
              }}
            >
              <option disabled value="">
                Load example
              </option>
              {shipments.map((s, i) => (
                <option key={s.port} value={i}>
                  {s.city}
                </option>
              ))}
              <option value="empty">Clear text</option>
            </select>
          </div>
          <textarea
            aria-label="Custom documents"
            ref={box}
            dir="auto"
            spellCheck={false}
            value={text}
            onChange={(e) => {
              clear();
              edit(e.target.value);
            }}
          />
          {line > 0 && (
            <div className="focusline">
              L{line} · {text.split("\n")[line - 1]}
            </div>
          )}
          <div className="inputs">
            <label>
              2026 price · EUR/t
              <input
                value={price}
                inputMode="decimal"
                onChange={(e) => {
                  clear();
                  setPrice(e.target.value);
                }}
              />
            </label>
            <label>
              Prior imports · tonnes
              <input
                inputMode="decimal"
                value={prior}
                onChange={(e) => {
                  clear();
                  setPrior(e.target.value);
                }}
              />
            </label>
          </div>
          <p>
            {text.length.toLocaleString("en-US")} / 60,000 characters · Metric
            tonnes or kg · No scans
          </p>
        </section>
        <section className="card" aria-live="polite">
          {!data ? (
            <p role="status">{current?.error || "Checking evidence…"}</p>
          ) : (
            <>
              <div className="bar">
                <h2>Decision</h2>
                <b className={g.status === "Hold" ? "hold" : "review"}>
                  {g.status} · {g.score}/100
                </b>
              </div>
              <div className="headline">
                <div className="eyebrow">
                  {c.evidence_delta != null
                    ? "Conditional gap above threshold"
                    : "EU default estimate"}
                </div>
                <strong>{decision(c.evidence_delta ?? c.cost)}</strong>
                {c.status} · HS {h.hs6 || "unresolved"}
              </div>
              <dl>
                {[
                  [
                    "Mainland duty",
                    decision(h.mainland, (h.currency || "") + " "),
                  ],
                  ["EU default", decision(c.cost)],
                  ["Supplier scenario", decision(c.supplier_cost)],
                ].map(([label, v]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
              {d.proposal && (
                <button
                  className="option"
                  onClick={() => {
                    note("");
                    preview(r.receipt_sha256);
                  }}
                >
                  Preview {d.proposal.after} correction <ArrowRight />
                </button>
              )}
              {confirm && (
                <>
                  <button
                    className="option"
                    onClick={() => {
                      clear();
                    }}
                  >
                    Restore original
                  </button>
                  <p>
                    Line {r.receipt.revision.line} · {r.receipt.revision.before}{" "}
                    → {r.receipt.revision.after} in preview only. Original
                    retained in the editor.
                  </p>
                </>
              )}
              <p className="chain">
                {data.parent && data.parent.dossier.reference + " → "}
                {code}
              </p>
              {g.actions.map((a: any, i: number) => (
                <div className="finding" key={i}>
                  <b>{a.detail}</b>
                  <div>
                    {a.lines.map((n: number) => (
                      <button
                        className="line"
                        key={n}
                        onClick={() => locate(n)}
                      >
                        L{n}
                      </button>
                    ))}
                  </div>
                  {a.action}
                </div>
              ))}
              <p>
                For review only. Verify source documents and classification
                before relying on any figure.
              </p>
            </>
          )}
        </section>
      </div>
      <section className="card vault">
        <h2>
          <ShieldCheck />
          Offline receipt check
        </h2>
        <p>
          JSON is readable. Select encrypted export to protect both records with
          a passphrase. Reopen a sandbox file below to replay it. No issuer
          signature or password recovery.
        </p>
        <div className="inputs">
          <label>
            Passphrase · 12+ characters for encryption
            <input
              type="password"
              autoComplete="off"
              value={pass}
              onChange={(e) => {
                note("");
                password(e.target.value);
              }}
            />
          </label>
          <button
            className="outline"
            disabled={!data}
            onClick={() => download(data, code)}
          >
            <Download />
            JSON
          </button>
          <button
            className="option"
            disabled={!data || pass.length < 12}
            onClick={async () => {
              try {
                download(await seal(data, pass), code + "-locked");
              } catch {
                note("Encryption unavailable.");
              }
            }}
          >
            Encrypt &amp; download
          </button>
        </div>
        <label className="file">
          Verify a saved sandbox receipt
          <input
            type="file"
            accept=".json"
            onChange={async (e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (!f) return;
              note("Checking…");
              try {
                if (f.size > 12000000) throw Error();
                const obj = await openFile(JSON.parse(await f.text()), pass);
                const res = await call({ check: obj });
                if (!res.result?.verified) throw Error();
                note("Replay verified · " + res.result.verified.slice(0, 12));
              } catch {
                note("Verification failed. Check the passphrase and file.");
              }
            }}
          />
        </label>
        <b role="status" id="verification">
          {msg}
        </b>
      </section>
    </div>
  );
}
export function ROI({ risk, review }: { risk?: Exposure; review: () => void }) {
  const [values, set] = useState(["60", "20", "45", "600", "0"]);
  const r = returns(
    ...(values.map((v) => (/^\d+$/.test(v) ? Number(v) : NaN)) as [
      number,
      number,
      number,
      number,
      number,
    ]),
  );
  const usd = (v: number) => amount(v.toFixed(2), "$");
  return (
    <div className="lab">
      <div className="eyebrow">D33 trade corridor · Jebel Ali to the EU</div>
      <h1>What covers the desk fee?</h1>
      <p>
        Estimate the staff capacity a broker and an importer could recover from
        one shared review. Count each handoff once.
      </p>
      <div className="board">
        <section className="card">
          <h2>Monthly assumptions</h2>
          {[
            "Files per month",
            "Minutes saved per file",
            "Staff cost · USD/hour",
            "Desk fee · USD/month",
            "Extra review · minutes/file",
          ].map((k, i) => (
            <label className="roirow" key={k}>
              {k}
              <input
                inputMode="numeric"
                value={values[i]}
                onChange={(e) =>
                  set(values.map((v, j) => (i === j ? e.target.value : v)))
                }
              />
            </label>
          ))}
        </section>
        <section className="card income" aria-live="polite">
          {r ? (
            <>
              <small>Capacity value less fee · monthly</small>
              <b id="net">{usd(r.net)}</b>
              <div className="meter">
                <div
                  style={{
                    width:
                      Math.min(
                        100,
                        (100 * r.value) / (r.value + Number(values[3])),
                      ) + "%",
                  }}
                />
              </div>
              <dl>
                <div>
                  <dt>Hours recovered</dt>
                  <dd>{r.hours.toFixed(1)}</dd>
                </div>
                <div>
                  <dt>Staff capacity</dt>
                  <dd>{usd(r.value)}</dd>
                </div>
                <div>
                  <dt>Capacity ROI</dt>
                  <dd>{r.roi.toFixed(1)}%</dd>
                </div>
                <div>
                  <dt>Break-even volume</dt>
                  <dd>
                    {r.threshold === null
                      ? "Unreachable"
                      : r.threshold + " files"}
                  </dd>
                </div>
              </dl>
              <p>
                Files × net minutes × hourly cost ÷ 60, less the desk fee. ROI
                divides that net value by the fee.
              </p>
            </>
          ) : (
            <p>
              Use whole numbers from 0 to 10,000, a positive fee and at most 480
              minutes saved. Extra review cannot exceed minutes saved.
            </p>
          )}
        </section>
      </div>
      <section className="card">
        <div className="bar">
          <h2>Importer carbon exposure</h2>
          <button className="line" onClick={review}>
            Review evidence <ArrowRight size={14} />
          </button>
        </div>
        <p className="chain">
          Sandbox · {risk?.reference || "Awaiting a valid shipment"}
        </p>
        <dl>
          <div>
            <dt>EU default</dt>
            <dd>{amount(risk?.base)}</dd>
          </div>
          <div>
            <dt>Supplier scenario</dt>
            <dd>{amount(risk?.supplier)}</dd>
          </div>
          <div>
            <dt>Conditional gap</dt>
            <dd id="exposure">
              {risk?.delta == null ? "Withheld" : amount(risk.delta)}
            </dd>
          </div>
        </dl>
        <p>
          Figures follow the current sandbox shipment. A supplier estimate still
          needs accredited verification. This difference contributes $0 to staff
          ROI.
        </p>
        <p>
          These are pilot assumptions. Released time becomes cash value only
          when redeployed. No public endorsement or measured customer savings.
        </p>
      </section>
    </div>
  );
}
