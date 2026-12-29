from fastapi import APIRouter, Depends, Request, HTTPException, status, Response
from sqlalchemy.orm import Session
from database import database, models, schemas
from security.limiter import limiter
from security.security import hash_password, verify_password, create_access_token, get_current_user, verify_token
from config.config import settings
from security.redis_client import redis_client
from fastapi.responses import JSONResponse
from pydantic import EmailStr
from security.email import send_verification_code, send_reset_password_code, send_update_email_code
import secrets
import string
from jose import jwt

router = APIRouter(prefix="/profile", tags=["Authorization"])

def create_tokens(user_id):
    for key in redis_client.scan_iter(match=f"refresh_token:{user_id}:*"):
        redis_client.delete(key)
    
    refresh_token = create_access_token(
        user_id, settings.REFRESH_TOKEN_EXPIRE_MINUTES, "refresh"
    )
    new_payload = jwt.decode(
        refresh_token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM]
    )
    new_jti = new_payload["jti"]

    redis_client.setex(
        f"refresh_token:{user_id}:{new_jti}",
        settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        "1"
    )
    new_response = Response(status_code=status.HTTP_200_OK)
    new_response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60
    )
    return new_response

@router.get("/me", status_code=status.HTTP_200_OK, response_model=schemas.UserOut)
@limiter.limit("30/minute")
@limiter.limit("300/hour")
def UserInfo(
    request: Request,
    user: models.User=Depends(get_current_user)):
    return user

@router.put("/me", status_code=status.HTTP_200_OK)
@limiter.limit("5/minute")
def UserInfoUpdate(
    request: Request,
    update_data: schemas.UserInfoUpdate,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    if update_data.name is None and update_data.timezone is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one field must be provided"
        )    
    if update_data.name is not None:
        user.name = update_data.name
    if update_data.timezone is not None: 
        user.timezone = update_data.timezone
    
    db.commit()
    return

@router.put("/password", status_code=status.HTTP_200_OK)
@limiter.limit("3/minute")
@limiter.limit("5/hour")
def UserPasswordUpdate(
    request: Request,
    update_data: schemas.UserPasswordUpdate,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    user_password = verify_password(update_data.current_password, user.hashed_password)
    if not user_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )
    new_password = hash_password(update_data.new_password)
    user.hashed_password = new_password
    db.commit()

    new_response = create_tokens(user.id)
    return new_response    

@router.post("/forgot_password", status_code=status.HTTP_200_OK)
@limiter.limit("3/minute")
@limiter.limit("5/hour")
async def UserForgotPassword(request: Request, email: EmailStr):

    email = email.lower()
    code = "".join(secrets.choice(string.digits) for _ in range(6))
    
    try:
        await send_reset_password_code(email, code)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send email"
        )
    redis_client.setex(f"reset_password_code:{email}",10 * 60, code)

    return {"message": "Code sent"}

@router.post("/reset_password", status_code=status.HTTP_200_OK)
@limiter.limit("3/minute")
@limiter.limit("10/hour")
def UserResetPassword(
    request: Request,
    update_data: schemas.UserResetPassword,
    db: Session=Depends(database.get_db)):

    update_data.email = update_data.email.lower()
    code = redis_client.get(f"reset_password_code:{update_data.email}")
    if code is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No code was sent"
        )
    if code != update_data.code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Codes don't match"
        )
    
    user = db.query(
        models.User
    ).filter(
        models.User.email == update_data.email
    ).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed"
        )
    hashed_password = hash_password(update_data.new_password)
    user.hashed_password = hashed_password
    db.commit()

    redis_client.delete(f"reset_password_code:{update_data.email}")

    new_response = create_tokens(user.id)
    
    return new_response

@router.post("/email", status_code=status.HTTP_200_OK)
@limiter.limit("3/minute")
@limiter.limit("5/hour")
async def UserEmailSendCode(
    request: Request,
    new_email: EmailStr,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    code = "".join(secrets.choice(string.digits) for _ in range(6))
    new_email = new_email.lower()
    
    if new_email == user.email:
        raise HTTPException(400, "New email must differ from current")
    
    existing = db.query(
        models.User
        ).filter(
            models.User.email == new_email
        ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered")
    try:
        await send_update_email_code(new_email, code)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send email"
        )
    redis_client.setex(f"update_email_code:{new_email}",10 * 60, code)

    return {"message": "Code sent"}

@router.put("/email", status_code=status.HTTP_200_OK)
@limiter.limit("3/minute")
@limiter.limit("10/hour")
def UserEmailUpdate(
    request: Request,
    update_data: schemas.UserEmailUpdate,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    update_data.new_email = update_data.new_email.lower()
    code = redis_client.get(f"update_email_code:{update_data.new_email}")
    if code is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No code was sent"
        )
    if code != update_data.code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Codes don't match"
        )
    existing = db.query(
        models.User
        ).filter(
            models.User.email == update_data.new_email
        ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered")
    password_check = verify_password(update_data.current_password, user.hashed_password)
    if not password_check:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords don't match"
        )
    redis_client.delete(f"update_email_code:{update_data.new_email}")

    user.email = update_data.new_email
    db.commit()

    new_response = create_tokens(user.id)

    return new_response

