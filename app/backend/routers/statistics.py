from fastapi import APIRouter, Depends, Request, HTTPException, status, Response
from sqlalchemy import func, case
from sqlalchemy.orm import Session
from database import database, models, schemas
from security.limiter import limiter
from security.security import get_current_user
from config.config import settings
from typing import List, Optional
from datetime import date, datetime, timedelta
import calendar
import json
from security.redis_client import redis_client
router = APIRouter(prefix="/stats", tags=["Statistics"])

def get_period(period: str, today: date) -> tuple[date, float]:
    if period == "week":
        filtering = today - timedelta(days=today.weekday())
        weeks = 1
    elif period == "month":
        filtering = today.replace(day=1)
        weeks = calendar.monthrange(today.year, today.month)[1] / 7
    elif period == "year":
        filtering = date(today.year, 1, 1)
        days_year = 366 if calendar.isleap(today.year) else 365
        weeks = days_year / 7
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Wrong filter"
        )
    return (filtering, weeks)

@router.get("/overview", status_code=status.HTTP_200_OK)
@limiter.limit("10/minute")
def StatsGet(
    request: Request,
    period: str,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):   

    cached = redis_client.get(f"stats:overview:{user.id}:{period}")
    
    if cached is not None:
        return json.loads(cached)

    today = datetime.now().date()
    filtering, weeks = get_period(period, today)

    habits = db.query(
        func.count(
            models.Habit.id
        ).label("total_habits"),
        func.count(
            case(
            (models.Habit.archived_at.is_(None), 1),
            else_=None
            )
        ).label("active_habits"),
        func.count(
            case(
            (models.Habit.archived_at.is_not(None), 1),
            else_=None
            )
        ).label("archived_habits"),
    ).filter(
        models.Habit.user_id == user.id,
    ).one()

    habits_completions = db.query(
        models.Habit.id,
        models.Habit.title,
        models.Habit.emoji,
        models.Habit.target_frequency,
        func.count(
            models.HabitCompletion.completed_date
        ).label("total_completions"),
        (func.count(
            models.HabitCompletion.id
        )
        / (models.Habit.target_frequency * weeks)
        ).label("completion_rate")
    ).outerjoin(
        models.HabitCompletion,
        (models.HabitCompletion.habit_id == models.Habit.id) &
        (models.HabitCompletion.completed_date >= filtering)
    ).filter(
        models.Habit.user_id == user.id,
        models.Habit.archived_at.is_(None)
    ).group_by(
        models.Habit.id
    ).all()

    total_categories = db.query(
        func.count(
            models.Category.id
        )
    ).filter(
        models.Category.user_id == user.id
    ).scalar()

    def get_rate(habit):
        return habit.completion_rate

    best_habit = max(habits_completions, key=get_rate, default=None)
    worst_habit = min(habits_completions, key=get_rate, default=None)

    total_completions = sum(h.total_completions for h in habits_completions)
    expected = sum(h.target_frequency * weeks for h in habits_completions)
    completion_rate = total_completions / expected if expected > 0 else 0.0
    
    result = {
        "period": period,
        "total_habits": habits.total_habits,
        "active_habits": habits.active_habits,
        "archived_habits": habits.archived_habits,
        "total_completions": total_completions,
        "completion_rate": completion_rate,
        "total_categories": total_categories,
        "best_habit": {
            "id": best_habit.id,
            "title": best_habit.title,
            "emoji": best_habit.emoji,
            "completion_rate": float(best_habit.completion_rate),
            "completions": best_habit.total_completions,
        } if best_habit else None,
        "worst_habit": {
            "id": worst_habit.id,
            "title": worst_habit.title,
            "emoji": worst_habit.emoji,
            "completion_rate": float(worst_habit.completion_rate),
            "completions": worst_habit.total_completions,
        } if worst_habit and best_habit and best_habit.id != worst_habit.id else None,
        }
    
    redis_client.setex(f"stats:overview:{user.id}:{period}", 120, json.dumps(result))

    return result

