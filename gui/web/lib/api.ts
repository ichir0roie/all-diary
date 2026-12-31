import { fetchAuthSession } from "aws-amplify/auth";
import { loginRequired } from "./auth";
import type { components } from "./openapi";

export type DiaryRecord = components["schemas"]["DiaryRecord"];
export type DaySpan = components["schemas"]["DaySpanForm"];
export type DiarySpan = components["schemas"]["DiarySpan"];
export type CommentRecord = components["schemas"]["CommentRecord"];
export type Imported = components["schemas"]["Imported"];
export type CsvKind = "diary" | "comment";
export type DeletedDiary = components["schemas"]["DeletedDiary"];
export type DeletedComment = components["schemas"]["DeletedComment"];
export type FutureDiaryRecord = components["schemas"]["FutureDiaryRecord"];
export type OnThisDayYear = components["schemas"]["OnThisDayYear"];
export type Habit = components["schemas"]["Habit"];
export type Reminders = components["schemas"]["Reminders"];
export type ReminderRecord = components["schemas"]["ReminderRecord"];
export type NearbyDiary = components["schemas"]["NearbyDiary"];
export type DiaryNote = components["schemas"]["DiaryNote"];
export type NearbyYear = components["schemas"]["NearbyYear"];
export type DayCount = components["schemas"]["DayCount"];
export type DiarySearch = components["schemas"]["DiarySearchForm"];
export type FoundDiaries = components["schemas"]["FoundDiaries"];
export type SimilarDiary = components["schemas"]["SimilarDiary"];
export type TagRecord = components["schemas"]["TagRecord"];
export type TagUsage = components["schemas"]["TagUsage"];
export type DeletedTag = components["schemas"]["DeletedTag"];

// 日記を書いたことを、書く欄の外(ナビの続いている日数)へ知らせる window のイベント
export const DIARY_WRITTEN = "diary-written";

export class ApiError extends Error {
  status: number;
  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
  }
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  // アクセストークン(1 時間)が切れていれば、更新のトークンで取り直してクッキーに置く。route handler はクッキーのトークンを確かめる
  if (loginRequired) await fetchAuthSession();
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      // 本文が JSON でないときは statusText のまま
    }
    throw new ApiError(response.status, detail);
  }
  return response;
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  return (await (await request(path, init)).json()) as T;
}

/** 日本時間の `startDate` から `endDate` まで(両端を含む。"YYYY-MM-DD")の日記を、コメント付きで返す。 */
export const listDiaries = (startDate: string, endDate: string) =>
  api<DiaryRecord[]>(`/api/diaries?${new URLSearchParams({ start_date: startDate, end_date: endDate })}`);

/** `spans` の範囲(日本時間の日付で両端を含む。100 個まで)ごとの日記を、頼んだ順に一度に読む */
export const listDiariesInSpans = (spans: DaySpan[]) =>
  api<DiarySpan[]>("/api/diaries/spans", { method: "POST", body: JSON.stringify({ spans }) });

/** `time`(ISO 8601)を省けば、時刻は API が書き込んだ時刻にする。今より後の時刻は API が断る */
export const commitDiary = async (text: string, time?: string) => {
  const diary = await api<DiaryRecord>("/api/diaries", { method: "POST", body: JSON.stringify({ text, time }) });
  window.dispatchEvent(new Event(DIARY_WRITTEN));
  return diary;
};

export const commitComment = (diaryId: number, text: string) =>
  api<CommentRecord>("/api/comments", { method: "POST", body: JSON.stringify({ diary_id: diaryId, text }) });

/** 投稿した日記への、Claude のコメント。画面に並ぶほかの日記も一緒に読ませる。保存はしない(app/api/diaries/[diaryId]/ai-comment) */
export const requestAiComment = (diaryId: number) => api<{ text: string }>(`/api/diaries/${diaryId}/ai-comment`, { method: "POST" });

export const updateDiary = (diaryId: number, text: string) =>
  api<DiaryRecord>(`/api/diaries/${diaryId}`, { method: "PATCH", body: JSON.stringify({ text }) });

/** 付いたコメントごと消す */
export const deleteDiary = (diaryId: number) => api<DeletedDiary>(`/api/diaries/${diaryId}`, { method: "DELETE" });

export const updateComment = (commentId: number, text: string) =>
  api<CommentRecord>(`/api/comments/${commentId}`, { method: "PATCH", body: JSON.stringify({ text }) });

export const deleteComment = (commentId: number) =>
  api<DeletedComment>(`/api/comments/${commentId}`, { method: "DELETE" });

/** `tagId` が null ならタグを外す */
export const setDiaryTag = (diaryId: number, tagId: number | null) =>
  api<DiaryRecord>(`/api/diaries/${diaryId}/tag`, { method: "PUT", body: JSON.stringify({ tag_id: tagId }) });

export const setCommentTag = (commentId: number, tagId: number | null) =>
  api<CommentRecord>(`/api/comments/${commentId}/tag`, { method: "PUT", body: JSON.stringify({ tag_id: tagId }) });

/** タグを名前の順に、付けた日記・コメントの数と */
export const listTags = () => api<TagUsage[]>("/api/tags");

/** `tagIds` のタグのどれかが、日記か、そのコメントに付いた日記と、本文にその名前が含まれる日記を、コメント付きで新しい順に */
export const listTaggedDiaries = (tagIds: number[]) =>
  api<DiaryRecord[]>(`/api/diaries/tagged?${new URLSearchParams(tagIds.map((id) => ["tag_id", String(id)]))}`);

