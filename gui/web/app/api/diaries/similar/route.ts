import type { NextRequest } from "next/server";
import { authorize, callApiJson } from "@/lib/apiServer";
import { EMBEDDING_MODEL, embed } from "@/lib/embedding";
import { T } from "@/lib/text";

export const dynamic = "force-dynamic";

/** `{"text"}` に意味の近い日記。文章をここで埋め込み、比べるのは API に任せる */
export async function POST(request: NextRequest): Promise<Response> {
  const userId = await authorize(request);
  if (userId instanceof Response) return userId;
  const body: unknown = await request.json().catch(() => null);
  const text = typeof body === "object" && body !== null && "text" in body && typeof body.text === "string" ? body.text.trim() : "";
  if (!text) return Response.json({ detail: T.similar.textRequired }, { status: 422 });
  let embedding: number[];
  try {
    [embedding] = await embed([text]);
  } catch (e) {
    console.error(e instanceof Error ? e.message : String(e));
    return Response.json({ detail: T.similar.unavailable }, { status: 502 });
  }
  const found = await callApiJson(userId, "POST", "/api/embeddings/search", { model: EMBEDDING_MODEL, embedding, letters: [...text].length });
  if (!found.ok) {
    console.error(`ベクトルで探せない: API が ${found.status} を返した`);
    return Response.json({ detail: T.similar.unavailable }, { status: 502 });
  }
  return Response.json(await found.json());
}
