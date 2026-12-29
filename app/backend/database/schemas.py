from pydantic import BaseModel, EmailStr, Field, model_validator, field_validator
from typing import Optional, List
from datetime import datetime, date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import re

# ===== AUTH + PROFILE =====
class UserCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=40, description="User's name (3-40 characters)")
    password: str = Field(..., min_length=8, max_length=56, description="User's password (8-56 chars, must include uppercase, lowercase, digit, special)")
    confirm_password: str = Field(..., min_length=8, max_length=56, description="User's confirm password (must match password)")

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must have at least one capital letter")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must have at least one lower letter")
        if not re.search(r"[0-9]", value):
            raise ValueError("Password must have at least one digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", value):
            raise ValueError("Password must have at least one special symbol")
        return value

    @model_validator(mode="after")
    def validate_password_match(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords don't match")  
        return self

class UserLogin(BaseModel):
    email : EmailStr
    password: str = Field(..., min_length=8, max_length=56)

class UserOut(BaseModel):
    name: str
    email: EmailStr
    is_verified: bool
    timezone: str
    created_at: datetime
    
    model_config = {"from_attributes": True}

class UserInfoUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=40, description="User's name (3-40 characters)")
    timezone: Optional[str] = Field(None, description="User's timezone")
    
    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError:
            raise ValueError(f"Invalid timezone: {value}")
        return value

class UserPasswordUpdate(BaseModel):
    current_password: str = Field(..., min_length=8, max_length=56, description="User's current password")
    new_password: str = Field(..., min_length=8, max_length=56, description="User's password (8-56 chars, must include uppercase, lowercase, digit, special)")

    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must have at least one capital letter")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must have at least one lower letter")
        if not re.search(r"[0-9]", value):
            raise ValueError("Password must have at least one digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", value):
            raise ValueError("Password must have at least one special symbol")
        return value

    @model_validator(mode="after")
    def validate_password_match(self):
        if self.current_password == self.new_password:
            raise ValueError("New password must differ from current")  
        return self

class UserResetPassword(BaseModel):
    email: EmailStr
    code: str
    new_password: str = Field(..., min_length=8, max_length=56, description="User's password (8-56 chars, must include uppercase, lowercase, digit, special)")
    
    @field_validator("new_password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not re.search(r"[A-Z]", value):
            raise ValueError("Password must have at least one capital letter")
        if not re.search(r"[a-z]", value):
            raise ValueError("Password must have at least one lower letter")
        if not re.search(r"[0-9]", value):
            raise ValueError("Password must have at least one digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", value):
            raise ValueError("Password must have at least one special symbol")
        return value

class UserEmailUpdate(BaseModel):
    new_email: EmailStr
    code: str
    current_password: str = Field(..., min_length=8, max_length=56, description="User's current password")
# ===== CATEGORIES =====
class CategoryGet(BaseModel):
    id: int
    name: str
    emoji: Optional[str] = None
    color: str
    created_at: datetime

class HabitShort(BaseModel):
    id: int
    title: str
    emoji: Optional[str]
    created_at: datetime
    archived_at: Optional[datetime]
    model_config = {"from_attributes": True}
    
class CategoryWithHabits(BaseModel):
    id: int
    name: str
    emoji: Optional[str] = None
    color: str
    created_at: datetime
    habits: List[HabitShort]

class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=40, description="Category name (3-40 characters)")
    emoji: Optional[str] = Field(None, max_length=20, description="Category emoji (<= 20 characters)")
    color: Optional[str] = Field(None, pattern=r"^#[0-9a-fA-F]{6}$", description="Category color ")

    @field_validator("name", mode="after")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return value.capitalize().strip()

class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=3, max_length=40, description="Category name (3-20 characters)")
    emoji: Optional[str] = Field(None, max_length=20, description="Category emoji (<= 20 characters)")
    color: Optional[str] = Field(None, pattern=r"^#[0-9a-fA-F]{6}$", description="Category color")
    @field_validator("name", mode="after")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        if value is None:
            return value
        return value.capitalize().strip()
    
    @model_validator(mode="after")
    def null_request_check(self):
        if all(value is None for value in self.model_dump(exclude_unset=True).values()):
            raise ValueError("At least one field must be provided")
        return self
    
# ===== HABITS =====
class HabitCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=50, description="Habit title (3-50 characters)")
    description: Optional[str] = Field(None, min_length=3, max_length=100, description="Habit description (3-100 characters)")
    emoji: Optional[str] = Field(None, max_length=20, description="Habit emoji (<=20 characters)")
    color: Optional[str] = Field(None, pattern=r"^#[0-9a-fA-F]{6}$", description="Habit color ")
    category_id: Optional[int] = None
    target_frequency: int = Field(..., ge=1, le=7)
    reminder_time: Optional[str] = Field(None, max_length=5, pattern=r"^\d{2}:\d{2}$", description="Habit reminder time")

class HabitUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=50, description="Habit title (3-50 characters)")
    description: Optional[str] = Field(None, min_length=3, max_length=100, description="Habit description (3-100 characters)")
    emoji: Optional[str] = Field(None, max_length=20, description="Habit emoji (<=20 characters)")
    color: Optional[str] = Field(None, pattern=r"^#[0-9a-fA-F]{6}$", description="Habit color ")
    category_id: Optional[int] = None
    target_frequency: Optional[int] = Field(None, ge=1, le=7)
    reminder_time: Optional[str] = Field(None, max_length=5, pattern=r"^\d{2}:\d{2}$", description="Habit reminder time")

class CompletionNote(BaseModel):
    note: Optional[str] = Field(None, min_length=3, max_length=500, description="Habit completion note (3-500 characters)")
    done_date: Optional[date]=None

class HabitOut(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    emoji: Optional[str] = None
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    category_emoji: Optional[str] = None
    target_frequency: int
    reminder_time: Optional[str] = None
    created_at: datetime
    archived_at: Optional[datetime]
    is_completed_today: int          
    completions_this_week: int       
    current_streak: int
    longest_streak: int

    model_config = {"from_attributes": True}

class HabitDetailed(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    emoji: Optional[str] = None
    color: str
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    category_emoji: Optional[str] = None
    target_frequency: int
    reminder_time: Optional[str] = None
    created_at: datetime
    archived_at: Optional[datetime] = None
    completed_today: int
    completion_this_week: int
    completion_this_month: int
    completion_rate_week: float
    completion_rate_month: float
    current_streak: int
    longest_streak: int
    best_weekdays: Optional[List[str]] = None
    worst_weekdays: Optional[List[str]] = None

# ===== STATISTICS =====
class WeekdaysStats(BaseModel):
    weekday: str
    weekday_num: int
    completions: int
    rate: float

class CategoryStats(BaseModel):
    id: int
    name: str
    emoji: Optional[str] = None
    habits_count: int
    completions: int
    completion_rate: float

class UncategorizedStats(BaseModel):
    habits_count: int
    completions: int
    completion_rate: float

class ByCategory(BaseModel):
    categories: List[CategoryStats]
    uncategorized: UncategorizedStats