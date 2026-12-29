from fastapi import APIRouter, Depends, Request, HTTPException, status, Response
from sqlalchemy import func, case, Integer, text, extract
from sqlalchemy.orm import Session
from database import database, models, schemas
from security.limiter import limiter
from security.security import get_current_user
from config.config import settings
from typing import List, Optional
from datetime import date, datetime, timedelta
import calendar

router = APIRouter(prefix="/habits", tags=["Habits"])

def find_habit(habit_id: int, user_id: int, db) -> models.Habit:
    habit = db.query(
        models.Habit
    ).filter(
        models.Habit.id == habit_id,
        models.Habit.user_id == user_id
    ).first()
    if habit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Habit not found"
        )
    return habit

def existing_habit_title(title: str, user_id: int, db, exclude_id=None):
    habit = db.query(
        models.Habit
    ).filter(
        models.Habit.user_id == user_id,
        models.Habit.title == title
    )
    if exclude_id:
        habit = habit.filter(
            models.Habit.id != exclude_id
        )
    habit = habit.first()
    if habit:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Habit with such name already exists"
        )

def check_user_category(category_id: int, user_id: int, db):
    category = db.query(
        models.Category
    ).filter(
        models.Category.user_id == user_id,
        models.Category.id == category_id
    ).first()
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Wrong category id (not user's)"
        )

@router.get("/", response_model=List[schemas.HabitOut], status_code=status.HTTP_200_OK)
@limiter.limit("30/minute")
@limiter.limit("300/hour")
def HabitsGet(
    request: Request,
    category_id: Optional[int] = None,
    include_archived: Optional[bool] = None,
    sort: Optional[str] = None,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):
    
    today = datetime.now().date()
    yesterday = today - timedelta(days=1)

    habits = db.query(
        models.Habit.id,
        models.Habit.title,
        models.Habit.description,
        models.Habit.emoji,
        models.Habit.category_id,
        models.Category.name.label("category_name"),
        models.Category.emoji.label("category_emoji"),
        models.Habit.target_frequency,
        models.Habit.reminder_time,
        models.Habit.created_at,
        models.Habit.archived_at,
        func.count(
            case(
            (models.HabitCompletion.completed_date == today, 1),
            else_= None)   
        ).label("is_completed_today"),
        func.count(
            case(
            (models.HabitCompletion.completed_date >= today - timedelta(days=today.weekday()), 1),
            else_=None)
        ).label("completions_this_week")   
    ).outerjoin(
        models.Category,
        models.Category.id == models.Habit.category_id
    ).outerjoin(
        models.HabitCompletion,
        models.HabitCompletion.habit_id == models.Habit.id
    ).filter(
        models.Habit.user_id == user.id,
    ).group_by(
        models.Habit.id,
        models.Category.id
    )

    row_number = func.row_number().over(
    order_by=models.HabitCompletion.completed_date.desc()
    ).cast(Integer)

    grouped = db.query(
        models.HabitCompletion.habit_id,
        models.HabitCompletion.completed_date,
        (models.HabitCompletion.completed_date + row_number).label("group"),
    ).subquery()

    habits_current_streak = db.query(
        grouped.c.habit_id,
        func.count().label("streak_days_count"),
        func.max(grouped.c.completed_date).label("streak_end"),
    ).join(
        models.Habit,
        models.Habit.id == grouped.c.habit_id
    ).filter(
        models.Habit.user_id == user.id
    ).group_by(
        grouped.c.habit_id,
        grouped.c.group,
    ).having(
        func.max(grouped.c.completed_date).in_([today, yesterday])
    ).all()
    
    habits_streak = db.query(
        grouped.c.habit_id,
        grouped.c.group,
        func.count().label("streak_days_count")
    ).group_by(
        grouped.c.habit_id,
        grouped.c.group
    ).subquery()

    habits_longest_streak = db.query(
        habits_streak.c.habit_id,
        func.max(
            habits_streak.c.streak_days_count
        ).label("longest_streak")
    ).join(
        models.Habit,
        models.Habit.id == habits_streak.c.habit_id
    ).filter(
        models.Habit.user_id == user.id
    ).group_by(
        habits_streak.c.habit_id
    ).all()

    if category_id:
        habits = habits.filter(
            models.Habit.category_id == category_id
        )
    if not include_archived:
        habits = habits.filter(
            models.Habit.archived_at == None
        )
    if sort:
        sorting = {
            "title_asc": models.Habit.title,
            "title_desc": models.Habit.title.desc(),
            "created_asc": models.Habit.created_at,
            "created_desc": models.Habit.created_at.desc()
        }
        if sort in sorting:
            habits = habits.order_by(
                sorting[sort]
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Wrong filter"
            )
    habits = habits.all()

    current_streaks = {s.habit_id: s.streak_days_count for s in habits_current_streak}
    longest_streaks = {s.habit_id: s.longest_streak for s in habits_longest_streak}

    result = []
    for h in habits:
        result.append({
            **dict(h._mapping),
            "current_streak": current_streaks.get(h.id, 0),
            "longest_streak": longest_streaks.get(h.id, 0),
        })

    return result

