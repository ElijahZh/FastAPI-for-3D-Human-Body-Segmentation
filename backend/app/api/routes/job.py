from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/job-status/{job_id}", tags=["job-status"])