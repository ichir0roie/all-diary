import assert from "node:assert/strict";
import { test } from "node:test";
import { byYear } from "../lib/diaryTable.ts";

test("新しい年から並べ、年の中は時刻の順にし、日記の無い年は飛ばす", () => {
  const times = ["2023-05-02T09:00:00+09:00", "2026-01-01T09:00:00+09:00", "2023-05-01T09:00:00+09:00"];

  assert.deepEqual(byYear(times.map((time) => ({ time }))), [
    { year: 2026, diaries: [{ time: times[1] }] },
    { year: 2023, diaries: [{ time: times[2] }, { time: times[0] }] },
  ]);
});

test("年は日本時間で分ける", () => {
  assert.equal(byYear([{ time: "2025-12-31T15:00:00Z" }])[0].year, 2026);
});
