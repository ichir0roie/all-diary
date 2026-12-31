import type { NextRequest } from "next/server";
import { authorize, callApiJson } from "@/lib/apiServer";
import { EMBEDDING_MODEL, embed } from "@/lib/embedding";
import type { components } from "@/lib/openapi";
import { T } from "@/lib/text";

export const dynamic = "force-dynamic";

type StaleDiaries = components["schemas"]["StaleDiaries"];

/** 埋め込みの無い・古い日記のうち、新しいものから一回分(API が決める件数)を作り直し、残りの数を返す。
 * 初めは全部の日記が残っているので、画面が残りの無くなるまで繰り返し呼ぶ(Amplify は長い要求を切るので、一回を短くする) */
export async function POST(request: NextRequest): Promise<Response> {
  const userId = await authorize(request);
  if (userId instanceof Response) return userId;
  const listed = await callApiJson(userId, "POST", "/api/embeddings/stale", {});
  if (!listed.ok) {
    console.error(`埋め込みの古い日記を読めない: API が ${listed.status} を返した`);
    return Response.json({ detail: T.similar.unavailable }, { status: 502 });
  }
  const stale = (await listed.json()) as StaleDiaries;
  if (stale.diaries.length === 0) return Response.json({ refreshed: 0, remaining: 0 });
  let vectors: number[][];
  try {
    vectors = await embed(stale.diaries.map((diary) => diary.text), "search_document");
  } catch (e) {
    console.error(e instanceof Error ? e.message : String(e));
    return Response.json({ detail: T.similar.unavailable }, { status: 502 });
  }
  const stored = await callApiJson(userId, "PUT", "/api/embeddings", {
    model: EMBEDDING_MODEL,
    embeddings: stale.diaries.map((diary, i) => ({ diary_id: diary.diary_id, source_hash: diary.source_hash, embedding: vectors[i] })),
  });
  // 断りの応答は渡したベクトルを写していることがあるので、そのままは返さない
  if (!stored.ok) {
    console.error(`埋め込みを書けない: API が ${stored.status} を返した`);
    return Response.json({ detail: T.similar.unavailable }, { status: 502 });
  }
  return Response.json({ refreshed: stale.diaries.length, remaining: stale.total - stale.diaries.length });
}
