from typing import Any, Annotated
from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, UploadFile, Form, HTTPException, Request, File, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from fastapi_seg.backend.app.api.deps import SessionDep
from fastapi_seg.backend.app.core.security import get_password_hash
from fastapi_seg.backend.app.models import (User, UserPublic, ItemsPublic, ItemCreate, ItemCreateWithModelName, Item)
from fastapi_seg.backend.app.api.utils import save_upload_file, filter_and_unzip_files
from fastapi_seg.backend.app.core.config import settings
from fastapi_seg.backend.app.current_time import get_current_time
from fastapi_seg.backend.app.job_tracker import job_tracker
import os
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
from fastapi_seg.backend.app.seg.run_seg import dummy_seg, seg_3D_body, seg_body_job, seg_body_no_job
from pathlib import Path
from zoneinfo import ZoneInfo




router = APIRouter(prefix="/private", tags=["private"])


class PrivateUserCreate(BaseModel):
    email: str
    username: str
    password: str
    full_name: str
    is_active: bool = True
    is_superuser: bool = False

    # is_verified: bool = True


# test success
@router.post("/users/", response_model=UserPublic)
def create_user(user_in: PrivateUserCreate, session: SessionDep) -> Any:
    """
    Create a new user.
    """

    user = User(
        email=user_in.email,
        username=user_in.username if user_in.username is not None else user_in.full_name,
        full_name=user_in.full_name,
        hashed_password=get_password_hash(user_in.password),
    )

    session.add(user)
    session.commit()

    return user

# @router.post("/file_model")
# async def create_items_with_model(*, session: SessionDep,
#                                   request: Request,
#                                   input_item: Annotated[ItemCreateWithModelName, Depends(ItemCreateWithModelName.as_form)],
#                                   upload_files: list[UploadFile]) -> Any:
#     """
#     upload files, save them, and segment them for return
#
#     """
#     """
#     In FastAPI, if you're using **multipart/form-data**, you cannot use a Pydantic BaseModel directly
#     as a body parameter (item_in: ItemCreate = Body(...)), because:
#     multipart/form-data sends each field as a string, and Pydantic models expect a single cohesive object
#     (like a JSON dictionary).
#     So yes, when using multipart/form-data, you must flatten everything into Form(...) parameters and reconstruct the
#     model manually if needed.
#     """
#     items: list[Item] = []
#
#     uploaded_time = get_current_time().replace(microsecond=0)
#
#     uploaded_id = uuid.uuid4()
#     # print([file.filename for file in upload_files])
#
#     item_create_with_model = input_item
#     item_create_with_model_dict = item_create_with_model.model_dump()
#     model_name = item_create_with_model_dict.pop("model_name")
#     item_create = ItemCreate.model_validate(item_create_with_model_dict)
#     file_paths = []
#     for upload_file in upload_files:
#         file_path = await save_upload_file(upload_file=upload_file, username="private",
#                                            upload_time=uploaded_time, base_dir=settings.UPLOAD_DIR)
#         file_size = os.path.getsize(file_path)
#         item = Item.model_validate(item_create, update={"file_path": file_path,
#                                                         "file_size": file_size,
#                                                         "uploaded_time": uploaded_time,
#                                                         "uploaded_id": uploaded_id,
#                                                         "filename": upload_file.filename,
#                                                         "rotations": item_create.get_serializable_rotations()}
#                                    )
#         # print(os.path.abspath(file_path))
#         session.add(item)
#         session.commit()
#         session.refresh(item)
#         items.append(item)
#         file_paths.append(file_path)
#
#     scan_files = await filter_and_unzip_files(file_paths)
#
#     segmentation_result_file_paths: dict[str, list[str]] = dummy_seg(scan_files)
#     # if model_name == "pn2":
#     #     model = request.app.state.seg_model_pn2
#     #     config_file = request.app.state.seg_config_pn2
#     #     # config_file = Path(os.path.dirname(os.path.abspath(__file__))).parent.parent / f"seg/model/{model_name}_seg_config.py"
#     # else:
#     #     raise ValueError("Not valid model name")
#     # model = model.eval()
#     #
#     # segmentation_result_file_paths: dict[str, list[str]] = await run_in_threadpool(seg_3D_body, scan_files, model, item_create.get_serializable_rotations(), config_file)
#
#     root_base_dir = Path(*Path(scan_files[0]).parts[:3])  # uploads/username/time_str
#     with NamedTemporaryFile(delete=False, suffix=".zip") as tmp_zip:
#         with ZipFile(tmp_zip.name, "w", ZIP_DEFLATED) as zipf:
#             for folder, file_list in segmentation_result_file_paths.items():
#                 for full_path in file_list:
#                     arcname = os.path.relpath(full_path, start=root_base_dir)
#                     zipf.write(full_path, arcname=arcname)
#         zip_path = tmp_zip.name
#
#
#     return FileResponse(path=zip_path, filename=f"{root_base_dir.parts[2]}.zip", media_type="application/zip")


