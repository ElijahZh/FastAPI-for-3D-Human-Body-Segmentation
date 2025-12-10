import secrets
import warnings
from typing import Annotated, Any, Literal
from pydantic import (
    AnyUrl,
    BeforeValidator,
    EmailStr,
    HttpUrl,
    PostgresDsn,
    computed_field,
    model_validator,
)
from pydantic_core import MultiHostUrl
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing_extensions import Self
from pathlib import Path
# from typing import Self


def parse_cors(v: Any) -> list[str] | str:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",")]
    elif isinstance(v, list | str):
        return v
    raise ValueError(v)

class Settings(BaseSettings):
    """
    model_config: when you create an instance of Settings(), it: Reads the .env file as specified in model_config.
    Parses and maps the values into the declared attributes (fields) of the class.
    Validates types and fills in any default values.
    """
    model_config = SettingsConfigDict(
        # Use top level .env file (one level above ./backend/)
        # env_file=".env",
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_ignore_empty=True,
        extra="ignore",
    )
    """
    Defines a base path prefix for all API routes.
    """
    API_V1_STR: str = "/api/v1"
    """
    secrets.token_urlsafe(32) generates a strong 32-byte base64-encoded key.
    e.g., 'aZfQ0_E1oHFnLVK8V-4gV9J9jCvD9CT9Eek8k-0zg9U'
    This default is good for dev.
    In production, you should override it with a secure, fixed key via .env:
    """
    SECRET_KEY: str = secrets.token_urlsafe(32)
    # 60 minutes * 24 hours * 8 days = 8 days
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    FRONTEND_HOST: str = "http://localhost:5173"
    # FRONTEND_HOST: str = "http://localhost:8000"  # only for testing when no frontend.
    ENVIRONMENT: Literal["local", "staging", "production"] = "local"

    """
    Pydantic loads the raw value from .env as a string, 
    it sees that your field is declared as: Annotated[list[AnyUrl] | str, BeforeValidator(parse_cors)]
    Before running the standard parsing and type validation, it applies your parse_cors() function via BeforeValidator.
    Your parse_cors() function turns the comma-separated string into a list of strings.
    Then Pydantic parses each string into AnyUrl values and validates them.
    """
    BACKEND_CORS_ORIGINS: Annotated[list[AnyUrl] | str, BeforeValidator(parse_cors)] = []

    """
    @computed_field is a decorator introduced by Pydantic v2 — it's used to define read-only, 
    dynamically computed fields on your Pydantic models that are not stored directly but are derived from other fields.
    """
    @computed_field  # type: ignore[prop-decorator]
    @property
    def all_cors_origins(self) -> list[str]:
        return [str(origin).rstrip("/") for origin in self.BACKEND_CORS_ORIGINS] + [self.FRONTEND_HOST]

    PROJECT_NAME: str

    """
    SENTRY_DSN: Sentry DSN (Data Source Name) for error logging.
    Sentry logging refers to the use of Sentry — a real-time application monitoring and error tracking platform — 
    to automatically capture and report errors, exceptions, and performance issues from your application.
    """
    SENTRY_DSN: HttpUrl | None = None

    POSTGRES_SERVER: str
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DB: str = ""

    """
    PostgresDsn: a Pydantic type that validates PostgreSQL URLs
    """
    @computed_field  # type: ignore[prop-decorator]
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> AnyUrl:
        # PostgresDsn
        """
        MultiHostUrl.build: This is a utility (usually from pydantic-settings) that builds
        a valid DSN (Data Source Name) string from individual components. Yields a DSN like:
        postgresql+psycopg://myuser:mypassword@localhost:5432/mydatabase
        This is the format required by SQLAlchemy when using the psycopg (v3) PostgreSQL driver.
        """
        return MultiHostUrl.build(
            scheme="postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_SERVER,
            port=self.POSTGRES_PORT,
            path=self.POSTGRES_DB,
        )
    # Port 25 typically does not use SSL/TLS for local relay,
    SMTP_TLS: bool = True
    SMTP_SSL: bool = False
    SMTP_PORT: int = 587
    SMTP_HOST: str | None = None
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    EMAILS_FROM_EMAIL: EmailStr | None = None
    EMAILS_FROM_NAME: str | None = None

    """
    model_validator: This is a Pydantic v2 validator applied after all fields are parsed.
    It's used for validating the model as a whole, rather than just individual fields.
    """
    @model_validator(mode="after")
    def _set_default_emails_from(self) -> Self:
        if not self.EMAILS_FROM_NAME:
            self.EMAILS_FROM_NAME = self.PROJECT_NAME
        return self

    """
    How long (in hours) a password reset token remains valid after it's issued.
    Use Case
    When a user requests a password reset, the backend typically generates a token (JWT or random string).
    This token is sent via email to the user.
    The user must use the token within the expiration window — otherwise, it's invalid.
    """
    EMAIL_RESET_TOKEN_EXPIRE_HOURS: int = 48
    EMAIL_NEW_USER_TOKEN_EXPIRE_HOURS: int = 48

    """
    emails_enabled: quickly check if email sending is properly configured.
    """
    @computed_field  # type: ignore[prop-decorator]
    @property
    def emails_enabled(self) -> bool:
        return bool(self.SMTP_HOST and self.EMAILS_FROM_EMAIL)

    EMAIL_TEST_USER: EmailStr = "test@example.com"
    FIRST_SUPERUSER: EmailStr
    FIRST_SUPERUSER_USERNAME: str
    FIRST_SUPERUSER_PASSWORD: str

    def _check_default_secret(self, var_name: str, value: str | None) -> None:
        if value == "changethis":
            message = (
                f'The value of {var_name} is "changethis", '
                "for security, please change it, at least for deployments."
            )
            if self.ENVIRONMENT == "local":
                warnings.warn(message, stacklevel=1)
            else:
                raise ValueError(message)

    @model_validator(mode="after")
    def _enforce_non_default_secrets(self) -> Self:
        self._check_default_secret("SECRET_KEY", self.SECRET_KEY)
        self._check_default_secret("POSTGRES_PASSWORD", self.POSTGRES_PASSWORD)
        self._check_default_secret("FIRST_SUPERUSER_PASSWORD", self.FIRST_SUPERUSER_PASSWORD)

        return self

    ALLOWED_EXTENSIONS: set = {".zip", ".obj", ".ply", ".pth"}
    UPLOAD_DIR: str = "uploads"
    SEG_DIR: str = "tmp_saved"
    LOG_FILE_PATH: str = "fastapi_seg/backend.log"

settings = Settings()  # type: ignore