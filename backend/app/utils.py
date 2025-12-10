import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import emails  # type: ignore
import jwt
from jinja2 import Template
from jwt.exceptions import InvalidTokenError

from fastapi_seg.backend.app.core import security
from fastapi_seg.backend.app.core.config import settings
from fastapi_seg.backend.app.current_time import get_current_time


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class EmailData:
    html_content: str
    subject: str


def generate_verification_token(user_data: dict[str, str | bool]) -> str:
    delta = timedelta(hours=settings.EMAIL_NEW_USER_TOKEN_EXPIRE_HOURS)
    now = get_current_time()
    expires = now + delta
    exp = expires.timestamp()
    encoded_jwt = jwt.encode(
        {"exp": exp, "nbf": now, "sub": user_data["email"], **user_data},
        settings.SECRET_KEY,
        algorithm=security.ALGORITHM,
    )
    return encoded_jwt

def generate_verification_email(email_to: str, username: str, token: str) -> EmailData:
    """
    Generate an email with a verification link to activate a newly registered user.
    """
    project_name = settings.PROJECT_NAME
    subject = f"{project_name} - Verify email address for user {username}"
    # 1. User receives an email with a link like: https://your-frontend.com/verify?token=eyJhbGci...
    # 2. User clicks the link, which opens your frontend page /verify.
    # 3. Frontend (e.g., React/Next.js) does the following:
    #    Reads the token from the URL,
    #    Automatically sends a request to your FastAPI backend
    # link = f"{settings.FRONTEND_HOST}/verify?token={token}"
    # !!! for testing
    link = f"http://localhost:8000/api/v1/users/verify?token={token}"

    html_content = render_email_template(template_name="verify_email.html",
                                         context={"project_name": settings.PROJECT_NAME,
                                                  "username": username,
                                                  "email": email_to,
                                                  "valid_hours": settings.EMAIL_RESET_TOKEN_EXPIRE_HOURS,
                                                  "link": link
                                                  }
                                         )
    return EmailData(html_content=html_content, subject=subject)

def verify_new_user_token(token: str) -> str | None:
    try:
        decoded_token = jwt.decode(token, settings.SECRET_KEY, algorithms=[security.ALGORITHM])
        return str(decoded_token["sub"])
    except InvalidTokenError:
        return None


def generate_password_reset_token(email: str) -> str:
    delta = timedelta(hours=settings.EMAIL_RESET_TOKEN_EXPIRE_HOURS)
    now = get_current_time()
    expires = now + delta
    exp = expires.timestamp()
    encoded_jwt = jwt.encode(
        {"exp": exp, "nbf": now, "sub": email},
        settings.SECRET_KEY,
        algorithm=security.ALGORITHM,
    )
    return encoded_jwt

def generate_reset_password_email(email_to: str, email: str, token: str) -> EmailData:
    project_name = settings.PROJECT_NAME
    subject = f"{project_name} - Password recovery for user {email}"
    link = f"{settings.FRONTEND_HOST}/reset-password?token={token}"
    html_content = render_email_template(template_name="reset_password.html",
                                         context={"project_name": settings.PROJECT_NAME,
                                                  "username": email,
                                                  "email": email_to,
                                                  "valid_hours": settings.EMAIL_RESET_TOKEN_EXPIRE_HOURS,
                                                  "link": link
                                                  }
                                         )
    return EmailData(html_content=html_content, subject=subject)

def verify_password_reset_token(token: str) -> str | None:
    try:
        decoded_token = jwt.decode(token, settings.SECRET_KEY, algorithms=[security.ALGORITHM])
        return str(decoded_token["sub"])
    except InvalidTokenError:
        return None


def render_email_template(*, template_name: str, context: dict[str, Any]) -> str:
    template_str = (Path(__file__).parent / "email-templates" / "build" / template_name).read_text()
    html_content = Template(template_str).render(context)
    return html_content



def generate_test_email(email_to: str) -> EmailData:
    project_name = settings.PROJECT_NAME
    subject = f"{project_name} - Test email"
    html_content = render_email_template(
        template_name="test_email.html",
        context={"project_name": settings.PROJECT_NAME, "email": email_to},
    )
    return EmailData(html_content=html_content, subject=subject)


def generate_new_account_email(email_to: str, username: str, password: str) -> EmailData:
    project_name = settings.PROJECT_NAME
    subject = f"{project_name} - New account for user {username}"
    html_content = render_email_template(template_name="new_account.html",
                                         context={"project_name": settings.PROJECT_NAME,
                                                  "username": username,
                                                  "password": password,
                                                  "email": email_to,
                                                  "link": settings.FRONTEND_HOST
                                                  }
                                         )
    return EmailData(html_content=html_content, subject=subject)


def send_email(*, email_to: str, subject: str = "", html_content: str = "") -> None:
    assert settings.emails_enabled, "no provided configuration for email variables"
    message = emails.Message(subject=subject,
                             html=html_content,
                             mail_from=(settings.EMAILS_FROM_NAME, settings.EMAILS_FROM_EMAIL),
                             headers={"Message-ID": f"{get_current_time().strftime('%Y%m%d%H%M%S')}.{uuid.uuid4().hex}@fastapi_seg.com"}
                             )
    smtp_options = {"host": settings.SMTP_HOST, "port": settings.SMTP_PORT}
    if settings.SMTP_TLS:
        smtp_options["tls"] = True
    elif settings.SMTP_SSL:
        smtp_options["ssl"] = True
    if settings.SMTP_USER:
        smtp_options["user"] = settings.SMTP_USER
    if settings.SMTP_PASSWORD:
        smtp_options["password"] = settings.SMTP_PASSWORD
    response = message.send(to=email_to, smtp=smtp_options)
    logger.info(f"send email result: {response}")
