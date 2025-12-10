import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import col, delete, func, select

from fastapi_seg.backend.app import crud
from fastapi_seg.backend.app.api.deps import CurrentUser, SessionDep, get_current_active_superuser
from fastapi_seg.backend.app.core.config import settings
from fastapi_seg.backend.app.core.security import get_password_hash, verify_password, jwt_decode
from fastapi_seg.backend.app.models import (Item, Message, UpdatePassword, User, UserCreate, UserPublic, UsersPublic,
                                            UserRegister, UserUpdate, UserUpdateMe)

from fastapi_seg.backend.app.utils import generate_verification_token, generate_verification_email, send_email
import jwt

router = APIRouter(prefix="/users", tags=["users"])
@router.get("/", dependencies=[Depends(get_current_active_superuser)], response_model=UsersPublic)
def read_users(session: SessionDep, skip: int = 0, limit: int = 100) -> Any:
    """
        Retrieve users.
        func.count() is SQLAlchemy’s way of saying: SELECT COUNT(*), select_from(User) tells SQLAlchemy what table to
        count from — in this case, the User model, which maps to the user table.
        equals to: SELECT COUNT(*) FROM user;
    """
    count_statement = select(func.count()).select_from(User)
    """
    .one() tells SQLAlchemy/SQLModel: "I expect exactly one row to be returned from this query."
    If that's not the case:
    ❌ If zero rows are returned → raises NoResultFound
    ❌ If more than one row → raises MultipleResultsFound
    ✅ If exactly one row → returns it
    When the select has a single column (like select(func.count())), .one() returns just the scalar, not a tuple.
    """
    count = session.exec(count_statement).one()

    statement = select(User).offset(skip).limit(limit)
    """
    .all() returns a list of all rows matched by the SQL query.
    """
    users = session.exec(statement).all()

    return UsersPublic(data=users, count=count)

@router.post("/", dependencies=[Depends(get_current_active_superuser)], response_model=UserPublic)
def create_user(*, session: SessionDep, user_in: UserCreate) -> Any:
    """
    Create new user.
    """
    user = crud.get_user_by_email(session=session, email=user_in.email)
    if user:
        raise HTTPException(status_code=400, detail="The user with this email already exists in the system.")
    user = crud.get_user_by_username(session=session, username=user_in.username)
    if user:
        raise HTTPException(status_code=400, detail="The user with this username already exists in the system.")

    user = crud.create_user(session=session, user_create=user_in)
    # if settings.emails_enabled and user_in.email:
    #     email_data = generate_new_account_email(email_to=user_in.email,
    #                                             username=user_in.email,
    #                                             password=user_in.password
    #                                             )
    #     send_email(email_to=user_in.email, subject=email_data.subject, html_content=email_data.html_content)
    return user


@router.patch("/me", response_model=UserPublic)
def update_user_me(*, session: SessionDep, user_in: UserUpdateMe, current_user: CurrentUser) -> Any:
    """
    Update own user.
    """
    if user_in.email:
        existing_user = crud.get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != current_user.id:
            raise HTTPException(status_code=409, detail="User with this email already exists")
    if user_in.username:
        existing_user = crud.get_user_by_username(session=session, username=user_in.username)
        if existing_user and existing_user.id != current_user.id:
            raise HTTPException(status_code=409, detail="User with this username already exists")

    user_data = user_in.model_dump(exclude_unset=True)
    current_user.sqlmodel_update(user_data)
    session.add(current_user)
    session.commit()
    session.refresh(current_user)
    return current_user

@router.get("/me", response_model=UserPublic)
def read_user_me(current_user: CurrentUser) -> Any:
    """
    Get current user.
    """
    return current_user


@router.delete("/me", response_model=Message)
def delete_user_me(session: SessionDep, current_user: CurrentUser) -> Any:
    """
    Delete own user.
    """
    if current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Super users are not allowed to delete themselves")
    session.delete(current_user)
    session.commit()
    return Message(message="User deleted successfully")


# Test Success
@router.post("/signup", response_model=Message)
def register_user(session: SessionDep, user_in: UserRegister) -> Any:
    """
    Create new user without the need to be logged in.
    """
    user = crud.get_user_by_email(session=session, email=user_in.email)
    if user:
        raise HTTPException(status_code=400, detail="The user with this email already exists in the system")
    user = crud.get_user_by_username(session=session, username=user_in.username)
    if user:
        raise HTTPException(status_code=400, detail="The user with this username already exists in the system")

    user_create = UserCreate.model_validate(user_in)
    user_create_data = user_create.model_dump()
    # print(user_create_data)
    token = generate_verification_token(user_create_data)
    email_data = generate_verification_email(email_to=user_create_data["email"], username=user_create_data["username"], token=token)
    send_email(
        email_to=user_create_data["email"],
        subject=email_data.subject,
        html_content=email_data.html_content,
    )
    return Message(message="Verification email sent")
    # user = crud.create_user(session=session, user_create=user_create)
    # return user


# Test Success
@router.post("/verify", response_model=Message)
def verify_user(token: str, session: SessionDep) -> Message:
    payload = jwt_decode(token)

    if crud.get_user_by_email(session=session, email=payload["email"]):
        return Message(message="Account already verified.")

    filtered_data = {k: v for k, v in payload.items() if k in UserCreate.model_fields}
    user_create = UserCreate(**filtered_data)
    user = crud.create_user(session=session, user_create=user_create)

    # Auto-login newly created user
    # access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    # token = Token(access_token=security.create_access_token(user.id, expires_delta=access_token_expires))
    # return token

    return Message(message="Account created and verified.")


@router.get("/{user_id}", response_model=UserPublic)
def read_user_by_id(user_id: uuid.UUID, session: SessionDep, current_user: CurrentUser) -> Any:
    """
    Get a specific user by id.
    """
    user = session.get(User, user_id)
    if user == current_user:
        return user
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="The user doesn't have enough privileges")
    return user

@router.patch("/{user_id}", dependencies=[Depends(get_current_active_superuser)], response_model=UserPublic)
def update_user(*, session: SessionDep, user_id: uuid.UUID, user_in: UserUpdate) -> Any:
    """
    Update a user.
    """
    db_user = session.get(User, user_id)
    if not db_user:
        raise HTTPException(status_code=404, detail="The user with this id does not exist in the system")

    if user_in.email:
        existing_user = crud.get_user_by_email(session=session, email=user_in.email)
        if existing_user and existing_user.id != user_id:
            raise HTTPException(status_code=409, detail="User with this email already exists")
    if user_in.username:
        existing_user = crud.get_user_by_username(session=session, username=user_in.username)
        if existing_user and existing_user.id != user_id:
            raise HTTPException(status_code=409, detail="User with this username already exists")

    db_user = crud.update_user(session=session, db_user=db_user, user_in=user_in)
    return db_user


@router.delete("/{user_id}", dependencies=[Depends(get_current_active_superuser)])
def delete_user(session: SessionDep, current_user: CurrentUser, user_id: uuid.UUID) -> Message:
    """
    Delete a user.
    """
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user == current_user:
        raise HTTPException(status_code=403, detail="Super users are not allowed to delete themselves")
    statement = delete(Item).where(col(Item.owner_id) == user_id)
    session.exec(statement)  # type: ignore
    session.delete(user)
    session.commit()
    return Message(message="User deleted successfully")

