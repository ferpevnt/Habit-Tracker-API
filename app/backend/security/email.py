from pathlib import Path
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig
from config.config import settings

conf = ConnectionConfig(
    MAIL_USERNAME=settings.MAIL_USERNAME,
    MAIL_PASSWORD=settings.MAIL_PASSWORD,
    MAIL_FROM=settings.MAIL_FROM,
    MAIL_FROM_NAME=settings.MAIL_FROM_NAME,
    MAIL_PORT=settings.MAIL_PORT,
    MAIL_SERVER=settings.MAIL_SERVER,
    MAIL_STARTTLS=settings.MAIL_STARTTLS,
    MAIL_SSL_TLS=settings.MAIL_SSL_TLS,
    USE_CREDENTIALS=settings.USE_CREDENTIALS,
    VALIDATE_CERTS=settings.VALIDATE_CERTS,
)

fm = FastMail(conf)

async def send_verification_code(email: str, code):

    message = MessageSchema(
        subject="Check if your email is valid - Habit Tracker",
        recipients=[email],
        body=f"""
        <h2> Welcome to Habit Tracker!</h2>
        <p>This is your validation code:</p>
        <p>{code}</p>
        <p>This code expires in 10 minutes</p>
        """,
        subtype="html"
    )
    await fm.send_message(message)

async def send_reset_password_code(email: str, code):

    message = MessageSchema(
        subject="Reset password - Habit Tracker",
        recipients=[email],
        body=f"""
        <h2> Welcome to Habit Tracker!</h2>
        <p>This is your validation code to reset your password:</p>
        <p>{code}</p>
        <p>This code expires in 10 minutes</p>
        """,
        subtype="html"
    )
    await fm.send_message(message)

async def send_update_email_code(email: str, code):

    message = MessageSchema(
        subject="Update email - Habit Tracker",
        recipients=[email],
        body=f"""
        <h2> Welcome to Habit Tracker!</h2>
        <p>This is your validation code to update your email:</p>
        <p>{code}</p>
        <p>This code expires in 10 minutes</p>
        """,
        subtype="html"
    )
    await fm.send_message(message)