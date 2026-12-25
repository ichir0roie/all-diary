// 書きかけの日記。投稿する前に画面を閉じたり、通信が切れたり、ログインが切れたりしても続きから書けるよう、この端末の localStorage に置く。
// 本文は日記と同じ重さの私的な記録なので、投稿したら消し、共用の端末にも残りにくくする:
// サインアウトで消し(components/Nav.tsx)、別の人が開いたら前の人の分を消し、古くなったものは読まずに消す

const PREFIX = "diary-draft:";
const KEEP_MS = 7 * 24 * 60 * 60 * 1000;

/** 書いている欄。日記の画面と、過去の日に書き足す画面 */
export type DraftPlace = "diary" | "past";
/** `day` と `time` は、過去の日に書き足す画面で選んだ日付と時刻 */
export type Draft = { text: string; day?: string; time?: string };
type Stored = Draft & { savedAt: number };

const keyOf = (userId: string, place: DraftPlace) => `${PREFIX}${userId}:${place}`;

/** localStorage は、ブラウザの設定で使えなかったり、いっぱいで書けなかったりする。書きかけが残らないだけで、書くことと投稿は止めない */
function withStorage<T>(action: (storage: Storage) => T): T | null {
  try {
    return action(window.localStorage);
  } catch (e) {
    console.warn("書きかけの日記を端末に置けない", e);
    return null;
  }
}

function parse(raw: string | null): Stored | null {
  if (raw === null) return null;
  try {
    const value = JSON.parse(raw);
    return typeof value?.text === "string" && typeof value.savedAt === "number" ? value : null;
  } catch {
    return null;
  }
}

const isLive = (draft: Stored | null): draft is Stored => draft !== null && Date.now() - draft.savedAt < KEEP_MS;

const draftKeys = (storage: Storage) =>
  Array.from({ length: storage.length }, (_, i) => storage.key(i)).filter((key): key is string => key?.startsWith(PREFIX) ?? false);

/** `userId` の人の書きかけ。ほかの人の書きかけと、古くなった書きかけは、ここで消す */
export function loadDraft(userId: string, place: DraftPlace): Draft | null {
  return withStorage((storage) => {
    for (const key of draftKeys(storage)) {
      if (!key.startsWith(`${PREFIX}${userId}:`) || !isLive(parse(storage.getItem(key)))) storage.removeItem(key);
    }
    const stored = parse(storage.getItem(keyOf(userId, place)));
    return stored && { text: stored.text, day: stored.day, time: stored.time };
  });
}

/** 本文が空になったら(投稿した・全部消した)、書きかけも消す */
export function saveDraft(userId: string, place: DraftPlace, draft: Draft): void {
  withStorage((storage) => {
    if (draft.text.trim() === "") storage.removeItem(keyOf(userId, place));
    else storage.setItem(keyOf(userId, place), JSON.stringify({ ...draft, savedAt: Date.now() } satisfies Stored));
  });
}

export function clearDrafts(): void {
  withStorage((storage) => draftKeys(storage).forEach((key) => storage.removeItem(key)));
}