# TODO create a ItemFormWithModel class, in parameters, convert multiple forms into one ItemFormWithModel


# @router.post("/file_model")
# async def create_items_with_model(*, session: SessionDep,
#                                   request: Request,
#                                   description: str = Form(default="", max_length=255),
#                                   rotations: str = Form(default="[[-1.5707963267948966, 0.0, 0.0], [0.0, -1.5707963267948966, 0.0]]"),
#                                   unit: str = Form(default="mm"),
#                                   model_name: str = Form(default="pn2"),
#                                   upload_files: list[UploadFile] = File(...)) -> Any:
#     """
#     upload files, save them, and segment them for return
#
#     """
#     """
#     In FastAPI, if you're using **multipart/form-data**, you cannot use a Pydantic BaseModel directly
#     as a body parameter (item_in: ItemCreate = Body(...)), because:
#     multipart/form-data sends each field as a string, and Pydantic models expect a single cohesive object
#     (like a JSON dictionary).
#     So yes, when using multipart/form-data, you must flatten everything into Form(...) parameters and reconstruct the
#     model manually if needed.
#     """
#     items: list[Item] = []
#
#     uploaded_time = get_current_time().replace(microsecond=0)
#
#     uploaded_id = uuid.uuid4()
#     # print([file.filename for file in upload_files])
#
#     # this step will parse
#     try:
#         item_create_with_model = ItemCreateWithModelName(description=description, rotations=rotations, unit=unit,
#                                                          model_name=model_name)
#     except Exception as e:
#         raise HTTPException(status_code=422, detail=str(e))
#     item_create_with_model_dict = item_create_with_model.model_dump()
#     model_name = item_create_with_model_dict.pop("model_name")
#     item_create = ItemCreate.model_validate(item_create_with_model_dict)
#     file_paths = []
#     for upload_file in upload_files:
#         file_path = await save_upload_file(upload_file=upload_file, username="private",
#                                            upload_time=uploaded_time, base_dir=settings.UPLOAD_DIR)
#         file_size = os.path.getsize(file_path)
#         item = Item.model_validate(item_create, update={"file_path": file_path,
#                                                         "file_size": file_size,
#                                                         "uploaded_time": uploaded_time,
#                                                         "uploaded_id": uploaded_id,
#                                                         "filename": upload_file.filename,
#                                                         "rotations": item_create.get_serializable_rotations()}
#                                    )
#         # print(os.path.abspath(file_path))
#         session.add(item)
#         session.commit()
#         session.refresh(item)
#         items.append(item)
#         file_paths.append(file_path)
#
#     scan_files = await filter_and_unzip_files(file_paths)
#
#     # segmentation_result_file_paths: dict[str, list[str]] = dummy_seg(scan_files)
#     if model_name == "pn2":
#         model = request.app.state.seg_model_pn2
#         config_file = request.app.state.seg_config_pn2
#         # config_file = Path(os.path.dirname(os.path.abspath(__file__))).parent.parent / f"seg/model/{model_name}_seg_config.py"
#     else:
#         raise ValueError("Not valid model name")
#     model = model.eval()
#
#
#     # segmentation_result_file_paths: dict[str, list[str]] = await run_in_threadpool(seg_3D_body_old, scan_files, model, item_create.get_serializable_rotations(), config_file)
#     root_base_dir = Path(*Path(scan_files[0]).parts[:3])  # uploads/username/time_str
#     with NamedTemporaryFile(delete=False, suffix=".zip") as tmp_zip:
#         with ZipFile(tmp_zip.name, "w", ZIP_DEFLATED) as zipf:
#             for folder, file_list in segmentation_result_file_paths.items():
#                 for full_path in file_list:
#                     arcname = os.path.relpath(full_path, start=root_base_dir)
#                     zipf.write(full_path, arcname=arcname)
#         zip_path = tmp_zip.name
#
#
#     return FileResponse(path=zip_path, filename=f"{root_base_dir.parts[2]}.zip", media_type="application/zip")



