// Web Push の要求を作る。中身の暗号(RFC 8291 の aes128gcm)と、送る側の証明(RFC 8292 の VAPID)。
// Lambda に依存を持ち込まないよう、node の crypto だけで書く。RFC の例と合うことを tests/webpush.test.mjs で確かめる
import { createCipheriv, createECDH, createPrivateKey, hkdfSync, randomBytes, sign } from "node:crypto";

const RECORD_SIZE = 4096;
// 仕様の上限は 24 時間
const VAPID_SECONDS = 12 * 60 * 60;

const decode = (text) => Buffer.from(text, "base64url");
const hkdf = (secret, salt, info, length) => Buffer.from(hkdfSync("sha256", secret, salt, info, length));

/** `payload` を、`{ p256dh, auth }` の端末だけが読める形にする。`salt` と `privateKey` は送るたびの使い捨てで、渡すのはテストだけ */
export function encrypt(payload, { p256dh, auth }, { salt = randomBytes(16), privateKey } = {}) {
  const sender = createECDH("prime256v1");
  if (privateKey) sender.setPrivateKey(privateKey);
  else sender.generateKeys();
  const senderKey = sender.getPublicKey();
  const deviceKey = decode(p256dh);

  const info = Buffer.concat([Buffer.from("WebPush: info\0"), deviceKey, senderKey]);
  const secret = hkdf(sender.computeSecret(deviceKey), decode(auth), info, 32);
  const key = hkdf(secret, salt, "Content-Encoding: aes128gcm\0", 16);
  const nonce = hkdf(secret, salt, "Content-Encoding: nonce\0", 12);

  const cipher = createCipheriv("aes-128-gcm", key, nonce);
  // 0x02 は最後の記録の印。一つの記録に収める
  const body = Buffer.concat([cipher.update(Buffer.concat([Buffer.from(payload), Buffer.from([2])])), cipher.final(), cipher.getAuthTag()]);
  const recordSize = Buffer.alloc(4);
  recordSize.writeUInt32BE(RECORD_SIZE);
  return Buffer.concat([salt, recordSize, Buffer.from([senderKey.length]), senderKey, body]);
}

/** VAPID の鍵(JWK)の公開鍵を、ブラウザの購読に渡す形(base64url の 65 バイト)にする */
export const publicKeyOf = ({ x, y }) => Buffer.concat([Buffer.from([4]), decode(x), decode(y)]).toString("base64url");

/** `endpoint` のプッシュサービスに、送るのが購読のときに渡した鍵の持ち主だと示す見出し。`contact` は、困ったときの連絡先(mailto: か https:) */
export function vapidAuthorization(endpoint, { contact, jwk }, now = Date.now()) {
  const part = (value) => Buffer.from(JSON.stringify(value)).toString("base64url");
  const claims = { aud: new URL(endpoint).origin, exp: Math.floor(now / 1000) + VAPID_SECONDS, sub: contact };
  const unsigned = `${part({ typ: "JWT", alg: "ES256" })}.${part(claims)}`;
  const signature = sign("sha256", Buffer.from(unsigned), { key: createPrivateKey({ key: jwk, format: "jwk" }), dsaEncoding: "ieee-p1363" });
  return `vapid t=${unsigned}.${signature.toString("base64url")}, k=${publicKeyOf(jwk)}`;
}
