import { it, expect } from "vitest";
import { serialize, flatten, order, readRun } from "./files";
const rows = order.map((stage) => ({
  stage,
  data: {
    buyer: "=1+2",
    goods: "Steel & <coil>",
    receipt: '"A",B',
    cost: "28311.91",
  },
  basis: ["UN"],
  ms: 0.2,
}));
const line = (r: unknown) => JSON.stringify(r) + "\n";
it("preserves precision", () =>
  expect(JSON.parse(serialize(rows, "json")).carbon.cost).toBe("28311.91"));
it("escapes XML", () =>
  expect(serialize(rows, "xml")).toContain("Steel &amp; &lt;coil&gt;"));
it("handles spreadsheet formulas and quotes", () => {
  const csv = serialize(rows, "csv");
  expect(csv).toContain("'=1+2");
  expect(csv).toContain('"""A"",B"');
});
it("retains zeros", () =>
  expect(flatten({ x: [0, null] })).toEqual([
    ["x.0", "0"],
    ["x.1", ""],
  ]));
it("rejects partial downloads", () =>
  expect(() => serialize(rows.slice(1), "xml")).toThrow());
it("reads chunked traces", async () => {
  const s = rows.map(line).join(""),
    received: number[] = [];
  const stream = new ReadableStream({
    start(controller) {
      for (const part of [s.slice(0, 22), s.slice(22)])
        controller.enqueue(new TextEncoder().encode(part));
      controller.close();
    },
  });
  await readRun(new Response(stream), (r) => received.push(r.length));
  expect(received).toEqual([1, 2, 3, 4, 5]);
});
it("rejects missing or reordered steps", async () => {
  for (const res of [
    new Response(line(rows[1])),
    new Response(line(rows[0])),
    new Response(null, { status: 422 }),
  ])
    await expect(readRun(res, () => {})).rejects.toThrow();
});

import { amount } from "./files";
it("keeps large cent strings and sign", () => {
  expect(amount("9007199254740993.07")).toBe("€9,007,199,254,740,993.07");
  expect(amount("-0.01")).toBe("−€0.01");
  expect(amount("0")).toBe("€0.00");
  expect(amount(null)).toBe("—");
});
it("rejects extra or malformed rows", async () => {
  for (const data of [
    [...rows, rows[0]],
    [{ ...rows[0], ms: "0" }, ...rows.slice(1)],
    [{ ...rows[0], basis: undefined }, ...rows.slice(1)],
  ])
    await expect(
      readRun(new Response(data.map(line).join("")), () => {}),
    ).rejects.toThrow();
});
it("rejects wrong order and unknown downloads", () => {
  expect(() => serialize([...rows].reverse(), "json")).toThrow();
  expect(() => serialize(rows, "doc")).toThrow();
});
it("distinguishes stale correction", async () => {
  await expect(
    readRun(new Response(null, { status: 409 }), () => {}),
  ).rejects.toThrow(/expired/);
});
