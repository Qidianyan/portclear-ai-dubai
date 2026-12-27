import io
import json
import re
from decimal import Decimal
from pathlib import Path

from cases import CASES
from engine import parse, proposal, run
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pdf_layout import recover
from pydantic import BaseModel, Field
from pypdf import PdfReader
from starlette.concurrency import run_in_threadpool

app = FastAPI(title="PortClear AI", version="1.1")


class Input(BaseModel):
    confirm: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    text: str = Field(min_length=4, max_length=60000)
    price: Decimal = Field(default=Decimal("75.36"), gt=0, le=10000, decimal_places=4)
    prior: Decimal = Field(default=Decimal(0), ge=0, le=1000000000, decimal_places=6)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Check the document and numeric ranges."}, 422)


def valid(text):
    return (
        bool(text.strip())
        and len(text) <= 60000
        and not any(
            (ord(c) < 32 and c not in "\t\r\n")
            or c in "\ufffe\uffff"
            or 0xD800 <= ord(c) <= 0xDFFF
            for c in text
        )
    )


@app.middleware("http")
async def private(request, call_next):
    if request.method == "POST":
        limit = 2000000 if request.url.path == "/api/read" else 2100000
        size = request.headers.get("content-length")
        if size and (not size.isdecimal() or len(size) > 10 or int(size) > limit):
            return JSONResponse({"detail": "Body too large"}, 413)
        chunks = bytearray()
        async for part in request.stream():
            if len(chunks) + len(part) > limit:
                return JSONResponse({"detail": "Body too large"}, 413)
            chunks.extend(part)
        # Preserve the bounded body for downstream FastAPI parsing.
        request._body = bytes(chunks)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/cases")
def cases():
    return [{"city": c, "title": t, "port": p, "text": s} for c, t, p, s in CASES]


@app.post("/api/read")
async def read(request: Request):
    body = await request.body()
    return await run_in_threadpool(extract, body)


def extract(body):
    try:
        if body.startswith(b"%PDF"):
            pdf = PdfReader(io.BytesIO(body))
            if len(pdf.pages) > 20:
                raise ValueError()
            pages = []
            for page in pdf.pages:
                content = page.extract_text()
                if b"/ReversedChars" in page.get_contents().get_data() or re.search(
                    r"[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufefc]", content
                ):
                    content = recover(page)
                if not valid(content) or len(content) + sum(map(len, pages)) > 60000:
                    raise ValueError()
                pages.append(content)
            text = "\n".join(pages)
        else:
            text = body.decode("utf-8-sig")
        if not valid(text):
            raise ValueError()
        return {"text": text}
    # Keep parsing failures on the input side of the API and avoid logging document contents.
    except Exception as exc:
        raise HTTPException(
            422,
            "Use UTF-8 text or a searchable PDF up to 20 pages. Manual review required for uncertain layouts. Scans require OCR first.",
        ) from exc


@app.post("/api/run")
def execute(data: Input):
    if not valid(data.text):
        raise HTTPException(422, "Check document text.")
    text = data.text
    revision = None
    if data.confirm:
        original = list(run(text, data.price, data.prior))
        parent = original[-1]["data"]
        doc = original[0]["data"]
        change = proposal(text, doc)
        if not change or parent["receipt_sha256"] != data.confirm:
            raise HTTPException(409, "Stale proposal. Re-run and review.")
        patch, text = change
        if not valid(text) or any(
            i["field"] == "currency" for i in parse(text)["issues"]
        ):
            raise HTTPException(409, "Manual reconciliation needed.")
        revision = dict(
            **patch,
            parent_sha256=data.confirm,
            original_sha256=doc["sha256"],
            previous_decision=parent["decision"],
            authority="Operator-requested scenario only. Obtain signed issuer correction.",
        )
    return StreamingResponse(
        (
            json.dumps(event, default=str) + "\n"
            for event in run(text, data.price, data.prior, revision)
        ),
        media_type="application/x-ndjson",
    )


dist = Path(__file__).resolve().parents[1] / "frontend/dist"


def mount_client(application, directory):
    if directory.is_dir():
        application.mount("/", StaticFiles(directory=directory, html=True))


mount_client(app, dist)
