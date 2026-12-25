"use client";

import { useEffect, useState } from "react";
import { DIARY_WRITTEN, readHabit, type Habit } from "@/lib/api";
import { T } from "@/lib/text";

/** ナビに添える、日記を続けて書いている日数。日記を書いたら数え直す。続いていないとき・読めないときは出さない */
export default function StreakBadge() {
  const [habit, setHabit] = useState<Habit | null>(null);

  useEffect(() => {
    let current = true;
    const load = () =>
      readHabit()
        .then((found) => current && setHabit(found))
        .catch(() => current && setHabit(null));
    load();
    window.addEventListener(DIARY_WRITTEN, load);
    return () => {
      current = false;
      window.removeEventListener(DIARY_WRITTEN, load);
    };
  }, []);

  if (habit === null || habit.streak === 0) return null;
  return (
    <span className={`streak-badge ${habit.wrote_today ? "done" : ""}`} title={T.habit.badge(habit.streak, habit.wrote_today)}>
      {habit.streak}
    </span>
  );
}
