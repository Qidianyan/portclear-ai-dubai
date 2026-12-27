import { test, expect } from "vitest";
import { returns } from "./roi";
import { seal, openFile } from "./vault";
test("Capacity excludes carbon", () => {
  expect(returns(40, 20, 45, 600, 0)).toEqual({
    hours: 800 / 60,
    value: 600,
    net: 0,
    roi: 0,
    threshold: 40,
  });
  expect(returns(60, 20, 45, 600, 0)?.net).toBe(300);
  expect(returns(40, 20, 45, 600, 5)?.threshold).toBe(54);
  expect(returns(40, 20, 45, 600, 20)?.threshold).toBeNull();
  expect(returns(40, 20, 45, 600, 21)).toBeNull();
  expect(returns(40, 20, 45, 0, 0)).toBeNull();
});
test("Authenticated envelope", async () => {
  const data = { test: "roundtrip", amount: "0.00" },
    pass = "synthetic demo pass";
  const a = await seal(data, pass);
  expect(await openFile(a, pass)).toEqual(data);
  await expect(openFile(a, pass + "!")).rejects.toThrow();
  await expect(
    openFile(
      { ...a, data: (a.data[0] === "A" ? "B" : "A") + a.data.slice(1) },
      pass,
    ),
  ).rejects.toThrow();
  await expect(seal(data, "short")).rejects.toThrow();
});
