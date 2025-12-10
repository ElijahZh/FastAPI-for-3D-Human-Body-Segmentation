import json
from pathlib import Path
from fastapi_seg.backend.app.main import app

if __name__ == '__main__':
    schema = app.openapi()
    output_path = Path(__file__).parent / "frontend"
    output_path.mkdir(exist_ok=True)
    output_path = output_path.joinpath("openapi.json")
    output_path.write_text(json.dumps(schema, indent=4))
