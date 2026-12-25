import assert from "node:assert/strict";
import { createPublicKey, generateKeyPairSync, verify } from "node:crypto";
import { mock, test } from "node:test";
import { message, remind, restOfDay } from "../lambda/reminder/remind.mjs";
import { signed } from "../lambda/reminder/sigv4.mjs";
import { encrypt, publicKeyOf, vapidAuthorization } from "../lambda/reminder/webpush.mjs";

// RFC 8291 の 5 節に載っている例。公開されている値で、秘密ではない
const DEVICE = {
  p256dh: "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4",
  auth: "BTBZMqHH6r4Tts7J_aSIgg",
};
const VAPID = { contact: "mailto:me@example.com", jwk: generateKeyPairSync("ec", { namedCurve: "P-256" }).privateKey.export({ format: "jwk" }) };
const NOW = Date.parse("2026-12-24T21:00:00+09:00");

test("中身の暗号が RFC 8291 の例と合う", () => {
  const body = encrypt("When I grow up, I want to be a watermelon", DEVICE, {
    salt: Buffer.from("DGv6ra1nlYgDCS1FRnbzlw", "base64url"),
    privateKey: Buffer.from("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw", "base64url"),
  });

  assert.equal(body.toString("base64url"),
    "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_"
    + "yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN");
});

test("VAPID の見出しは、添えた公開鍵で確かめられる", () => {
  const [, token, key] = /^vapid t=(.+), k=(.+)$/.exec(vapidAuthorization("https://push.example.com/abc", VAPID, NOW));
  const [head, claims, signature] = token.split(".");
  const publicKey = createPublicKey({ key: { kty: "EC", crv: "P-256", x: VAPID.jwk.x, y: VAPID.jwk.y }, format: "jwk" });

  assert.equal(key, publicKeyOf(VAPID.jwk));
  assert.equal(Buffer.from(key, "base64url").length, 65);
  assert.ok(verify("sha256", Buffer.from(`${head}.${claims}`), { key: publicKey, dsaEncoding: "ieee-p1363" }, Buffer.from(signature, "base64url")));
  assert.deepEqual(JSON.parse(Buffer.from(claims, "base64url").toString()),
    { aud: "https://push.example.com", exp: NOW / 1000 + 12 * 60 * 60, sub: VAPID.contact });
});

test("関数 URL の署名が、画面のサーバーの使う @smithy/signature-v4 と合う", () => {
  // authorization は、同じ値を @smithy/signature-v4 に渡して得たもの
  const headers = signed({
    url: "https://example.lambda-url.us-east-1.on.aws/internal/reminders/claim",
    headers: { "content-type": "application/json", "x-diary-api-key": "k" },
    body: JSON.stringify({ a: "日" }),
    region: "us-east-1",
    credentials: { accessKeyId: "AKIDEXAMPLE", secretAccessKey: "secretexample", sessionToken: "tokenexample" },
  }, new Date("2026-12-24T12:00:00Z"));

  assert.equal(headers.authorization, "AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/20261224/us-east-1/lambda/aws4_request, "
    + "SignedHeaders=content-type;host;x-amz-content-sha256;x-amz-date;x-amz-security-token;x-diary-api-key, "
    + "Signature=91e2251e12e6fcded3f701489123881025a61874a020fce0ed3844794767e46c");
  assert.equal("host" in headers, false);
});

test("日本時間の今日の残り", () => {
  assert.equal(restOfDay(NOW), 3 * 60 * 60);
  assert.equal(restOfDay(Date.parse("2026-12-24T00:00:00+09:00")), 24 * 60 * 60);
});

test("引き取った端末へ送り、もう無い端末は消し、送れない端末があっても止まらない", async () => {
  const answers = { "https://push.example.com/ok": 201, "https://push.example.com/gone": 410, "https://push.example.com/busy": 503 };
  const sent = [];
  const fetched = mock.method(globalThis, "fetch", async (url, init) => {
    sent.push([url, init]);
    if (!(url in answers)) throw new TypeError("fetch failed");
    return new Response(null, { status: answers[url] });
  });
  const due = [...Object.keys(answers), "https://push.example.com/unreachable"].map((endpoint) => ({ ...DEVICE, endpoint, streak: 3 }));
  const calls = [];
  const callApi = async (path, value) => {
    calls.push([path, value]);
    return path === "/internal/reminders/claim" ? due : {};
  };
  const logged = [];
  const log = { info: (line) => logged.push(line), warn: (line) => logged.push(line) };

  const summary = await remind({ callApi, vapid: VAPID, now: NOW, log });
  fetched.mock.restore();

  assert.deepEqual(summary, { due: 4, sent: 1, gone: 1 });
  assert.deepEqual(calls, [["/internal/reminders/claim", {}], ["/internal/reminders/forget", { endpoints: ["https://push.example.com/gone"] }]]);
  assert.equal(sent.length, 4);
  assert.equal(sent[0][1].headers.ttl, String(3 * 60 * 60));
  assert.ok(logged.every((line) => !/\/(ok|gone|busy|unreachable)/.test(line)), "届け先の URL をログに出さない");
});

test("続いていなければ、続いた日数を言わない", () => {
  assert.match(message(12).body, /12-day/);
  assert.doesNotMatch(message(0).body, /0/);
});
