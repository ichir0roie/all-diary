"use client";

import { useEffect, useState } from "react";
import { listReminders, type ReminderRecord } from "@/lib/api";
import { changeTime, currentSubscription, pushSupported, turnOff, turnOn } from "@/lib/push";
import { T } from "@/lib/text";

// 知らせを送る側(infra の DiaryReminder)が見に行く間隔に合わせ、30 分ごとの時刻から選ぶ
const TIMES = Array.from({ length: 48 }, (_, i) => `${String(Math.floor(i / 2)).padStart(2, "0")}:${i % 2 === 0 ? "00" : "30"}`);
const DEFAULT_TIME = "21:00";

/** 今日まだ日記を書いていないとき、決めた時刻にこの端末へ知らせる設定 */
export default function ReminderPanel() {
  // undefined は読み込み中。null は、この API が知らせを用意していない
  const [publicKey, setPublicKey] = useState<string | null | undefined>(undefined);
  const [reminder, setReminder] = useState<ReminderRecord | null>(null);
  const [time, setTime] = useState(DEFAULT_TIME);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    Promise.all([listReminders(), currentSubscription()])
      .then(([found, subscription]) => {
        if (!current) return;
        const mine = found.reminders.find(({ endpoint }) => endpoint === subscription?.endpoint) ?? null;
        setPublicKey(found.public_key);
        setReminder(mine);
        if (mine) setTime(mine.remind_at.slice(0, 5));
      })
      .catch((e) => current && setError(T.cannotReachApi(e.message)));
    return () => {
      current = false;
    };
  }, []);

  const run = async (action: () => Promise<ReminderRecord | null>) => {
    setBusy(true);
    setError(null);
    try {
      setReminder(await action());
    } catch (e) {
      setError(T.reminder.failed(e instanceof Error ? e.message : String(e)));
    } finally {
      setBusy(false);
    }
  };

  const start = (key: string) =>
    run(async () => {
      const added = await turnOn(key, time);
      if (added === null) setError(T.reminder.denied);
      return added;
    });

  const pickTime = (next: string) => {
    setTime(next);
    if (reminder) run(() => changeTime(next));
  };

  return (
    <section>
      <h2>{T.reminder.title}</h2>
      {publicKey === undefined && !error && <div className="status info">{T.loading}</div>}
      {publicKey === null && <p className="hint">{T.reminder.notSetUp}</p>}
      {publicKey && !pushSupported() && <p className="hint">{T.reminder.unsupported}</p>}
      {publicKey && pushSupported() && (
        <>
          <p className="hint">{T.reminder.hint}</p>
          <div className="toolbar">
            <label className="inline-field">
              {T.reminder.at}
              <select value={time} disabled={busy} onChange={(e) => pickTime(e.target.value)}>
                {TIMES.map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
            {reminder ? (
              <button type="button" disabled={busy} onClick={() => run(() => turnOff(reminder.id).then(() => null))}>
                {T.reminder.turnOff}
              </button>
            ) : (
              <button type="button" className="primary" disabled={busy} onClick={() => start(publicKey)}>
                {T.reminder.turnOn}
              </button>
            )}
          </div>
          {reminder && <div className="status ok">{T.reminder.on(time)}</div>}
        </>
      )}
      {error && <div className="status error">{error}</div>}
    </section>
  );
}
