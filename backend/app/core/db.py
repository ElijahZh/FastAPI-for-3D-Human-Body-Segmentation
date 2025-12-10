from sqlmodel import Session, create_engine, select

from fastapi_seg.backend.app import crud
from fastapi_seg.backend.app.core.config import settings
from fastapi_seg.backend.app.models import User, UserCreate

engine = create_engine(str(settings.SQLALCHEMY_DATABASE_URI))


# make sure all SQLModel models are imported (app.models) before initializing DB
# otherwise, SQLModel might fail to initialize relationships properly
# for more details: https://github.com/fastapi/full-stack-fastapi-template/issues/28

"""
Two Ways to Create Database Tables in SQLModel
Option 1: SQLModel.metadata.create_all(engine)
Immediately creates all missing tables based on your current Python models
Won’t touch tables that already exist
Won’t detect changes like renamed columns, added fields, etc.
Best for quick local prototyping or development

Option 2: Alembic Migrations
Proper version-controlled schema evolution system
Tracks changes over time (new columns, renamed tables, removed constraints)
Best for production and long-term maintainability

example in bash:
alembic init alembic                 # initialize once
alembic revision --autogenerate -m   "Add new fields"
alembic upgrade head                 # apply migrations
"""


# Test Alembic Migration Success
def init_db(session: Session) -> None:
    # Tables should be created with Alembic migrations
    # But if you don't want to use migrations, create
    # the tables un-commenting the next lines
    from sqlmodel import SQLModel

    # This works because the models are already imported and registered from app.models
    # This line is for quick prototyping and bypasses Alembic. (First time create table)
    # SQLModel.metadata.create_all(engine)

    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    if not user:
        user_in = UserCreate(
            email=settings.FIRST_SUPERUSER,
            username=settings.FIRST_SUPERUSER_USERNAME,
            password=settings.FIRST_SUPERUSER_PASSWORD,
            is_superuser=True,
        )
        user = crud.create_user(session=session, user_create=user_in)