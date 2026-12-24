// 書いていない日の知らせを送る Lambda(infra の DiaryReminder)。30 分ごとに EventBridge が起こす。
// API(diary-api)は NAT の無い VPC の中にいてプッシュサービスへ届かないので、外へ出る所だけを VPC の外のこの関数に分ける。
// db には触れず、誰に送るかは API の `/internal/*` に尋ねる
import { GetParametersCommand, SSMClient } from "@aws-sdk/client-ssm";
import { remind } from "./remind.mjs";
import { signed } from "./sigv4.mjs";

const { AWS_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN, DIARY_API_URL, API_KEY_PARAMETER, VAPID_PARAMETER } = process.env;
const credentials = { accessKeyId: AWS_ACCESS_KEY_ID, secretAccessKey: AWS_SECRET_ACCESS_KEY, sessionToken: AWS_SESSION_TOKEN };
const ssm = new SSMClient({});

async function secrets() {
  const { Parameters } = await ssm.send(new GetParametersCommand({ Names: [API_KEY_PARAMETER, VAPID_PARAMETER], WithDecryption: true }));
  const found = Object.fromEntries(Parameters.map(({ Name, Value }) => [Name, Value]));
  for (const name of [API_KEY_PARAMETER, VAPID_PARAMETER]) if (!found[name]) throw new Error(`SSM の ${name} が無い`);
  return { apiKey: found[API_KEY_PARAMETER], vapid: JSON.parse(found[VAPID_PARAMETER]) };
}

export async function handler() {
  const { apiKey, vapid } = await secrets();
  const callApi = async (path, value) => {
    const url = `${DIARY_API_URL.replace(/\/+$/, "")}${path}`;
    const body = JSON.stringify(value);
    const headers = signed({ url, headers: { "content-type": "application/json", "x-diary-api-key": apiKey }, body, region: AWS_REGION, credentials });
    const response = await fetch(url, { method: "POST", headers, body, signal: AbortSignal.timeout(30_000) });
    if (!response.ok) throw new Error(`API の ${path} が ${response.status}`);
    return response.json();
  };
  return remind({ callApi, vapid });
}