/** 同じ名前のタグが既にあれば API が断る */
export const commitTag = (name: string) => api<TagRecord>("/api/tags", { method: "POST", body: JSON.stringify({ name }) });

export const updateTag = (tagId: number, name: string) =>
  api<TagRecord>(`/api/tags/${tagId}`, { method: "PATCH", body: JSON.stringify({ name }) });

/** 付いていた日記・コメントは消さず、タグ無しに戻す */
export const deleteTag = (tagId: number) => api<DeletedTag>(`/api/tags/${tagId}`, { method: "DELETE" });

/** `deliverOn`("YYYY-MM-DD"、日本時間)の 0 時に届く日記を送る。届くまで本文は読めない */
export const sendFutureDiary = (text: string, deliverOn: string) =>
  api<FutureDiaryRecord>("/api/future-diaries", { method: "POST", body: JSON.stringify({ text, deliver_on: deliverOn }) });

/** まだ届いていない日記の、届く時刻と書いた時刻(本文は無い) */
export const listFutureDiaries = () => api<FutureDiaryRecord[]>("/api/future-diaries");

/** `day` と同じ月日の前後 `aroundDays` 日の日記を、年ごとに新しい年から */
export const listOnThisDay = (day: string, aroundDays: number) =>
  api<OnThisDayYear[]>(`/api/on-this-day?${new URLSearchParams({ day, around_days: String(aroundDays) })}`);

/** `day` と同じ月日に近い日記を 6 件ずつ、その年から 3 年分、新しい年から。年の中は時刻の順。それぞれにいちばん似た日記を一件添える */
export const listNearbyDiaries = (day: string) => api<NearbyYear[]>(`/api/diaries/nearby?${new URLSearchParams({ day })}`);

/** 日ごとの日記の件数と文字数。書いた日だけ */
export const countDiariesByDay = () => api<DayCount[]>("/api/diary-counts");

/** 日記を続けて書いている日数と、書いた日 */
export const readHabit = () => api<Habit>("/api/habit");

/** 書いていない日の知らせを端末ごとに。`public_key` が null なら、API が知らせを用意していない */
export const listReminders = () => api<Reminders>("/api/reminders");

/** 端末(ブラウザの購読)に知らせを付ける。既に付いていれば時刻を変える */
export const setReminder = (reminder: { endpoint: string; p256dh?: string; auth?: string; remind_at: string }) =>
  api<ReminderRecord>("/api/reminders", { method: "PUT", body: JSON.stringify(reminder) });

export const deleteReminder = (reminderId: number) => request(`/api/reminders/${reminderId}`, { method: "DELETE" });

export const readDiary = (diaryId: number) => api<DiaryRecord>(`/api/diaries/${diaryId}`);

/** `words`(空白区切り)のどれもが本文かコメントに含まれる日記を、新しい順に */
export const searchDiaries = (search: DiarySearch, signal?: AbortSignal) =>
  api<FoundDiaries>("/api/diaries/search", { method: "POST", body: JSON.stringify(search), signal });

/** 日記一件に意味の近い日記(元の日記は除く)を、近い順に `limit` 件まで */
export const listSimilarDiaries = (diaryId: number, limit = 20) =>
  api<SimilarDiary[]>(`/api/diaries/${diaryId}/similar?${new URLSearchParams({ limit: String(limit) })}`);

/** 埋め込みの無い・古い日記を、新しいものから一回分だけ作り直す(app/api/embeddings/refresh) */
export const refreshEmbeddingBatch = () => api<{ refreshed: number; remaining: number }>("/api/embeddings/refresh", { method: "POST" });

let refreshing: Promise<number> | null = null;

/** 埋め込みを残らず作り直し、作り直した数を返す。前の呼び出しが済んでいなければ、それを待つ */
export function refreshEmbeddings(): Promise<number> {
  const refreshAll = async () => {
    let total = 0;
    for (let left = Infinity; ; ) {
      const { refreshed, remaining } = await refreshEmbeddingBatch();
      total += refreshed;
      if (remaining === 0 || remaining >= left) return total;
      left = remaining;
    }
  };
  refreshing ??= refreshAll().finally(() => (refreshing = null));
  return refreshing;
}

/** 文章に意味の近い日記を、近い順に。文章は画面のサーバーが埋め込む(app/api/diaries/similar) */
export const searchSimilarDiaries = (text: string, signal?: AbortSignal) =>
  api<SimilarDiary[]>("/api/diaries/similar", { method: "POST", body: JSON.stringify({ text }), signal });

export const importCsv = (kind: CsvKind, text: string) =>
  api<Imported>(`/api/csv/${kind}`, { method: "POST", body: JSON.stringify({ text }) });

export const exportCsv = async (kind: CsvKind) => (await request(`/api/csv/${kind}`)).blob();

export type LegacyDbSummary = components["schemas"]["LegacyDbSummary"];
export type LegacyUser = components["schemas"]["LegacyUser"];
export type LegacyImported = components["schemas"]["LegacyImported"];

const FILE_HEADERS = { "Content-Type": "application/octet-stream" };

/** 以前の SQLite の db ファイルに、誰の日記が何件あるか。ファイルは本文にそのまま載せる */
export const summarizeLegacyDb = (file: Blob) =>
  api<LegacyDbSummary>("/api/legacy-db/summary", { method: "POST", headers: FILE_HEADERS, body: file });

export const importLegacyDb = (file: Blob, sourceUserId: string) =>
  api<LegacyImported>(`/api/legacy-db/import?${new URLSearchParams({ source_user_id: sourceUserId })}`, {
    method: "POST",
    headers: FILE_HEADERS,
    body: file,
  });
