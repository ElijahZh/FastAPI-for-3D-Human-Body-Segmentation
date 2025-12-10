import uuid
from typing import Any
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, UploadFile
from sqlmodel import func, select

from fastapi_seg.backend.app.api.deps import CurrentUser, SessionDep
from fastapi_seg.backend.app.models import Item, ItemCreate, ItemPublic, ItemsPublic, ItemUpdate, Message
from fastapi_seg.backend.app.api.utils import save_upload_file
from fastapi_seg.backend.app.core.config import settings
from fastapi_seg.backend.app.current_time import get_current_time
import os

router = APIRouter(prefix="/items", tags=["items"])

@router.get("/", response_model=ItemsPublic)
def read_items(session: SessionDep, current_user: CurrentUser, skip: int = 0, limit: int = 100) -> Any:
    """
    Retrieve items.
    """
    if current_user.is_superuser:
        count_statement = select(func.count()).select_from(Item)
        count = session.exec(count_statement).one()
        statement = select(Item).offset(skip).limit(limit)
        items = session.exec(statement).all()
    else:
        count_statement = (select(func.count()).select_from(Item).where(Item.owner_id == current_user.id))
        count = session.exec(count_statement).one()
        statement = (select(Item).where(Item.owner_id == current_user.id).offset(skip).limit(limit))
        items = session.exec(statement).all()

    return ItemsPublic(data=items, count=count)


@router.get("/{id}", response_model=ItemPublic)
def read_item(session: SessionDep, current_user: CurrentUser, id: uuid.UUID) -> Any:
    """
    Get item by ID.
    """
    item = session.get(Item, id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    if not current_user.is_superuser and (item.owner_id != current_user.id):
        raise HTTPException(status_code=400, detail="Not enough permissions")
    return item


@router.post("/", response_model=ItemsPublic)
async def create_items(*, session: SessionDep, current_user: CurrentUser, item_in: ItemCreate,
                       upload_files: list[UploadFile]) -> Any:
    items: list[Item] = []
    uploaded_time = get_current_time().replace(microsecond=0)
    uploaded_id = uuid.uuid4()
    for upload_file in upload_files:
        file_path = await save_upload_file(upload_file=upload_file, username=current_user.username,
                                           upload_time=uploaded_time, base_dir=settings.UPLOAD_DIR)
        file_size = os.path.getsize(file_path)
        item = Item.model_validate(item_in, update={"owner_id": current_user.id,
                                                    "file_path": file_path,
                                                    "file_size": file_size,
                                                    "uploaded_time": uploaded_time,
                                                    "uploaded_id": uploaded_id}
                                   )
        session.add(item)
        session.commit()
        session.refresh(item)
        items.append(item)
    return ItemsPublic(data=[ItemPublic.model_validate(val) for val in items], count=len(items))


@router.post("/file", response_model=ItemPublic)
async def create_item(*, session: SessionDep, current_user: CurrentUser, item_in: ItemCreate,
                      upload_file: UploadFile) -> Any:
    """
    Create new item.
    """
    uploaded_time = get_current_time().replace(microsecond=0)
    uploaded_id = uuid.uuid4()
    file_path = await save_upload_file(upload_file=upload_file, username=current_user.username,
                                       upload_time=uploaded_time, base_dir=settings.UPLOAD_DIR)
    file_size = os.path.getsize(file_path)

    item = Item.model_validate(item_in, update={"owner_id": current_user.id,
                                                "file_path": file_path,
                                                "file_size": file_size,
                                                "uploaded_time": uploaded_time,
                                                "uploaded_id": uploaded_id}
                               )
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


@router.put("/{id}", response_model=ItemPublic)
def update_item(*, session: SessionDep, current_user: CurrentUser, id: uuid.UUID, item_in: ItemUpdate) -> Any:
    """
    Update an item.
    """
    item = session.get(Item, id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    if not current_user.is_superuser and (item.owner_id != current_user.id):
        raise HTTPException(status_code=400, detail="Not enough permissions")
    """
    A field is unset when:
    It was not provided in the input and It has no default or default factory, or
    It was defined as ... | None = None and not included in the request.
    """
    update_dict = item_in.model_dump(exclude_unset=True)
    item.sqlmodel_update(update_dict)
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


@router.delete("/{id}")
def delete_item(session: SessionDep, current_user: CurrentUser, id: uuid.UUID) -> Message:
    """
    Delete an item.
    """
    item = session.get(Item, id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    if not current_user.is_superuser and (item.owner_id != current_user.id):
        raise HTTPException(status_code=400, detail="Not enough permissions")
    session.delete(item)
    session.commit()
    return Message(message="Item deleted successfully")





