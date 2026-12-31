import { GetParameterCommand, SSMClient } from "@aws-sdk/client-ssm";
import { defaultProvider } from "@aws-sdk/credential-provider-node";

// 画面のサーバーが使う秘密と構築ごとの値を、実行時に SSM のパラメータから読む。環境変数やビルドの成果物には写さない。
// Amplify ではコンピュートロールで読む(infra の DiaryApi がパラメータごとに権限を付ける)
const TTL_MS = 5 * 60 * 1000;
const cached = new Map<string, { value: string; expiresAt: number }>();

/** SSM のパラメータ `name` の値。替えた値を建て直し無しで拾うよう、読んだ値は少しのあいだだけ持つ */
export async function readParameter(name: string, region: string): Promise<string> {
  const known = cached.get(name);
  if (known && Date.now() < known.expiresAt) return known.value;
  const ssm = new SSMClient({ region, credentials: defaultProvider() });
  const { Parameter } = await ssm.send(new GetParameterCommand({ Name: name, WithDecryption: true }));
  if (!Parameter?.Value) throw new Error(`SSM の ${name} が空`);
  cached.set(name, { value: Parameter.Value, expiresAt: Date.now() + TTL_MS });
  return Parameter.Value;
}
