from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.database.models import AuthRequest, OTPVerifyRequest, TokenResponse
from backend.services.auth_service import (
    generate_otp,
    store_otp,
    verify_otp,
    get_or_create_user,
    create_access_token,
    decode_token,
    send_otp_email,
)

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer()


@router.post("/request-otp")
async def request_otp(body: AuthRequest):
    email = body.email.lower().strip()
    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="Invalid email address")

    otp = generate_otp()
    store_otp(email, otp)
    sent = send_otp_email(email, otp)

    if not sent:
        raise HTTPException(
            status_code=500,
            detail="Failed to send OTP email. Check SMTP configuration."
        )

    return {"message": f"OTP sent to {email}"}


@router.post("/verify-otp", response_model=TokenResponse)
async def verify_otp_endpoint(body: OTPVerifyRequest):
    email = body.email.lower().strip()
    otp = body.otp.strip()

    if not verify_otp(email, otp):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired OTP"
        )

    user_id = get_or_create_user(email)
    token = create_access_token(user_id, email)
    return TokenResponse(access_token=token)


@router.get("/me")
async def get_me(credentials: HTTPAuthorizationCredentials = Depends(security)):
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
    return {"user_id": payload["sub"], "email": payload["email"]}


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
    return {"user_id": payload["sub"], "email": payload["email"]}
