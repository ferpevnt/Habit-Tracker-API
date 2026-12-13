from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from database.database import engine, Base
from config.config import settings
from routers import auth, categories, habits, statistics
from security.limiter import limiter
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler

app = FastAPI(title="API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

Base.metadata.create_all(engine)

app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(habits.router)
app.include_router(statistics.router)

# ===== Static frontend =====
app.mount("/app", StaticFiles(directory="/app/frontend", html=True), name="frontend")