import uuid
from typing import Any

from sqlmodel import Session, select

from fastapi_seg.backend.app.core.security import get_password_hash, verify_password
from fastapi_seg.backend.app.models import Item, ItemCreate, User, UserCreate, UserUpdate
from datetime import datetime


def create_user(*, session: Session, user_create: UserCreate) -> User:
    """
    session: Session: SQLModel/SQLAlchemy session used to interact with the database
    user_create: UserCreate: a validated Pydantic/SQLModel input object (usually from API payload)
    -> User: the function returns a User DB object
    model_validate(...) safely transfers fields from UserCreate into User, and lets you override fields like hashed_password.
    """
    """
    | id (uuid) | email  | username | hashed_password | is_active | is_superuser  | created_time  |
    | --------- | ------ | -------- | ----------------| ----------| ------------- | ------------  |
    | UUID      | string | string   | string          | bool      | bool          | datetime      |

    """
    db_obj = User.model_validate(
        user_create, update={"hashed_password": get_password_hash(user_create.password)}
    )
    session.add(db_obj)        # stage the object
    session.commit()           # write to DB
    session.refresh(db_obj)    # reload from DB (e.g., get auto-generated id)
    return db_obj

def update_user(*, session: Session, db_user: User, user_in: UserUpdate) -> Any:
    user_data = user_in.model_dump(exclude_unset=True)
    extra_data = {}
    if "password" in user_data:
        password = user_data["password"]
        hashed_password = get_password_hash(password)
        extra_data["hashed_password"] = hashed_password
    """
    user_data doesn't remove `password`, extra_data include "hashed_password" only
    sqlmodel_update: user_data could be BaseModel or Dict, extra_data is Dict, but in the function, they just combined
    when user_data is Dict, and only valid key will be updated. Put 'hashed_password" in user_data still works, put it 
    in the extra_data help clarify the hashed_password is extra information not provided by user input.
    """
    db_user.sqlmodel_update(user_data, update=extra_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def get_user_by_email(*, session: Session, email: str) -> User | None:
    statement = select(User).where(User.email == email)
    session_user = session.exec(statement).first()
    return session_user

def get_user_by_username(*, session: Session, username: str) -> User | None:
    statement = select(User).where(User.username == username)
    session_user = session.exec(statement).first()
    return session_user


def authenticate(*, session: Session, email: str | None = None, username: str | None = None, password: str) -> User | None:
    if email is not None:
        db_user = get_user_by_email(session=session, email=email)
    elif username is not None:
        db_user = get_user_by_username(session=session, username=username)
    else:
        return None

    if db_user is None:
        # not existing
        return None
    if not verify_password(password, db_user.hashed_password):
        return None
    return db_user


def create_item(*, session: Session, item_in: ItemCreate, file_path: str, file_size: int, uploaded_at: datetime,
                uploaded_id: uuid.UUID, owner_id: uuid.UUID) -> Item:

    db_item = Item.model_validate(item_in, update={"owner_id": owner_id,
                                                   "file_path": file_path,
                                                   "file_size": file_size,
                                                   "uploaded_at": uploaded_at,
                                                   "uploaded_id": uploaded_id
                                                   }
                                  )
    session.add(db_item)
    session.commit()
    session.refresh(db_item)
    return db_item