@router.get("/weekdays", status_code=status.HTTP_200_OK, response_model=List[schemas.WeekdaysStats])
@limiter.limit("10/minute")
def StatsWeekdays(
    request: Request,
    period: str,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    cached = redis_client.get(f"stats:weekdays:{user.id}:{period}")
    
    if cached is not None:
        return json.loads(cached)

    today = datetime.now().date()
    filtering, weeks = get_period(period, today)

    active_habits = db.query(
        func.count(models.Habit.id)
        ).filter(
            models.Habit.user_id == user.id,
            models.Habit.archived_at.is_(None)
        ).scalar()
    
    if active_habits == 0:
        active_habits = 1

    weekdays_completions_rate = db.query(
    func.to_char(
        models.HabitCompletion.completed_date, "ID"
    ).label("weekday_number"),
    func.count(
        models.HabitCompletion.id
    ).label("completions"),
    ).join(
        models.Habit,
        models.Habit.id == models.HabitCompletion.habit_id
    ).filter(
        models.Habit.user_id == user.id,
        models.Habit.archived_at.is_(None),
        models.HabitCompletion.completed_date >= filtering
    ).group_by(
        "weekday_number"
    ).all()

    counts = {int(row.weekday_number): row.completions for row in weekdays_completions_rate}

    weekday_names = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday", 7: "Sunday"}
    
    result = []
    for num in range(1, 8):
        completions = counts.get(num, 0)
        rate = completions / (active_habits * weeks) if active_habits > 0 else 0.0
        result.append({
            "weekday": weekday_names[num],
            "weekday_num": num,
            "completions": completions,
            "rate": rate,
        })
    
    redis_client.setex(f"stats:weekdays:{user.id}:{period}", 120, json.dumps(result))

    return result

@router.get("/heatmap", status_code=status.HTTP_200_OK)
@limiter.limit("10/minute")
def Heatmap(
    request: Request,
    year: int,
    habit_id: Optional[int]=None,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    cached = redis_client.get(f"stats:heatmap:{user.id}:{year}:{habit_id or 'all'}")
    
    if cached is not None:
        return json.loads(cached)

    if year < 2000 or year > 2100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Year must be between 2000 and 2100"
        )

    heatmap_days = db.query(
        models.HabitCompletion.completed_date,
        func.count(
            models.HabitCompletion.id
        ).label("count"),
        func.least(
            4, 1 + func.count(models.HabitCompletion.id) / 2
        ).label("level")
    ).join(
        models.Habit,
        models.Habit.id == models.HabitCompletion.habit_id,
    ).filter(
        models.Habit.user_id == user.id,
        func.extract("year", models.HabitCompletion.completed_date) == year
    ).group_by(
        models.HabitCompletion.completed_date
    )

    if habit_id is not None:
        heatmap_days = heatmap_days.filter(
            models.HabitCompletion.habit_id == habit_id
        )
    heatmap_days = heatmap_days.all()

    counts = {row[0]: row[1] for row in heatmap_days}

    days = []
    current = date(year, 1, 1)
    end = date(year, 12, 31)
    today = datetime.now().date()

    while current <= end and current <= today:
        count = counts.get(current, 0)
        level = 0 if count == 0 else min(4, count)
        days.append({
            "date": current.isoformat(),
            "count": count,
            "level": level,
        })
        current += timedelta(days=1)

    result = {"year": year, "days": days}
    
    redis_client.setex(f"stats:heatmap:{user.id}:{year}:{habit_id or 'all'}", 120, json.dumps(result))

    return result

@router.get("/by-category", status_code=status.HTTP_200_OK, response_model=schemas.ByCategory)
@limiter.limit("10/minute")
def StatsCategories(
    request: Request,
    period: str,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    cached = redis_client.get(f"stats:by_category:{user.id}:{period}")
    
    if cached is not None:
        return json.loads(cached)

    today = datetime.now().date()
    filtering, weeks = get_period(period, today)

    categories_stats = db.query(
        models.Category.id,
        models.Category.name,
        models.Category.emoji,
        func.count(
            func.distinct(models.Habit.id)
        ).label("habits_count"),
        func.count(
            models.HabitCompletion.id
        ).label("completions")
    ).outerjoin(
        models.Habit,
        models.Habit.category_id == models.Category.id
    ).outerjoin(
        models.HabitCompletion,
        (models.HabitCompletion.habit_id == models.Habit.id) &
        (models.HabitCompletion.completed_date >= filtering)
    ).filter(
        models.Category.user_id == user.id,
    ).group_by(
        models.Category.id
    ).all()

    uncategorized_stats = db.query(
        func.count(
            func.distinct(models.Habit.id)
        ).label("habits_count"),
        func.count(
            models.HabitCompletion.id
        ).label("completions")
    ).outerjoin(
        models.HabitCompletion,
        (models.HabitCompletion.habit_id == models.Habit.id) &
        (models.HabitCompletion.completed_date >= filtering)
    ).filter(
        models.Habit.user_id == user.id,
        models.Habit.category_id.is_(None)
    ).one()
    categories = []
    for row in categories_stats:
       categories.append({
           "id": row.id,
           "name": row.name,
           "emoji": row.emoji,
           "habits_count": row.habits_count,
           "completions": row.completions,
           "completion_rate": row.completions / (row.habits_count * weeks) if row.habits_count > 0 else 0.0
        })

    result = {
       "categories": categories,
       "uncategorized": {
           "habits_count": uncategorized_stats.habits_count,
           "completions": uncategorized_stats.completions,
           "completion_rate": uncategorized_stats.completions / (uncategorized_stats.habits_count * weeks) if uncategorized_stats.habits_count > 0 else 0.0
       },
    }
    
    redis_client.setex(f"stats:by_category:{user.id}:{period}", 120, json.dumps(result))

    return result
       