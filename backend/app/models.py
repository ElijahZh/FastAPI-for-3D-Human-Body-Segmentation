import uuid
from pydantic import EmailStr, BeforeValidator, conlist, model_validator, BaseModel, RootModel, field_validator
import json
from sqlmodel import Field, Relationship, SQLModel
import re
from typing import Annotated, Literal
from typing_extensions import Self
from datetime import datetime
import math
from sqlalchemy import Column, JSON
from enum import Enum
from zoneinfo import ZoneInfo
from fastapi_seg.backend.app.current_time import get_current_time
from fastapi import Form


# Shared properties
class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    username: str = Field(unique=True, max_length=50)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)

def password_rules(value: str) -> str:
    if len(re.findall(r"[A-Z]", value)) < 1:
        raise ValueError("Password must include at least one uppercase letter.")

    if len(re.findall(r"\d", value)) < 1:
        raise ValueError("Password must include at least one numbers.")

    if len(re.findall(r"[!@#$%^&*(),.?\":{}|<>\-_]", value)) < 1:
        raise ValueError("Password must include at least one of the following symbols !@#$%^&*(),.?\":{}|<>-_")

    return value

PasswordStrict = Annotated[str, BeforeValidator(password_rules)]
# lambda: return a function, not calling it
OptionalPasswordStrict = Annotated[str | None, BeforeValidator(lambda v: password_rules(v) if v is not None else None)]
# Properties to receive via API on creation
"""
Used internally, e.g., by admins
"""
class UserCreate(UserBase):
    password: PasswordStrict = Field(min_length=8, max_length=40)

"""
Used publicly, when an external user registers themselves, UserRegister is for external, untrusted input, 
so it shouldn't inherit any fields like is_active, is_superuser, etc., 
which belong to UserBase and are managed by the backend.
"""
class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: PasswordStrict = Field(min_length=8, max_length=40)
    # or `password: Annotated[str, Depends(password_rules)] = Field(min_length=8, max_length=40)`
    username: str = Field(max_length=50)
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on update, all are optional
"""
Used internally, e.g., by admins
"""
class UserUpdate(UserBase):
    email: EmailStr | None = Field(default=None, max_length=255)  # type: ignore
    username: str | None = Field(default=None, max_length=50)
    full_name: str | None = Field(default=None, max_length=255)  # for the sake of clarity and symmetry
    password: OptionalPasswordStrict = Field(default=None, min_length=8, max_length=40)
    """
    If you don't override is_active and is_superuser, then Their types remain bool (non-optional).
    They default to True and False respectively. 
    So in UserUpdate, even if the admin omits them in the payload, the model will parse them as boolean unless
    you use .dict(exclude_unset=True) then it remains unchanged.
    """
    # is_active: bool | None = None
    # is_superuser: bool | None = None

