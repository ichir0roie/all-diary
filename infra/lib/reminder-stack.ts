import { Duration, RemovalPolicy, Stack, type StackProps } from "aws-cdk-lib";
import * as events from "aws-cdk-lib/aws-events";
import * as targets from "aws-cdk-lib/aws-events-targets";
import * as iam from "aws-cdk-lib/aws-iam";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as logs from "aws-cdk-lib/aws-logs";
import type { Construct } from "constructs";
import { fileURLToPath } from "node:url";
import { grantInvokeViaFunctionUrl } from "./api-stack.js";
import { apiKeyParameter, push } from "./config.js";

interface DiaryReminderStackProps extends StackProps {
  api: { functionArn: string; url: string };
}

// 今日まだ日記を書いていない人の端末へ、選んだ時刻に知らせを送る(infra/lambda/reminder)。
// 外(プッシュサービス)へ出るので VPC の外に置き、db には触れず、誰に送るかは diary-api に関数 URL で尋ねる
export class DiaryReminderStack extends Stack {
  constructor(scope: Construct, id: string, props: DiaryReminderStackProps) {
    super(scope, id, props);
    const role = new iam.Role(this, "FunctionRole", {
      assumedBy: new iam.ServicePrincipal("lambda.amazonaws.com"),
      managedPolicies: [iam.ManagedPolicy.fromAwsManagedPolicyName("service-role/AWSLambdaBasicExecutionRole")],
    });
    grantInvokeViaFunctionUrl(role, props.api.functionArn);
    // SecureString は AWS 管理の鍵で暗号化してあるので、kms の権限は要らない(DiaryApi の AmplifyComputeRole と同じ)
    role.addToPolicy(new iam.PolicyStatement({
      actions: ["ssm:GetParameters"],
      resources: [apiKeyParameter("reminder"), push.vapidParameter]
        .map((name) => `arn:aws:ssm:${this.region}:${this.account}:parameter${name}`),
    }));

    const fn = new lambda.Function(this, "Function", {
      functionName: "diary-reminder",
      runtime: lambda.Runtime.NODEJS_24_X,
      architecture: lambda.Architecture.ARM_64,
      code: lambda.Code.fromAsset(fileURLToPath(new URL("../lambda/reminder", import.meta.url))),
      handler: "index.handler",
      timeout: Duration.minutes(1),
      role,
      logGroup: new logs.LogGroup(this, "FunctionLogGroup", {
        retention: logs.RetentionDays.TWO_WEEKS,
        removalPolicy: RemovalPolicy.DESTROY,
      }),
      environment: {
        DIARY_API_URL: props.api.url,
        API_KEY_PARAMETER: apiKeyParameter("reminder"),
        VAPID_PARAMETER: push.vapidParameter,
      },
    });
    // 画面(gui/web/components/ReminderPanel.tsx)で選べる時刻に合わせる。落ちた回は、次の回が残りを引き取るのでやり直さない
    new events.Rule(this, "Schedule", {
      schedule: events.Schedule.cron({ minute: "0/30" }),
      targets: [new targets.LambdaFunction(fn, { retryAttempts: 0 })],
    });
  }
}
