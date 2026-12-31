// 意味の近さで比べるための埋め込みを、画面のサーバーから Amazon Bedrock で作る。
// API の Lambda は外へ出る道の無い VPC にいて Bedrock に届かない(NAT やエンドポイントは月額が掛かる)ので、ここで作って API に渡す。
// 本文もベクトルもログに出さず、ベクトルはブラウザへ返さない
import { Sha256 } from "@aws-crypto/sha256-js";
import { defaultProvider } from "@aws-sdk/credential-provider-node";
import { SignatureV4 } from "@smithy/signature-v4";

// infra/lib/config.ts の embedding.modelId と同じ
const MODEL_ID = "cohere.embed-v4:0";
// data_access_logic/constants.py の EMBEDDING_MODEL と同じ。モデルか下の CONTEXT を変えたら、両方の末尾の番号を上げる
// (前の作り方のベクトルとは比べられないので、古い分が作り直される)
export const EMBEDDING_MODEL = `${MODEL_ID}/2`;
// 埋め込む文章の前に置く。「会社」のような一語だけだと、中身よりも短さの似た文章に近くなる
const CONTEXT = "今日の日記。";
// db/schema.py の EMBEDDING_DIMENSIONS
const DIMENSIONS = 1024;
const MAX_LETTERS = 8000;
const region = process.env.AWS_REGION ?? "ap-northeast-1";
const signer = new SignatureV4({ service: "bedrock", region, credentials: defaultProvider(), sha256: Sha256 });

/** `texts`(96 件まで)のベクトル。探す側の文章も、日記と同じ作り方で作る(日記から日記を探すのと同じ比べ方で済む) */
export async function embed(texts: string[]): Promise<number[][]> {
  const hostname = `bedrock-runtime.${region}.amazonaws.com`;
  // 署名は符号化した path で計算されるので、送る URL も同じ形にする
  const path = `/model/${encodeURIComponent(MODEL_ID)}/invoke`;
  const body = JSON.stringify({
    texts: texts.map((text) => CONTEXT + text.slice(0, MAX_LETTERS)),
    input_type: "search_document",
    output_dimension: DIMENSIONS,
    embedding_types: ["float"],
  });
  const signed = await signer.sign({
    method: "POST",
    protocol: "https:",
    hostname,
    path,
    headers: { host: hostname, "content-type": "application/json", accept: "application/json" },
    body,
  });
  const response = await fetch(`https://${hostname}${path}`, {
    method: "POST",
    // host は fetch が URL から付ける
    headers: Object.fromEntries(Object.entries(signed.headers).filter(([name]) => name.toLowerCase() !== "host")),
    body,
    cache: "no-store",
  });
  if (!response.ok) {
    // 応答の本文は、送った文章を含むことがあるので出さない。種類は見出しで分かる
    throw new Error(`Bedrock の埋め込みが ${response.status} ${response.headers.get("x-amzn-errortype") ?? ""} を返した`);
  }
  const vectors = ((await response.json()) as { embeddings: { float: number[][] } }).embeddings.float;
  if (vectors.length !== texts.length) throw new Error(`埋め込みの数が合わない(渡した ${texts.length} 件、返った ${vectors.length} 件)`);
  return vectors;
}
