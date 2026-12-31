// 画面のサーバーが Claude API を呼ぶときの認証。長く使える API キーはどこにも置かない。
// 手元では開発者のログイン(`ant auth login`)か環境変数を使い、AWS では Workload Identity Federation を使う:
// コンピュートロールで STS から短い身分証(JWT)をもらい、Claude の短いトークンに替える
import Anthropic from "@anthropic-ai/sdk";
import { defaultCredentials } from "@anthropic-ai/sdk/lib/credentials/credential-chain";
import { oidcFederationProvider } from "@anthropic-ai/sdk/lib/credentials/oidc-federation";
import { GetWebIdentityTokenCommand, STSClient } from "@aws-sdk/client-sts";
import { defaultProvider } from "@aws-sdk/credential-provider-node";
import { readParameter } from "@/lib/parameter";

const BASE_URL = "https://api.anthropic.com";
// infra/lib/config.ts の claude と同じ
const AUDIENCE = "https://api.anthropic.com";
const FEDERATION_PARAMETER = "/diary/anthropic/federation";
const region = process.env.AWS_REGION ?? "ap-northeast-1";
// 認証で詰まっても、コメントを書く時間(lib/aiComment.ts の DEADLINE_MS)を使い切らない
const AUTH_TIMEOUT_MS = 5_000;

/** Claude Console の「Workload identity」が決める ID。秘密ではない */
type Federation = {
  organizationId: string;
  federationRuleId: string;
  serviceAccountId: string;
  // 規則が二つ以上の workspace に効くときだけ要る
  workspaceId?: string;
};

let federated: Anthropic | undefined;

export async function claude(): Promise<Anthropic> {
  // SDK のログは、設定しだいで送った本文を出すので切る
  if (await hasOwnCredentials()) return new Anthropic({ logLevel: "off" });
  // もらったトークンは client が期限まで持つので、使い回す
  federated ??= new Anthropic({ logLevel: "off", baseURL: BASE_URL, credentials: exchange });
  return federated;
}

async function hasOwnCredentials(): Promise<boolean> {
  if (process.env.ANTHROPIC_API_KEY || process.env.ANTHROPIC_AUTH_TOKEN) return true;
  return (await defaultCredentials({ baseURL: BASE_URL, fetch })) !== null;
}

// 設定は替えるたびに読み直す。直した設定を建て直し無しで拾うため
async function exchange() {
  const federation = JSON.parse(await readParameter(FEDERATION_PARAMETER, region)) as Federation;
  return oidcFederationProvider({
    ...federation,
    identityTokenProvider: identityToken,
    baseURL: BASE_URL,
    fetch: (url, init) => fetch(url, { ...init, signal: AbortSignal.timeout(AUTH_TIMEOUT_MS) }),
  })();
}

async function identityToken(): Promise<string> {
  const sts = new STSClient({ region, credentials: defaultProvider() });
  const { WebIdentityToken } = await sts.send(
    new GetWebIdentityTokenCommand({ Audience: [AUDIENCE], SigningAlgorithm: "RS256", DurationSeconds: 300 }),
    { abortSignal: AbortSignal.timeout(AUTH_TIMEOUT_MS) },
  );
  if (!WebIdentityToken) throw new Error("STS が身分証を返さなかった");
  return WebIdentityToken;
}
