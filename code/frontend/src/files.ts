export type Entry = {
  stage: string;
  ms: number;
  basis: string[];
  data: Record<string, any>;
};
export const order = ["documents", "tariff", "carbon", "policy", "dossier"];
function valid(row: Entry, index: number) {
  return (
    !!row &&
    index < order.length &&
    row.stage === order[index] &&
    !!row.data &&
    typeof row.data === "object" &&
    !Array.isArray(row.data) &&
    Number.isFinite(row.ms) &&
    row.ms >= 0 &&
    Array.isArray(row.basis) &&
    row.basis.every((k) => typeof k === "string")
  );
}
export async function readRun(
  response: Response,
  update: (a: Entry[]) => void,
) {
  if (response.status === 409)
    throw Error("This proposal expired. Re-run the original file.");
  if (!response.ok || !response.body)
    throw Error("Check the input, document length and numeric ranges.");
  const stream = response.body.pipeThrough(new TextDecoderStream()).getReader();
  const rows: Entry[] = [];
  let partial = "";
  while (true) {
    const { value, done } = await stream.read();
    if (done) break;
    const lines = (partial + value).split("\n");
    partial = lines.pop()!;
    for (const line of lines) {
      const row: Entry = JSON.parse(line);
      if (!valid(row, rows.length)) throw Error("Out-of-order audit trace.");
      rows.push(row);
      update([...rows]);
    }
  }
  if (rows.length !== 5 || partial.trim())
    throw Error("Incomplete run. Please retry.");
}
type Leaf = [string, string];
export function flatten(obj: any, path = ""): Leaf[] {
  if (obj !== null && typeof obj === "object")
    return Object.entries(obj).flatMap(([k, v]) =>
      flatten(v, path ? path + "." + k : k),
    );
  return [[path, String(obj ?? "")]];
}
function esc(s: string) {
  return s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
function quote(s: string) {
  return (
    '"' + (/^\s*[=+@-]/.test(s) ? "'" : "") + s.replaceAll('"', '""') + '"'
  );
}
export function serialize(rows: Entry[], ext: string) {
  if (rows.length !== 5 || !rows.every(valid)) throw Error("Run incomplete");
  if (!["json", "xml", "csv"].includes(ext))
    throw Error("Unsupported export format");
  const obj = Object.fromEntries(rows.map((r) => [r.stage, r.data]));
  obj.trace = rows.map(({ stage, ms, basis }) => ({ stage, ms, basis }));
  if (ext === "json") return JSON.stringify(obj, null, 2);
  const fields = flatten(obj);
  if (ext === "csv")
    return (
      "path,value\r\n" + fields.map((r) => r.map(quote).join(",")).join("\r\n")
    );
  return (
    '<?xml version="1.0" encoding="UTF-8"?>\n<PortClearDraft version="1.1">\n' +
    fields
      .map(([k, v]) => '<field path="' + esc(k) + '">' + esc(v) + "</field>")
      .join("\n") +
    "\n</PortClearDraft>"
  );
}
export function download(rows: Entry[], ext: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([serialize(rows, ext)], {
      type: ext === "csv" ? "text/csv" : "application/" + ext,
    }),
  );
  a.download = "PortClear-" + rows[4].data.reference + "." + ext;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}

// Currency amounts arrive as decimal strings. Keep the integer digits intact.
export function amount(value: unknown, symbol = "€") {
  if (value == null) return "—";
  const parts = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(String(value));
  if (!parts) return "—";
  return (
    (parts[1] ? "−" : "") +
    symbol +
    BigInt(parts[2]).toLocaleString("en-US") +
    "." +
    (parts[3] || "").padEnd(2, "0")
  );
}
