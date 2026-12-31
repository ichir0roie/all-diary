import type { NextRequest } from "next/server";
import { writeAiComment } from "@/lib/aiComment";
import type { DiaryRecord, Habit, NearbyYear, SimilarDiary } from "@/lib/api";
import { authorize, callApi } from "@/lib/apiServer";
import { today } from "@/lib/date";
import { SIMILAR_COUNT } from "@/lib/diaryTable";
import { T } from "@/lib/text";

export const dynamic = "force-dynamic";

const unavailable = () => Response.json({ detail: T.aiComment.unavailable }, { status: 502 });

/** 投稿した日記への、Claude のコメント `{"text"}`。画面に並ぶのと同じ日記を読んで添え、結果は保存しない。
 * 他の人の日記・まだ届いていない日記は、読む所で API が 404 にする */
export async function POST(request: NextRequest, context: { params: Promise<{ diaryId: string }> }): Promise<Response> {
  const userId = await authorize(request);
  if (userId instanceof Response) return userId;
  const { diaryId } = await context.params;
  if (!/^\d+$/.test(diaryId)) return Response.json({ detail: T.aiComment.unavailable }, { status: 404 });
  const read = await callApi(userId, "GET", `/api/diaries/${diaryId}`);
  if (!read.ok) {
    console.error(`AI のコメントを付ける日記を読めない: API が ${read.status} を返した`);
    return read.status === 404 ? Response.json({ detail: T.aiComment.unavailable }, { status: 404 }) : unavailable();
  }
  const posted = (await read.json()) as DiaryRecord;
  try {
    // API は同時に 3 つまでしか動かないので、画面の読み込みとぶつからないよう順に読む
    const shown = await shownBeside(userId, posted.id);
    const habit = await readJson<Habit>(userId, "/api/habit");
    return Response.json({ text: await writeAiComment(posted, shown, habit) }, { headers: { "cache-control": "no-store" } });
  } catch (e) {
    // AWS の誤りは文言が空のことがあり、種類は name にだけ入る
    console.error(`AI のコメントを作れない: ${e instanceof Error ? `${e.name}: ${e.message}` : String(e)}`);
    return unavailable();
  }
}

/** 投稿したあとの表に並ぶ、ほかの日記(app/page.tsx の onPosted と同じ選び方)。似た日記か、無ければ今日に近い日記 */
async function shownBeside(userId: string, diaryId: number): Promise<DiaryRecord[]> {
  const similar = await readJson<SimilarDiary[]>(userId, `/api/diaries/${diaryId}/similar?limit=${SIMILAR_COUNT}`);
  if (similar?.length) return similar.map(({ diary }) => diary);
  const nearby = await readJson<NearbyYear[]>(userId, `/api/diaries/nearby?day=${today()}`);
  return (nearby ?? []).flatMap((year) => year.diaries.map(({ diary }) => diary)).filter((diary) => diary.id !== diaryId);
}

/** 読めなければ null。添える材料が欠けても、コメントは書ける */
async function readJson<R>(userId: string, path: string): Promise<R | null> {
  const response = await callApi(userId, "GET", path);
  if (response.ok) return (await response.json()) as R;
  console.error(`AI のコメントに添える分を読めない: API が ${response.status} を返した`);
  return null;
}
