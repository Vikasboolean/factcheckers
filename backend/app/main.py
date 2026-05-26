import asyncio
import os
import tempfile
from typing import List

import pdfplumber
from dotenv import load_dotenv
from pdfminer.pdfparser import PDFSyntaxError
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .schemas import FactCheckReport
from .services.claims import extract_claims
from .services.verifier import verify_claim


load_dotenv()

app = FastAPI(title="Fact-Check Agent API", version="1.0.0")
TMP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".tmp"))

allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=(
        r"^https?://("
        r"localhost|127\.0\.0\.1|0\.0\.0\.0|"
        r"192\.168\.\d{1,3}\.\d{1,3}|"
        r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
        r"172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}"
        r"):\d+$"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/api/fact-check", response_model=FactCheckReport)
async def fact_check_pdf(file: UploadFile = File(...)) -> FactCheckReport:
    try:
        return await _fact_check_pdf(file)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Fact-checking failed: {exc}") from exc


async def _fact_check_pdf(file: UploadFile) -> FactCheckReport:
    if file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Please upload a PDF file.")

    os.makedirs(TMP_DIR, exist_ok=True)
    suffix = ".pdf"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=TMP_DIR) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        text, page_count = _extract_pdf_text(tmp_path)
    except PDFSyntaxError as exc:
        raise HTTPException(status_code=422, detail="This file is not a readable PDF. Try another PDF file.") from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not read this PDF: {exc}") from exc
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass

    if not text.strip():
        raise HTTPException(status_code=422, detail="No readable text was found in this PDF.")

    claims = await extract_claims(text)
    if not claims:
        return FactCheckReport(
            file_name=file.filename or "uploaded.pdf",
            page_count=page_count,
            total_claims=0,
            summary={"verified": 0, "inaccurate": 0, "false": 0},
            claims=[],
        )

    semaphore = asyncio.Semaphore(int(os.getenv("MAX_PARALLEL_CHECKS", "4")))

    async def bounded_verify(claim):
        async with semaphore:
            return await verify_claim(claim)

    checked = await asyncio.gather(*(bounded_verify(claim) for claim in claims))
    summary = {
        "verified": sum(1 for item in checked if item.status == "verified"),
        "inaccurate": sum(1 for item in checked if item.status == "inaccurate"),
        "false": sum(1 for item in checked if item.status == "false"),
    }

    return FactCheckReport(
        file_name=file.filename or "uploaded.pdf",
        page_count=page_count,
        total_claims=len(checked),
        summary=summary,
        claims=checked,
    )


def _extract_pdf_text(path: str) -> tuple[str, int]:
    pages: List[str] = []
    with pdfplumber.open(path) as pdf:
        for index, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(f"[Page {index}]\n{page_text}")
        return "\n\n".join(pages), len(pdf.pages)
