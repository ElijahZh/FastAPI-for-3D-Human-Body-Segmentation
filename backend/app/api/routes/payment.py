from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from pathlib import Path

router = APIRouter(prefix="/payment", tags=["payment"])
@router.get("/donate", response_class=HTMLResponse)
def get_donate_page():
    template_file = Path(__file__).parent.parent.parent / "payment-templates" / "build" / "payment_form.html"

    with open(file=template_file) as f:
        return HTMLResponse(content=f.read())

if __name__ == '__main__':
    print(Path(__file__).parent.parent.parent / "payment_templates" / "build")