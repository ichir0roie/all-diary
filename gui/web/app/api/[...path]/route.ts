import type { NextRequest } from "next/server";
import { authorize, callApi, encodeQuery } from "@/lib/apiServer";

export const dynamic = "force-dynamic";

const REQUEST_HEADERS = ["content-type", "accept"];
const RESPONSE_HEADERS = ["content-type", "location", "content-disposition"];

async function forward(request: NextRequest, context: { params: Promise<{ path: string[] }> }): Promise<Response> {
  const userId = await authorize(request);
  if (userId instanceof Response) return userId;
  const { path } = await context.params;
  const headers = new Headers();
  for (const name of REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  const upstream = await callApi(
    userId,
    request.method,
    `/api/${path.map(encodeURIComponent).join("/")}${encodeQuery(request.nextUrl.searchParams)}`,
    { headers, body: hasBody ? new Uint8Array(await request.arrayBuffer()) : undefined },
  );
  // 人ごとの応答なので、途中の CDN にもブラウザにも貯めさせない(ほかの人に出してしまう)
  const responseHeaders = new Headers({ "cache-control": "no-store" });
  for (const name of RESPONSE_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
}

export { forward as GET, forward as POST, forward as PATCH, forward as PUT, forward as DELETE };