@router.get("/{id}", status_code=status.HTTP_200_OK, response_model=schemas.HabitDetailed)
@limiter.limit("60/minute")
def HabitGet(
    request: Request,
    id: int,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    today = datetime.now().date()

    habit = db.query(
        models.Habit.id,
        models.Habit.title,
        models.Habit.description,
        models.Habit.emoji,
        models.Habit.color,
        models.Habit.category_id,
        models.Category.name.label("category_name"),
        models.Category.emoji.label("category_emoji"),
        models.Habit.target_frequency,
        models.Habit.reminder_time,
        models.Habit.created_at,
        models.Habit.archived_at,
        func.count(
            case(
            (models.HabitCompletion.completed_date == today, 1),
            else_=None
        )).label("completed_today"),
        func.count(
            case(
            (models.HabitCompletion.completed_date >= today - timedelta(days=today.weekday()), 1),
            else_=None)
        ).label("completion_this_week"),
        func.count(
            case(
                (models.HabitCompletion.completed_date >= today.replace(day=1), 1),
            else_=None)
        ).label("completion_this_month"),
        (func.count(
            case(
            (models.HabitCompletion.completed_date >= today - timedelta(days=today.weekday()), 1),
            else_=None
            )
        )
        / models.Habit.target_frequency
        ).label("completion_rate_week"),
        (func.count(
            case(
            (models.HabitCompletion.completed_date >= today.replace(day=1), 1),
            else_=None
            )        
        ) / (models.Habit.target_frequency * calendar.monthrange(today.year, today.month)[1] / 7)
        ).label("completion_rate_month")
    ).outerjoin(
        models.Category,
        models.Category.id == models.Habit.category_id
    ).outerjoin(
        models.HabitCompletion,
        models.HabitCompletion.habit_id == models.Habit.id
    ).filter(
        models.Habit.user_id == user.id,
        models.Habit.id == id
    ).group_by(
        models.Habit.id,
        models.Category.id
    ).first()
    if habit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Habit not found"
        )

    row_number = func.row_number().over(
        order_by=models.HabitCompletion.completed_date.desc()
    ).cast(Integer)

    grouped = db.query(
        models.HabitCompletion.habit_id,
        models.HabitCompletion.completed_date,
        (models.HabitCompletion.completed_date + row_number).label("group"),
    ).filter(
        models.HabitCompletion.habit_id == id,
    ).subquery()

    habits_streak = db.query(
        grouped.c.habit_id,
        grouped.c.group,
        func.count().label("streak_days_count"),
        func.max(grouped.c.completed_date).label("streak_end"),
    ).group_by(
        grouped.c.habit_id,
        grouped.c.group,
    ).all()

    yesterday = today - timedelta(days=1)
    current_streak = 0
    longest_streak = 0

    if habits_streak:
        latest = max(habits_streak, key=lambda s: s.streak_end)
        if latest.streak_end in (today, yesterday):
            current_streak = latest.streak_days_count
        longest_streak = max(s.streak_days_count for s in habits_streak)

    weekday_counts = db.query(
        extract("isodow", models.HabitCompletion.completed_date).label("weekday_num"),
        func.count().label("count")
    ).filter(
        models.HabitCompletion.habit_id == id,
    ).group_by(
        extract("isodow", models.HabitCompletion.completed_date)
    ).subquery()

    weekday_max_count = db.query(
        func.max(weekday_counts.c.count)
    ).scalar_subquery()

    weekday_min_count = db.query(
            func.min(weekday_counts.c.count)
        ).scalar_subquery()

    weekday_names = {
            1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday",
            5: "Friday", 6: "Saturday", 7: "Sunday"
        }
    if weekday_max_count is not None:
        best_weekdays = db.query(
            weekday_counts.c.weekday_num
        ).filter(
            weekday_counts.c.count == weekday_max_count
        ).all()
        best_weekdays = [weekday_names[row.weekday_num] for row in best_weekdays]
    else:
        best_weekdays = None
    
    if weekday_min_count is not None:    
        worst_weekdays = db.query(
            weekday_counts.c.weekday_num
        ).filter(
            weekday_counts.c.count == weekday_min_count
        ).all()
        worst_weekdays = [weekday_names[row.weekday_num] for row in worst_weekdays]
    else:
        worst_weekdays = None
    
    return {
        **dict(habit._mapping),
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "best_weekdays": best_weekdays,
        "worst_weekdays": worst_weekdays,
    }