"""
Used publicly
"""
class UserUpdateMe(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    username: str | None = Field(default=None, max_length=50)
    full_name: str | None = Field(default=None, max_length=255)

class UpdatePassword(SQLModel):
    # current_password: str = Field(min_length=8, max_length=40)
    current_password: str  # No Field(...), no hints
    new_password: PasswordStrict = Field(min_length=8, max_length=40)


# Database model, database table inferred from class name
class User(UserBase, table=True):
    """
    table=True: tells SQLModel this class defines a database table.
    default_factory: Used when you want the default value to be computed dynamically at runtime.
    items: a relationship to another table (Item), with back_populates="owner" → inverse relationship on Item
    cascade_delete=True → if a user is deleted, their items are also deleted.
    """
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    created_time: datetime | None = Field(default_factory=get_current_time, nullable=True)

    """
    `items` is not a database column, It's a Python-side relationship: 
    lets you do user.items to get the actual Item object.
    """
    items: list["Item"] = Relationship(back_populates="owner", cascade_delete=True)

# Properties to return via API, id is always required
"""
Both Internally
"""
class UserPublic(UserBase):
    id: uuid.UUID


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


# class ItemBase(SQLModel):
#     filename: str = Field(min_length=1, max_length=255)
#     description: str | None = Field(default=None, max_length=255)
#
# RotationVec = conlist(float, min_length=3, max_length=3)
# class ItemCreate(ItemBase):
#     """
#     ItemCreate is meant to allow user send data, so don't put id, file_path, file_size, uploaded_at etc. here, only
#     data user can send.
#     Lists are mutable, and using default=[[...]] directly can lead to unexpected behavior (shared across instances).
#     default_factory ensures a new list is created each time. default_factory must be passed a function — not a value.
#     So use lambda for it.
#     """
#     rotations: list[RotationVec] = Field(default_factory=lambda: [[0.0, math.pi / 2, 0.0]])
#     unit: Literal["mm", "cm", "m", "inch", "feet"] = "mm"

# RotationVec = conlist(float, min_length=3, max_length=3)
class RotationVec(RootModel[conlist(float, min_length=3, max_length=3)]):
    pass

class UnitEnum(str, Enum):
    mm = "mm"
    cm = "cm"
    m = "m"
    inch = "inch"
    feet = "feet"

class SegModelName(str, Enum):
    pt3 = "pt3"
    pn2 = "pn2"
    spcnn = "spcnn"

class ItemBase(SQLModel):
    description: str | None = Field(default="", max_length=255, nullable=True)
    # when upload along with file, it is multipart/form-data form, which treats everything excepts files as plain string
    rotations: list[RotationVec] | str = Field(default_factory=lambda: "[[-1.5707963267948966, 0.0, 0.0], [0.0, -1.5707963267948966, 0.0]]", sa_column=Column(JSON))
    # unit: Literal["mm", "cm", "m", "inch", "feet"] = "mm"
    unit: UnitEnum = Field(default=UnitEnum.mm)

    @field_validator("rotations", mode="before")
    @classmethod
    def parse_rotations(cls, v):
        if isinstance(v, str):
            try:
                raw_list = json.loads(v)
                return [RotationVec(r) for r in raw_list]
            except Exception as e:
                raise ValueError(f"Invalid format for rotations: {e}")
        return v

    def get_serializable_rotations(self) -> list[list[[float]]]:
        return [r.root if isinstance(r, RotationVec) else r for r in self.rotations]

class ItemCreate(ItemBase):
    pass

class ItemCreateWithModelName(ItemCreate):
    model_name: SegModelName = Field(default=SegModelName.pn2)

    @classmethod
    def as_form(cls, description: str = Form(""), rotations: str = Form("[[-1.5707963267948966, 0.0, 0.0], [0.0, -1.5707963267948966, 0.0]]"),
                unit: str = Form("mm"), model_name: str = Form("pn2")):
        return cls(
            description=description,
            rotations=rotations,
            unit=unit,
            model_name=model_name,
        )

class ItemUpdate(SQLModel):
    description: str | None = Field(default=None, max_length=255)
    rotations: list[RotationVec] | str | None = None
    unit: Literal["mm", "cm", "m", "inch", "feet"] | None = None

    @model_validator(mode="after")
    def validate_rotations(self) -> Self:
        if "rotations" in self.model_fields_set and self.rotations is None:
            raise ValueError("Field 'rotations' cannot be null. Either omit it or provide a value.")
        return self

    @model_validator(mode="after")
    def validate_unit(self) -> Self:
        if "unit" in self.model_fields_set and self.unit is None:
            raise ValueError("Field 'unit' cannot be null. Either omit it or provide a value.")
        return self


class Item(ItemBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    filename: str = Field(min_length=1, max_length=255)
    file_path: str = Field(min_length=1, max_length=255)
    # extension: str = Field(min_length=1, max_length=10)
    file_size: int = Field(ge=0)
    uploaded_time: datetime = Field(default_factory=get_current_time().replace(microsecond=0))
    uploaded_id: uuid.UUID = Field(default_factory=uuid.uuid4, index=True)
    """
    filename is given through UploadFile, so not user input,
    foreign_key="user.id" uses the table name, not the class name.
    By default, the table name is the lowercase version of the class name.
    nullable=False: This relationship is required — every item must belong to a user.
    ondelete="CASCADE": If the user is deleted, this item will also be automatically deleted in the DB.
    """
    owner_id: uuid.UUID = Field(default=None, foreign_key="user.id", nullable=True, ondelete="CASCADE")
    """
    `Owner` is not a database column, item.owner to get the actual User object
    """
    owner: User | None = Relationship(back_populates="items")
    """
    override rotations for SQL input
    """
    rotations: list[list[float]] = Field(sa_column=Column(JSON))


class ItemPublic(ItemBase):
    id: uuid.UUID
    filename: str
    owner_id: uuid.UUID | None


class ItemsPublic(SQLModel):
    data: list[ItemPublic]
    count: int


# Generic message
class Message(SQLModel):
    message: str


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    sub: str | None = None


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=40)

