import assert from "node:assert/strict";
import { beforeEach, mock, test } from "node:test";
import { clearDrafts, loadDraft, saveDraft } from "../lib/draft.ts";

const DAY_MS = 24 * 60 * 60 * 1000;

/** ブラウザの localStorage の代わり */
class FakeStorage {
  items = new Map<string, string>();
  get length() {
    return this.items.size;
  }
  key(index: number) {
    return [...this.items.keys()][index] ?? null;
  }
  getItem(key: string) {
    return this.items.get(key) ?? null;
  }
  setItem(key: string, value: string) {
    this.items.set(key, value);
  }
  removeItem(key: string) {
    this.items.delete(key);
  }
}

let storage: FakeStorage;

beforeEach(() => {
  storage = new FakeStorage();
  Object.assign(globalThis, { window: { localStorage: storage } });
});

test("書きかけを欄ごとに読み戻す", () => {
  saveDraft("me", "diary", { text: "今日は" });
  saveDraft("me", "past", { text: "きのうは", day: "2026-12-20", time: "08:30" });

  assert.equal(loadDraft("me", "diary")?.text, "今日は");
  assert.deepEqual(loadDraft("me", "past"), { text: "きのうは", day: "2026-12-20", time: "08:30" });
});

test("本文が空になったら消す", () => {
  saveDraft("me", "diary", { text: "今日は" });
  saveDraft("me", "diary", { text: "" });

  assert.equal(loadDraft("me", "diary"), null);
  assert.equal(storage.length, 0);
});

test("別の人が開いたら、前の人の書きかけを見せずに消す", () => {
  saveDraft("me", "diary", { text: "今日は" });
  saveDraft("me", "past", { text: "きのうは" });

  assert.equal(loadDraft("other", "diary"), null);
  assert.equal(storage.length, 0);
});

test("サインアウトで消すのは書きかけだけ", () => {
  storage.setItem("unrelated", "残す");
  saveDraft("me", "diary", { text: "今日は" });
  saveDraft("me", "past", { text: "きのうは" });

  clearDrafts();

  assert.deepEqual([...storage.items.keys()], ["unrelated"]);
});

test("7 日たった書きかけは、どの欄を開いても消す", () => {
  mock.timers.enable({ apis: ["Date"], now: 0 });
  try {
    saveDraft("me", "diary", { text: "今日は" });
    mock.timers.setTime(7 * DAY_MS - 1);
    assert.equal(loadDraft("me", "diary")?.text, "今日は");
    mock.timers.setTime(7 * DAY_MS);
    assert.equal(loadDraft("me", "past"), null);
    assert.equal(storage.length, 0);
  } finally {
    mock.timers.reset();
  }
});

test("壊れた書きかけは無いものとして消す", () => {
  storage.setItem("diary-draft:me:diary", "{");

  assert.equal(loadDraft("me", "diary"), null);
  assert.equal(storage.length, 0);
});

test("localStorage が使えなくても止まらない", () => {
  const warn = mock.method(console, "warn", () => {});
  Object.assign(globalThis, {
    window: {
      get localStorage(): Storage {
        throw new Error("使えない");
      },
    },
  });

  saveDraft("me", "diary", { text: "今日は" });
  assert.equal(loadDraft("me", "diary"), null);
  clearDrafts();
  assert.equal(warn.mock.callCount(), 3);
  warn.mock.restore();
});
