"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import ReminderPanel from "@/components/ReminderPanel";
import { readHabit, type Habit } from "@/lib/api";
import { addDays, slashDay, weekday } from "@/lib/date";
import { T } from "@/lib/text";

const WEEKS = 6;

/** 日記を書く習慣。続けて書いている日数・いちばん長く続いた日数・書いた日の数と、この 6 週間のうち書いた日。書いていない日の知らせもここで付ける */
export default function HabitPage() {
  const [habit, setHabit] = useState<Habit | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    readHabit()
      .then((found) => current && setHabit(found))
      .catch((e) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, []);

  return (
    <div className="habit-page">
      <h1>{T.habit.title}</h1>
      {error && <div className="status error">{T.cannotReachApi(error)}</div>}
      {habit === null && !error && <div className="status info">{T.loading}</div>}
      {habit && <Record habit={habit} />}
      <ReminderPanel />
    </div>
  );
}

function Record({ habit }: { habit: Habit }) {
  const note = habit.wrote_today ? T.habit.wroteToday : habit.streak > 0 ? T.habit.notYet : T.habit.start;
  // 今週の土曜までの 6 週間のうち、今日までの日
  const first = addDays(habit.today, -weekday(habit.today) - 7 * (WEEKS - 1));
  const days = Array.from({ length: 7 * WEEKS }, (_, i) => addDays(first, i)).filter((day) => day <= habit.today);
  const written = new Set(habit.recent_days);

  return (
    <>
      <dl className="habit-facts">
        <div>
          <dt>{T.habit.streak}</dt>
          <dd className="value">{T.habit.days(habit.streak)}</dd>
          <dd className="note">{note}</dd>
        </div>
        <div>
          <dt>{T.habit.longest}</dt>
          <dd className="value">{T.habit.days(habit.longest?.days ?? 0)}</dd>
          {habit.longest && (
            <dd className="note">{T.habit.period(slashDay(habit.longest.start_date), slashDay(habit.longest.end_date))}</dd>
          )}
        </div>
        <div>
          <dt>{T.habit.writtenDays}</dt>
          <dd className="value">{T.habit.days(habit.written_days)}</dd>
        </div>
      </dl>
      <h2>{T.habit.recent}</h2>
      <div className="habit-days">
        {T.diary.weekdays.map((name) => (
          <span key={name} className="weekday">{name}</span>
        ))}
        {days.map((day) => (
          <Link
            key={day}
            href={`/?${new URLSearchParams({ day })}`}
            className={`${written.has(day) ? "written" : ""} ${day === habit.today ? "today" : ""}`}
            title={T.habit.day(slashDay(day), written.has(day))}
            aria-label={T.habit.day(slashDay(day), written.has(day))}
          >
            {Number(day.slice(8))}
          </Link>
        ))}
      </div>
    </>
  );
}
