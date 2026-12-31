"use client";

import Link from "next/link";
import type { DayCount, Habit } from "@/lib/api";
import { addDays, weekday } from "@/lib/date";
import { levelOf, thresholds } from "@/lib/heatmap";
import { T } from "@/lib/text";

// 横の欄の幅に収まる週の数
const WEEKS = 20;

type Props = {
  habit: Habit;
  counts: DayCount[];
  onPick: (day: string) => void;
};

/** 続けて書いている日数と、この数か月に書いた日。日を押すとその日の近くを表に出す */
export default function HabitPanel({ habit, counts, onPick }: Props) {
  const { today } = habit;
  const byDay = new Map(counts.map((count) => [count.day, count]));
  const bounds = thresholds(counts, "diaries");
  const first = addDays(today, -weekday(today) - (WEEKS - 1) * 7);
  const days: string[] = [];
  for (let day = first; day <= today; day = addDays(day, 1)) days.push(day);

  return (
    <section className="side-panel">
      <h2><Link href="/habit">{T.habit.title}</Link></h2>
      <div className="habit-current">
        <strong>{T.habit.days(habit.streak)}</strong>
        <span className="note">{habit.wrote_today ? T.habit.wroteToday : habit.streak > 0 ? T.habit.notYet : T.habit.start}</span>
      </div>
      <dl className="habit-stats">
        <div><dt>{T.habit.longest}</dt><dd>{T.habit.days(habit.longest?.days ?? 0)}</dd></div>
        <div><dt>{T.habit.writtenDays}</dt><dd>{T.habit.days(habit.written_days)}</dd></div>
      </dl>
      <div className="heatmap recent-days">
        {days.map((day) => {
          const count = byDay.get(day);
          const label = T.heatmap.cell(day, count?.diaries ?? 0, count?.chars ?? 0);
          return (
            <button
              key={day}
              type="button"
              className={`cell level-${levelOf(count?.diaries ?? 0, bounds)}${day === today ? " today" : ""}`}
              title={label}
              aria-label={label}
              onClick={() => onPick(day)}
            />
          );
        })}
      </div>
    </section>
  );
}
