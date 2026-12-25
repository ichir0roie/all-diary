"use client";

import { Hub } from "aws-amplify/utils";
import { useEffect } from "react";
import { unsubscribe } from "@/lib/push";

/** サインアウトした端末には、その人への知らせを出さない(共用の端末に残さない)。ログインが切れただけなら出し続ける */
export default function PushCleanup() {
  useEffect(() => Hub.listen("auth", ({ payload }) => {
    if (payload.event === "signedOut") unsubscribe().catch((e) => console.warn("知らせの購読をやめられない", e));
  }), []);
  return null;
}
