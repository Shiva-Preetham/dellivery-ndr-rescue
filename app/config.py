import hashlib
import hmac
import json

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: SecretStr
    data_key: SecretStr
    ops_password: SecretStr = Field(min_length=16)
    tms_api_key: SecretStr = SecretStr("")
    public_origin: str = "http://127.0.0.1:8765"
    secure_cookies: bool = True
    eval_enabled: bool = False
    jobs_enabled: bool = False
    reminder_minutes: int = Field(default=30, ge=1)
    handoff_minutes: int = Field(default=60, ge=2)

    @model_validator(mode="after")
    def check(self):
        if not self.secure_cookies and self.public_origin.split(":")[1] not in (
            "//localhost",
            "//127.0.0.1",
        ):
            raise ValueError("Secure cookies are required outside loopback")
        if self.handoff_minutes <= self.reminder_minutes:
            raise ValueError("Handoff must follow reminder")
        return self


settings = Settings()
_secret = settings.data_key.get_secret_value().encode()
_box = Fernet(_secret)


def seal(value):
    return _box.encrypt(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def reveal(data):
    return json.loads(_box.decrypt(data))


def digest(*parts):
    canonical = json.dumps(parts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hmac.new(_secret, canonical.encode(), hashlib.sha256).hexdigest()