@router.post("/", status_code=status.HTTP_201_CREATED)
@limiter.limit("10/hour")
@limiter.limit("5/minute")
def HabitCreate(
    request: Request,
    habit: schemas.HabitCreate,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    existing_title = existing_habit_title(habit.title, user.id, db)
    if habit.category_id:
        user_category = check_user_category(habit.category_id, user.id, db)

    new_habit = models.Habit(
        title = habit.title,
        description = habit.description,
        emoji = habit.emoji,
        color = habit.color,
        category_id = habit.category_id,
        target_frequency = habit.target_frequency,
        reminder_time = habit.reminder_time,
        user_id = user.id
    )
    db.add(new_habit)
    db.commit()
    return

@router.put("/{id}", status_code=status.HTTP_200_OK)
@limiter.limit("30/hour")
@limiter.limit("5/minute")
def HabitUpdate(
    id: int,
    habit: schemas.HabitUpdate,
    request: Request,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):

    habit_db = find_habit(id, user.id, db)

    if habit.title is not None:
        existing_title = existing_habit_title(habit.title, user.id, db, id)
        habit_db.title = habit.title
    if habit.description is not None:
        habit_db.description = habit.description
    elif habit.description is None and "description" in habit.model_dump(exclude_unset=True):
        habit_db.description = None
    if habit.emoji is not None:
        habit_db.emoji = habit.emoji
    if habit.color is not None:
        habit_db.color = habit.color
    if habit.category_id is not None:
        user_category = check_user_category(habit.category_id, user.id, db)
        habit_db.category_id = habit.category_id
    elif habit.category_id is None and "category_id" in habit.model_dump(exclude_unset=True):
        habit_db.category_id = None
    if habit.target_frequency is not None:
        habit_db.target_frequency = habit.target_frequency
    if habit.reminder_time is not None:
        habit_db.reminder_time = habit.reminder_time
    
    db.commit()
    return

@router.post("/{id}/restore", status_code=status.HTTP_200_OK)
@limiter.limit("20/hour")
def HabitRestore(
    request: Request,
    id: int,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db)):
    
    habit = find_habit(id, user.id, db)   
    if habit.archived_at is None:
        raise HTTPException(400, "Habit is not archived")
    habit.archived_at = None
    db.commit()
    return

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("20/hour")
@limiter.limit("5/minute")
def HabitArchive(
    request: Request,
    id: int,
    user: models.User=Depends(get_current_user), 
    db: Session=Depends(database.get_db)):

    habit = find_habit(id, user.id, db)
    habit.archived_at = datetime.now()
    db.commit()
    return

@router.post("/{id}/complete", status_code=status.HTTP_201_CREATED)
@limiter.limit("60/hour")
@limiter.limit("10/minute")
def HabitComplete(
    id: int,
    note: schemas.CompletionNote,
    request: Request,
    user: models.User=Depends(get_current_user), 
    db: Session=Depends(database.get_db)):

    habit = find_habit(id, user.id, db)
    if note.done_date is None:
        note.done_date = datetime.now().date()
    elif note.done_date > datetime.now().date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Date is in the future"
        )
    check_completion = db.query(
        models.HabitCompletion
    ).filter(
        models.HabitCompletion.habit_id == id,
        models.HabitCompletion.completed_date == note.done_date
    ).first()
    if check_completion is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Completion already marked"
        )
    habit_completion = models.HabitCompletion(
        habit_id = id,
        completed_date = note.done_date,
        note = note.note
    )
        
    db.add(habit_completion)
    db.commit()

    return

@router.delete("/{id}/complete", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("30/hour")
@limiter.limit("5/minute")
def HabitUncomplete(
    request: Request,
    id: int,
    user: models.User=Depends(get_current_user),
    db: Session=Depends(database.get_db),
    done_date: Optional[date]=None):
    
    if done_date is None:
        done_date = datetime.now().date()
    elif done_date > datetime.now().date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Date is in the future"
        )
    habit = find_habit(id, user.id, db)
    habit_completion = db.query(
        models.HabitCompletion
    ).filter(
        models.HabitCompletion.habit_id == id,
        models.HabitCompletion.completed_date == done_date
    ).first()
    if habit_completion is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Habit completion not found"
        )
    db.delete(habit_completion)
    db.commit()
    
    return