@router.post("/file_model_download")
async def create_items_with_model(*, session: SessionDep,
                                  request: Request,
                                  background_tasks: BackgroundTasks,
                                  description: str = Form(default="", max_length=255),
                                  rotations: str = Form(default="[[-1.5707963267948966, 0.0, 0.0], [0.0, -1.5707963267948966, 0.0]]"),
                                  unit: str = Form(default="mm"),
                                  model_name: str = Form(default="pn2"),
                                  upload_files: list[UploadFile] = File(...)) -> Any:
    """
    upload files, save them, and segment them for return

    """
    items: list[Item] = []
    uploaded_time = get_current_time().replace(microsecond=0)
    uploaded_id = uuid.uuid4()

    # this step will parse
    try:
        item_create_with_model = ItemCreateWithModelName(description=description, rotations=rotations, unit=unit,
                                                         model_name=model_name)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))
    item_create_with_model_dict = item_create_with_model.model_dump()
    model_name = item_create_with_model_dict.pop("model_name")
    item_create = ItemCreate.model_validate(item_create_with_model_dict)
    file_paths = []
    for upload_file in upload_files:
        file_path = await save_upload_file(upload_file=upload_file, username="private",
                                           upload_time=uploaded_time, base_dir=settings.UPLOAD_DIR)
        file_size = os.path.getsize(file_path)
        item = Item.model_validate(item_create, update={"file_path": file_path,
                                                        "file_size": file_size,
                                                        "uploaded_time": uploaded_time,
                                                        "uploaded_id": uploaded_id,
                                                        "filename": upload_file.filename,
                                                        "rotations": item_create.get_serializable_rotations()}
                                   )
        session.add(item)
        session.commit()
        session.refresh(item)
        items.append(item)
        file_paths.append(file_path)

    scan_files = await filter_and_unzip_files(file_paths)

    # segmentation_result_file_paths: dict[str, list[str]] = dummy_seg(scan_files)
    if model_name == "pn2":
        model = request.app.state.seg_model_pn2
        config_file = request.app.state.seg_config_pn2
    else:
        raise ValueError("Not valid model name")
    model = model.eval()

    zip_info = seg_body_no_job(file_paths=scan_files, model=model, rotations=item_create.get_serializable_rotations(), config_file=config_file)
    if not zip_info or not os.path.exists(zip_info["path"]):
        raise HTTPException(status_code=404, detail="Zip file not found")

    return FileResponse(**zip_info)



@router.post("/file_model")
async def create_items_with_model(*, session: SessionDep,
                                  request: Request,
                                  background_tasks: BackgroundTasks,
                                  description: str = Form(default="", max_length=255),
                                  rotations: str = Form(default="[[-1.5707963267948966, 0.0, 0.0], [0.0, -1.5707963267948966, 0.0]]"),
                                  unit: str = Form(default="mm"),
                                  model_name: str = Form(default="pn2"),
                                  upload_files: list[UploadFile] = File(...)) -> Any:
    """
    upload files, save them, and segment them for return

    """
    """
    In FastAPI, if you're using **multipart/form-data**, you cannot use a Pydantic BaseModel directly
    as a body parameter (item_in: ItemCreate = Body(...)), because:
    multipart/form-data sends each field as a string, and Pydantic models expect a single cohesive object
    (like a JSON dictionary).
    So yes, when using multipart/form-data, you must flatten everything into Form(...) parameters and reconstruct the
    model manually if needed.
    You can define background tasks to be run after returning a response.
    """
    items: list[Item] = []

    uploaded_time = get_current_time().replace(microsecond=0)

    uploaded_id = uuid.uuid4()

    # this step will parse
    try:
        item_create_with_model = ItemCreateWithModelName(description=description, rotations=rotations, unit=unit,
                                                         model_name=model_name)
    except Exception as e:
        raise HTTPException(status_code=422, detail=str(e))
    item_create_with_model_dict = item_create_with_model.model_dump()
    model_name = item_create_with_model_dict.pop("model_name")
    item_create = ItemCreate.model_validate(item_create_with_model_dict)
    file_paths = []
    for upload_file in upload_files:
        file_path = await save_upload_file(upload_file=upload_file, username="private",
                                           upload_time=uploaded_time, base_dir=settings.UPLOAD_DIR)
        file_size = os.path.getsize(file_path)
        item = Item.model_validate(item_create, update={"file_path": file_path,
                                                        "file_size": file_size,
                                                        "uploaded_time": uploaded_time,
                                                        "uploaded_id": uploaded_id,
                                                        "filename": upload_file.filename,
                                                        "rotations": item_create.get_serializable_rotations()}
                                   )
        session.add(item)
        session.commit()
        session.refresh(item)
        items.append(item)
        file_paths.append(file_path)

    scan_files = await filter_and_unzip_files(file_paths)

    # segmentation_result_file_paths: dict[str, list[str]] = dummy_seg(scan_files)
    if model_name == "pn2":
        model = request.app.state.seg_model_pn2
        config_file = request.app.state.seg_config_pn2
    else:
        raise ValueError("Not valid model name")
    model = model.eval()

    try:
        job_id = str(uuid.uuid4())
        background_tasks.add_task(seg_body_job, job_id, scan_files, model, item_create.get_serializable_rotations(), config_file)
    except Exception as e:
        raise HTTPException(status_code=500, detail="Segmentation job created failed.\n" + str(e))
    # print(job_id)
    return {"job_id": job_id}



@router.get("/job-status/{job_id}")
def get_job_status(job_id: str):
    status = job_tracker.get_job_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail="Job not found")
    return status

@router.get("/download/{job_id}")
def download_zip(job_id: str):
    status = job_tracker.get_job_status(job_id)
    if not status or status.get("status") != "completed":
        raise HTTPException(status_code=400, detail="Job not completed")

    zip_info = status.get("zip_res")
    if not zip_info or not os.path.exists(zip_info["path"]):
        raise HTTPException(status_code=404, detail="Zip file not found")

    return FileResponse(**zip_info)

