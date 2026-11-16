"""Local page for labelling evaluation pairs as same / different / unsure. Labels are written to pairs.json.

    python -m eval.label_server        # then open http://127.0.0.1:8100
"""

import json
import os
import threading
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

PAIRS = Path(__file__).with_name("pairs.json")
PAGE = Path(__file__).with_name("label.html")
_lock = threading.Lock()

app = FastAPI(title="Pricee pair labelling")


class Label(BaseModel):
    label: Literal["same", "different", "unsure"] | None


def _read() -> dict:
    if not PAIRS.exists():
        raise HTTPException(404, "eval/pairs.json not found. Run python -m eval.build_pairs first.")
    return json.loads(PAIRS.read_text(encoding="utf-8"))


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


@app.get("/api/pairs")
def pairs() -> list[dict]:
    return _read()["pairs"]


@app.put("/api/pairs/{pair_id}")
def set_label(pair_id: str, body: Label) -> dict:
    with _lock:
        data = _read()
        for pair in data["pairs"]:
            if pair["id"] == pair_id:
                pair["label"] = body.label
                break
        else:
            raise HTTPException(404, "Unknown pair")
        tmp = PAIRS.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, PAIRS)  # atomic: a crash never leaves a half-written file
    return {"id": pair_id, "label": body.label}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8100)
