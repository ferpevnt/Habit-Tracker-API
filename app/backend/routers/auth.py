from fastapi import APIRouter, Depends, Request, HTTPException, status, Response
from sqlalchemy.orm import Session
from database import database, models, schemas
from security.limiter import limiter
from security.security import hash_password, verify_password, create_access_token, get_current_user, verify_token
from config.config import settings
from security.redis_client import redis_client
from fastapi.responses import JSONResponse
router = APIRouter(prefix="/auth", tags=["Authorization"])

@router.post("/signup", status_code=status.HTTP_201_CREATED)
@limiter.limit("2/minute")
@limiter.limit("3/hour")
def SignUp(
    user: schemas.UserCreate,
    request: Request,
    db: Session = Depends(database.get_db)):
    
    existing_email = db.query(
        models.User
    ).filter(
        models.User.email == user.email
    ).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists"
        )

    password_hashed = hash_password(user.password)
    new_user = models.User(
        name = user.name,
        email = user.email,
        hashed_password = password_hashed
    )
    db.add(new_user)
    db.commit()

    return Response(status_code=status.HTTP_201_CREATED)

@router.post("/login")
# @limiter.limit("3/minute")
# @limiter.limit("5/hour")
def Login(
    user: schemas.UserLogin,
    request: Request,
    db: Session = Depends(database.get_db)):

    password = user.password
    user_data = db.query(
        models.User.id,
        models.User.hashed_password
    ).filter(
        models.User.email == user.email
    ).first()

    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Wrong credentials",
        )

    password_check = verify_password(password, user_data.hashed_password)
    if not password_check:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Wrong credentials",
        )
    minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
    access_token = create_access_token(user_data.id, minutes, "access")
    new_response = Response(status_code=status.HTTP_200_OK)
    new_response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=False,   #IMPORTANT: CHANGE WHEN DEPLOYMENT
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
    
    refresh_token = create_access_token(user_data.id, settings.REFRESH_TOKEN_EXPIRE_MINUTES, "refresh") # lasts week
    new_response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60
    )
    payload = jwt.decode(
        refresh_token,
        setting.SECRET_KEY,
        algorithms=[settings.ALGORITHM]
    )
    
    redis_client.setex(f"refresh_token:{user_data.id}:{payload["jti"]}", settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60, "1")
    return new_response

@router.post("/refresh", status_code=status.HTTP_200_OK)
@limiter.limit("30/hour")
@limiter.limit("10/minute")
def RefreshToken(
    request: Request,
    db: Session = Depends(database.get_db)):

    def delete_cookies():
        error_response = JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": "Not authorized"}
        )
        error_response.delete_cookie("access_token")
        error_response.delete_cookie("refresh_token")
        return error_response
    try:
        user = verify_token(request, db, "refresh_token", "refresh")
    except HTTPException:
        error_response = delete_cookies()
        return error_response

    token = request.cookies.get("refresh_token")
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
    except JWTError:
        error_response = delete_cookies()
        return error_response

    jti = payload.get("jti")
    if jti is None:
        error_response = delete_cookies()
        return error_response

    redis_key = f"refresh_token:{user.id}:{jti}"
    if redis_client.get(redis_key) is None:
        for key in redis_client.scan_iter(match=f"refresh_token:{user.id}:*"):
            redis_client.delete(key)
        error_response = delete_cookies()
        return error_response
        
    redis_client.delete(redis_key)

    access_token = create_access_token(
        user.id, settings.ACCESS_TOKEN_EXPIRE_MINUTES, "access"
    )
    refresh_token = create_access_token(
        user.id, settings.REFRESH_TOKEN_EXPIRE_MINUTES, "refresh"
    )
    new_payload = jwt.decode(
        refresh_token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM]
    )
    new_jti = new_payload["jti"]

    redis_client.setex(
        f"refresh_token:{user.id}:{new_jti}",
        settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        "1"
    )
    new_response = Response(status_code=status.HTTP_200_OK)
    new_response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )
    new_response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_MINUTES * 60
    )
    return new_response

@router.post("/logout", status_code=status.HTTP_200_OK)
def LogOut():
    new_response = Response(status_code=status.HTTP_200_OK)
    new_response.delete_cookie("access_token")
    new_response.delete_cookie("refresh_token")
    return new_response

@router.get("/me", status_code=status.HTTP_200_OK, response_model=schemas.UserOut)
@limiter.limit("30/minute")
@limiter.limit("300/hour")
def UserInfo(
    request: Request,
    user: models.User=Depends(get_current_user)):
    return user
