import base64
import binascii
from datetime import time
from typing import Annotated
from urllib.parse import urlsplit

from pydantic import AfterValidator

from data_access_logic.material import Form

# ブラウザが知らせの届け先に使う、プッシュサービスのホスト(Chrome・Brave・Edge / Firefox / Safari / Windows)。
# 知らせを送る側は届け先へそのまま要求を出すので、よそのアドレスを登録させない
PUSH_HOSTS = ("fcm.googleapis.com", "push.services.mozilla.com", "push.apple.com", "notify.windows.com")


def _push_endpoint(value: str) -> str:
    url = urlsplit(value)
    host = url.hostname or ""
    if url.scheme != "https" or url.netloc != host or not any(host == known or host.endswith(f".{known}") for known in PUSH_HOSTS):
        raise ValueError("知らせの届け先が、知っているプッシュサービスのものでない")
    return value


def _base64url_of(size: int):
    def check(value: str) -> str:
        try:
            decoded = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        except binascii.Error as e:
            raise ValueError("base64url でない") from e
        if len(decoded) != size:
            raise ValueError(f"{size} バイトの鍵でない")
        return value
    return check


def _without_offset(value: time) -> time:
    if value.tzinfo is not None:
        raise ValueError("時差の無い、日本時間の時刻にする")
    return value


class ReminderForm(Form):
    """ブラウザの購読(PushSubscription)と、知らせる時刻。"""

    endpoint: Annotated[str, AfterValidator(_push_endpoint)]
    p256dh: Annotated[str, AfterValidator(_base64url_of(65))]
    auth: Annotated[str, AfterValidator(_base64url_of(16))]
    # 日本時間
    remind_at: Annotated[time, AfterValidator(_without_offset)]
