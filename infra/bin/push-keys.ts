// 書いていない日の知らせ(Web Push)に要る秘密を作り、SSM に置く。一度だけ、AWS CLI の使える手元で動かす:
//   npx tsx bin/push-keys.ts mailto:<連絡先のメールアドレス>
// 連絡先は、送り方に困ったプッシュサービスが知らせてくる先(VAPID の sub)。値は画面に出さない。
// 鍵を替えると、それまでに知らせを付けた端末は付け直しになるので、既にあれば上書きせずに止まる
import { execFileSync } from "node:child_process";
import { generateKeyPairSync, randomBytes } from "node:crypto";
import { apiKeyParameter, push } from "../lib/config.js";
import { publicKeyOf } from "../lambda/reminder/webpush.mjs";

const contact = process.argv[2] ?? "";
if (!/^(mailto:.+@.+|https:\/\/.+)$/.test(contact)) {
  console.error("使い方: npx tsx bin/push-keys.ts mailto:<メールアドレス>");
  process.exit(1);
}

function put(name: string, type: "String" | "SecureString", value: string): void {
  execFileSync("aws", ["ssm", "put-parameter", "--name", name, "--type", type, "--value", value], { stdio: ["ignore", "ignore", "inherit"] });
  console.log(`${name} を置いた`);
}

const jwk = generateKeyPairSync("ec", { namedCurve: "P-256" }).privateKey.export({ format: "jwk" });
put(push.vapidParameter, "SecureString", JSON.stringify({ contact, jwk }));
put(apiKeyParameter("reminder"), "SecureString", randomBytes(32).toString("hex"));
// infra は公開鍵があれば知らせを建てるので、ほかがそろってから最後に置く
put(push.publicKeyParameter, "String", publicKeyOf(jwk as { x: string; y: string }));
