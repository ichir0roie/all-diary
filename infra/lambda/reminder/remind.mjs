import { encrypt, vapidAuthorization } from "./webpush.mjs";

const DAY_SECONDS = 24 * 60 * 60;
const JST_OFFSET_SECONDS = 9 * 60 * 60;

/** 端末に出す知らせ。画面と同じく英語。日記の本文は入れない */
export const message = (streak) => ({
  title: "Write today's diary",
  body: streak > 0 ? `Keep your ${streak}-day streak going.` : "Even one line is enough.",
});

/** 日本時間の今日の残りの秒数。端末が切れている間に日をまたいだら、もう出さない */
export const restOfDay = (now) => DAY_SECONDS - ((Math.floor(now / 1000) + JST_OFFSET_SECONDS) % DAY_SECONDS);

/** 今送る知らせを API から引き取り(`callApi`)、プッシュサービスへ送る。もう無い端末は API から消す */
export async function remind({ callApi, vapid, now = Date.now(), log = console }) {
  const due = await callApi("/internal/reminders/claim", {});
  const results = await Promise.all(due.map(async (device) => {
    // 届け先の URL は、それだけで知らせを送れる鍵のようなものなので、ログにはホストだけを出す
    const { host } = new URL(device.endpoint);
    try {
      const response = await fetch(device.endpoint, {
        method: "POST",
        headers: {
          authorization: vapidAuthorization(device.endpoint, vapid, now),
          "content-encoding": "aes128gcm",
          "content-type": "application/octet-stream",
          ttl: String(restOfDay(now)),
          topic: "diary-reminder",
          urgency: "high",
        },
        body: encrypt(JSON.stringify(message(device.streak)), device),
        signal: AbortSignal.timeout(10_000),
      });
      if (!response.ok) log.warn(`${host} が断った: ${response.status} ${(await response.text()).slice(0, 200)}`);
      return { endpoint: device.endpoint, sent: response.ok, gone: response.status === 404 || response.status === 410 };
    } catch (error) {
      log.warn(`${host} に送れない: ${error}`);
      return { endpoint: device.endpoint, sent: false, gone: false };
    }
  }));
  const gone = results.filter((result) => result.gone).map((result) => result.endpoint);
  if (gone.length > 0) await callApi("/internal/reminders/forget", { endpoints: gone });
  const summary = { due: due.length, sent: results.filter((result) => result.sent).length, gone: gone.length };
  log.info(JSON.stringify(summary));
  return summary;
}
