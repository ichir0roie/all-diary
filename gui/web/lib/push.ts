import { deleteReminder, setReminder, type ReminderRecord } from "./api";

// 書いていない日の知らせ(Web Push)の、ブラウザの側。購読は端末ごとに一つ

/** iPhone・iPad では、ホーム画面に入れて開いたときだけ使える */
export const pushSupported = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

/** この端末の購読。まだ付けていなければ null */
export async function currentSubscription(): Promise<PushSubscription | null> {
  if (!pushSupported()) return null;
  const registration = await navigator.serviceWorker.getRegistration("/");
  return (await registration?.pushManager.getSubscription()) ?? null;
}

const store = (subscription: PushSubscription, remindAt: string): Promise<ReminderRecord> => {
  const { p256dh, auth } = subscription.toJSON().keys ?? {};
  return setReminder({ endpoint: subscription.endpoint, p256dh, auth, remind_at: remindAt });
};

/** この端末に知らせを付ける。許可を尋ねるので、ボタンを押した所から呼ぶ。許可されなければ null */
export async function turnOn(publicKey: string, remindAt: string): Promise<ReminderRecord | null> {
  if ((await Notification.requestPermission()) !== "granted") return null;
  await navigator.serviceWorker.register("/sw.js");
  const { pushManager } = await navigator.serviceWorker.ready;
  return store(await pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: publicKey }), remindAt);
}

export async function changeTime(remindAt: string): Promise<ReminderRecord | null> {
  const subscription = await currentSubscription();
  return subscription && store(subscription, remindAt);
}

export async function turnOff(reminderId: number): Promise<void> {
  await deleteReminder(reminderId);
  await unsubscribe();
}

/** 端末の側だけで購読をやめる。API に残った届け先は、次に送ったときに無いと分かって消える */
export async function unsubscribe(): Promise<void> {
  await (await currentSubscription())?.unsubscribe();
}
