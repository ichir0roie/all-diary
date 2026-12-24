// 書いていない日の知らせを受けて出す Service Worker。知らせを付けた端末でだけ登録する(lib/push.ts)。
// 中身({ title, body })は infra/lambda/reminder が作り、この端末だけが読める形で届く

self.addEventListener("push", (event) => {
  const { title, body } = event.data.json();
  // 届いたのに何も出さないと、Safari は知らせの許可を取り消すので、必ず出す。同じ tag の古い知らせは置き換わる
  event.waitUntil(self.registration.showNotification(title, { body, tag: "diary-reminder", icon: "/icon-192.png" }));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil((async () => {
    const [opened] = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    await (opened ? opened.focus() : self.clients.openWindow("/"));
  })());
});
