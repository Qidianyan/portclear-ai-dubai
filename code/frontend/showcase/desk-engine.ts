import data from "./evidence.json";
type Fields = Record<string, any>;
export interface Shipment {
  city: string;
  title: string;
  port: string;
  text: string;
  options: [string, number, string, string][];
  variants: Fields[][];
}
export const shipments = data.bundles as unknown as Shipment[];
export const prices = ["75.36", "75.28", "82.32"];
// All factors in these six cases are exact at six places. Round once per estimate.
const unit = 1000000n;
function scale(n: string) {
  if (!/^\d+(\.\d{1,6})?$/.test(n)) throw Error("Unsupported decimal");
  const [x, y = ""] = n.split(".");
  return BigInt(x) * unit + BigInt(y.padEnd(6, "0"));
}
function cents(n: bigint) {
  const a = n < 0n ? -n : n;
  return (
    (n < 0n ? "-" : "") +
    String(a / 100n) +
    "." +
    String(a % 100n).padStart(2, "0")
  );
}
function amount(n: bigint, d: bigint) {
  return (n * 100n + d / 2n) / d;
}
function sumTonnes(t: string, p: string) {
  const places = Math.max(
    t.split(".")[1]?.length || 0,
    p.split(".")[1]?.length || 0,
  );
  const n = scale(t) + scale(p);
  return (
    String(n / unit) +
    (places
      ? "." +
        String(n % unit)
          .padStart(6, "0")
          .slice(0, places)
      : "")
  );
}
export function inspect(
  s: Shipment,
  mask: number,
  price: string,
  prior: string,
) {
  if (
    !s.variants[mask] ||
    !prices.includes(price) ||
    !["0", "0.000001"].includes(prior)
  )
    throw Error("Unsupported setting");
  const lines = s.text.split("\n");
  s.options.forEach(([, line, before, after], i) => {
    if (mask & (1 << i))
      lines[line - 1] = lines[line - 1].replace(before, after);
  });
  const [d, h, c, g] = structuredClone(s.variants[mask]);
  const nl = d.values.destination === "NL";
  const value = h.cif === null ? null : scale(h.cif);
  const duty =
    value !== null && h.standard_rate !== null && !h.blocked_by.length
      ? cents(amount(value * scale(h.standard_rate), unit ** 2n))
      : null;
  Object.assign(h, {
    mainland: duty,
    temporary_deposit_scenario: duty,
    conditional_difference: nl ? duty : null,
    supervised_reexport: nl && duty !== null ? 0 : null,
    general_5pct:
      value === null ? null : cents(amount(value * 5n, unit * 100n)),
  });
  if (c.default) {
    const mass = scale(c.tonnes);
    const estimate = (intensity: bigint, sefa: bigint) => {
      const diff = intensity - sefa;
      return amount((diff > 0n ? diff : 0n) * mass * scale(price), unit ** 3n);
    };
    const sefa = (scale(c.benchmark) * 975n) / 1000n;
    const def = estimate((scale(c.base) * 110n) / 100n, sefa);
    const active = mass + scale(prior) > 50n * unit;
    const supplier = c.supplier
      ? estimate(scale(c.supplier.intensity), scale(c.supplier.sefa))
      : null;
    c.default.cost = cents(def);
    if (supplier !== null) c.supplier.cost = cents(supplier);
    Object.assign(c, {
      status: active ? "Threshold exceeded" : "At or below 50 t YTD",
      prior_t: prior,
      eur_per_t: price,
      ytd_t: sumTonnes(c.tonnes, prior),
      threshold_exceeded: active,
      cost: active ? c.default.cost : "0",
      supplier_cost: supplier === null ? null : active ? c.supplier.cost : "0",
      evidence_delta: supplier === null ? null : cents(def - supplier),
      markup_effect: cents(def - estimate(scale(c.base), sefa)),
    });
  }
  return { d, h, c, g, lines, price, prior, s, mask };
}
export type Review = ReturnType<typeof inspect>;
// Match the Python receipt verifier's sorted ASCII JSON encoding.
function canonical(value: any): string {
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (value !== null && typeof value === "object")
    return (
      "{" +
      Object.keys(value)
        .sort()
        .map((k) => canonical(k) + ":" + canonical(value[k]))
        .join(",") +
      "}"
    );
  return JSON.stringify(value).replace(
    /[\u007f-\uffff]/g,
    (ch) => "\\u" + ch.charCodeAt(0).toString(16).padStart(4, "0"),
  );
}
async function hash(raw: string) {
  const buffer = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(raw),
  );
  return Array.from(new Uint8Array(buffer), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
}
export async function receipt(state: Review): Promise<Fields> {
  const { d, h, c, g, s, lines, price, prior, mask } = state;
  const raw = lines.join("\n");
  if ((await hash(raw)) !== d.sha256) throw Error("Evidence mismatch");
  let revision = null;
  if (s.port === "CNSZX" && mask & 1) {
    const original = inspect(s, mask - 1, price, prior);
    const parent = await receipt(original);
    revision = {
      ...original.d.proposal,
      parent_sha256: parent.dossier.receipt_sha256,
      original_sha256: original.d.sha256,
      previous_decision: original.g.status,
      authority:
        "Operator-requested scenario only. Obtain signed issuer correction.",
    };
  }
  const ledger = {
    input_sha256: d.sha256,
    settings: { price_eur: price, prior_t: prior, year: 2026 },
    revision,
    rules_sha256: data.rules,
    un_sha256: g.un_hash,
    version: "1.1",
    results_sha256: await hash(canonical([d, h, c, g])),
  };
  const id = await hash(canonical(ledger));
  const dossier = {
    schema: "PortClear/1.1",
    receipt: ledger,
    receipt_sha256: id,
    reference: id.slice(0, 12),
    created: new Date().toISOString(),
    decision: g.status,
    scope: "Single-line 2026 working papers. No authority filing or clearance.",
    broker:
      g.status +
      " · Verify origin and GCC12 for HS " +
      (h.hs6 || "unresolved") +
      "." +
      (d.values.destination === "NL"
        ? " Document supervised entry and exit."
        : ""),
    importer:
      c.status === "UAE destination"
        ? "Confirm UAE import requirements."
        : c.status +
          " · Confirm importer-wide annual tonnage, authorisation, emissions method and carbon price paid.",
    tasks: g.actions.map((a: Fields) => a.action),
    sources: data.sources,
  };
  return {
    documents: d,
    tariff: h,
    carbon: c,
    policy: g,
    dossier,
    showcase: {
      synthetic: true,
      mode: "Browser Interactive Showcase",
      city: s.city,
      input: raw,
      changes: s.options.filter((_, i) => mask & (1 << i)).map((x) => x[0]),
    },
  };
}
