import uuid
import secrets
import smtplib
import logging
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from backend.config import settings
from backend.database.sqlite import get_db

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def generate_otp() -> str:
    return str(secrets.randbelow(900000) + 100000)  # 6-digit OTP


def store_otp(email: str, otp: str) -> None:
    token_id = str(uuid.uuid4())
    expires = datetime.utcnow() + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
    with get_db() as conn:
        # Invalidate old OTPs for this email
        conn.execute(
            "UPDATE otp_tokens SET used = 1 WHERE email = ? AND used = 0",
            (email,)
        )
        conn.execute("""
            INSERT INTO otp_tokens (id, email, token, expires_at, used)
            VALUES (?, ?, ?, ?, 0)
        """, (token_id, email, pwd_context.hash(otp), expires.isoformat()))


def verify_otp(email: str, otp: str) -> bool:
    with get_db() as conn:
        rows = conn.execute("""
            SELECT id, token, expires_at FROM otp_tokens
            WHERE email = ? AND used = 0
            ORDER BY created_at DESC LIMIT 1
        """, (email,)).fetchall()

        if not rows:
            return False

        row = rows[0]
        expires_at = datetime.fromisoformat(row["expires_at"])
        if datetime.utcnow() > expires_at:
            return False

        if not pwd_context.verify(otp, row["token"]):
            return False

        # Mark as used
        conn.execute(
            "UPDATE otp_tokens SET used = 1 WHERE id = ?", (row["id"],)
        )
    return True


def get_or_create_user(email: str) -> str:
    email = email.lower().strip()
    with get_db() as conn:
        row = conn.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()

        if row:
            user_id = row["id"]
            conn.execute(
                "UPDATE users SET last_login = datetime('now') WHERE id = ?",
                (user_id,)
            )
        else:
            user_id = str(uuid.uuid4())
            conn.execute(
                "INSERT INTO users (id, email) VALUES (?, ?)",
                (user_id, email)
            )
    return user_id


def create_access_token(user_id: str, email: str) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "email": email,
        "exp": expire,
        "iat": datetime.utcnow(),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None


def send_otp_email(email: str, otp: str) -> bool:
    subject = f"Your Mnemo login code: {otp}"
    html_body = f"""
    <div style="font-family: monospace; background: #000; color: #fff; padding: 40px; max-width: 500px; margin: 0 auto;">
        <h1 style="color: #FFD400; font-size: 24px; margin-bottom: 8px;">Mnemo</h1>
        <p style="color: #aaa; margin-bottom: 32px;">Your AI with memory</p>
        
        <p style="font-size: 16px; margin-bottom: 16px;">Your login code is:</p>
        
        <div style="background: #1A1A1A; border: 1px solid #FFD400; padding: 20px; text-align: center; border-radius: 4px; margin-bottom: 24px;">
            <span style="font-size: 36px; font-weight: bold; letter-spacing: 8px; color: #FFD400;">{otp}</span>
        </div>
        
        <p style="color: #888; font-size: 14px;">This code expires in {settings.OTP_EXPIRE_MINUTES} minutes.</p>
        <p style="color: #888; font-size: 14px;">If you didn't request this, ignore this email.</p>
    </div>
    """

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.FROM_EMAIL
        msg["To"] = email
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.FROM_EMAIL, email, msg.as_string())

        logger.info(f"OTP sent to {email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send OTP to {email}: {e}")
        return False
