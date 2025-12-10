import os
import shutil
from fastapi import UploadFile, HTTPException
from fastapi_seg.backend.app.core.config import settings
from pathlib import Path
from datetime import datetime
from typing import Any
import zipfile
import copy


# SUPPORTED_EXTENSIONS = {".obj", ".ply", ".pth"}
SUPPORTED_EXTENSIONS = copy.copy(settings.ALLOWED_EXTENSIONS)
SUPPORTED_EXTENSIONS.discard(".zip")
def is_supported(file_path: str) -> bool:
    return Path(file_path).suffix.lower() in SUPPORTED_EXTENSIONS

def extract_zip_recursive(zip_path: str, depth=0):
    """
    Will extract the zip files and return all 3D files
    """
    assert zipfile.is_zipfile(zip_path), f"Not a valid zip: {zip_path}"

    zip_path_obj = Path(zip_path)
    extract_to = zip_path_obj.parent / zip_path_obj.stem
    extract_to.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(extract_to)

    extracted_files = []

    for root, _, files in os.walk(extract_to):
        for name in files:
            full_path = os.path.join(root, name)
            if zipfile.is_zipfile(full_path) and depth < 5:
                extracted_files += extract_zip_recursive(full_path, depth=depth+1)
            elif is_supported(full_path):
                extracted_files.append(full_path)

    return extracted_files


async def save_upload_file(upload_file: UploadFile, username: str, upload_time: datetime, base_dir: str = "uploads") \
        -> Any:
    _, ext = os.path.splitext(upload_file.filename.lower())
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type {ext}")
    # time_str = upload_time.isoformat(timespec="seconds").replace(":", "-")
    time_str = upload_time.strftime("%Y-%m-%d-%H-%M-%S")

    saved_path = Path(os.path.join(base_dir, username, time_str))
    saved_path.mkdir(exist_ok=True, parents=True)
    saved_filepath = str(saved_path.joinpath(upload_file.filename))
    with open(saved_filepath, "wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
    return saved_filepath


async def filter_and_unzip_files(file_paths):
    res_files = []
    # in save_upload_file, all uploaded files are in settings.ALLOWED_EXTENSIONS
    for file_path in file_paths:
        if is_supported(file_path):
            res_files.append(file_path)
        else:
            res_files += extract_zip_recursive(file_path, depth=0)
    return res_files