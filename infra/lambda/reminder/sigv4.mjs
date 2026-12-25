// Lambda の関数 URL(AWS_IAM)を呼ぶ署名(SigV4)。問い合わせの無い POST だけに使う
import { createHash, createHmac } from "node:crypto";

const sha256 = (text) => createHash("sha256").update(text).digest("hex");
const hmac = (key, text) => createHmac("sha256", key).update(text).digest();

/** `headers` に署名を足して返す。`credentials` は Lambda の実行ロールの一時的な鍵 */
export function signed({ url, headers, body, region, credentials }, now = new Date()) {
  const { host, pathname } = new URL(url);
  const time = now.toISOString().replace(/[-:]|\.\d{3}/g, "");
  const all = { ...headers, host, "x-amz-date": time, "x-amz-security-token": credentials.sessionToken, "x-amz-content-sha256": sha256(body) };
  const names = Object.keys(all).sort();
  const canonical = ["POST", pathname, "", ...names.map((name) => `${name}:${all[name]}`), "", names.join(";"), sha256(body)].join("\n");
  const scope = `${time.slice(0, 8)}/${region}/lambda/aws4_request`;
  const key = [time.slice(0, 8), region, "lambda", "aws4_request"].reduce(hmac, `AWS4${credentials.secretAccessKey}`);
  const signature = hmac(key, ["AWS4-HMAC-SHA256", time, scope, sha256(canonical)].join("\n")).toString("hex");
  // host は fetch が URL から付ける
  const { host: _host, ...sent } = all;
  return {
    ...sent,
    authorization: `AWS4-HMAC-SHA256 Credential=${credentials.accessKeyId}/${scope}, SignedHeaders=${names.join(";")}, Signature=${signature}`,
  };
}
