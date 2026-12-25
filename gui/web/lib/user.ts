import { createContext, useContext } from "react";

/** 画面を使っている人。ログインしていれば Cognito の sub(components/AuthGate.tsx が入れる)、ログインを掛けない手元では "local"。
 * 端末に置くものを人ごとに分けるためだけに使う。誰の日記かは、API へ流す route handler がトークンを確かめて決める */
export const UserIdContext = createContext("local");

export const useUserId = () => useContext(UserIdContext);
