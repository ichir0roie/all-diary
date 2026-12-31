import assert from "node:assert/strict";
import { test } from "node:test";
import { elapsed } from "../lib/date.ts";

test("経った長さは、満ちた一番大きな単位で数える", () => {
  assert.deepEqual(elapsed("2026-12-31", "2026-12-31"), { unit: "day", count: 0 });
  assert.deepEqual(elapsed("2026-12-01", "2026-12-31"), { unit: "day", count: 30 });
  assert.deepEqual(elapsed("2026-11-30", "2026-12-31"), { unit: "month", count: 1 });
  assert.deepEqual(elapsed("2026-01-31", "2026-12-31"), { unit: "month", count: 11 });
  assert.deepEqual(elapsed("2025-12-31", "2026-12-31"), { unit: "year", count: 1 });
  assert.deepEqual(elapsed("2016-01-01", "2026-12-31"), { unit: "year", count: 10 });
});

test("年と月をまたいでも、満ちていなければ繰り上げない", () => {
  assert.deepEqual(elapsed("2025-12-31", "2026-01-01"), { unit: "day", count: 1 });
  assert.deepEqual(elapsed("2024-12-31", "2026-12-30"), { unit: "year", count: 1 });
});
