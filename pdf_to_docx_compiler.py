#!/usr/bin/env python3
from __future__ import annotations

import argparse
import concurrent.futures
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pdfplumber
from docx import Document


@dataclass
class ConvertResult:
    source: Path
    destination: Path
    success: bool
    message: str = ""


def discover_pdfs(input_path: Path, recursive: bool = True) -> list[Path]:
    if input_path.is_file() and input_path.suffix.lower() == ".pdf":
        return [input_path]
    if input_path.is_dir():
        pattern = "**/*.pdf" if recursive else "*.pdf"
        return sorted(input_path.glob(pattern))
    return []


def extract_text_pdfplumber(pdf_path: Path) -> str:
    text_parts: list[str] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_parts.append(page_text.strip())
    return "\n\n".join(text_parts).strip()


def extract_text_ocr(pdf_path: Path) -> str:
    import pypdfium2 as pdfium
    import pytesseract
    from PIL import Image

    text_parts: list[str] = []
    pdf = pdfium.PdfDocument(str(pdf_path))
    for i in range(len(pdf)):
        page = pdf[i]
        pil_image = page.render(scale=2).to_pil()
        if not isinstance(pil_image, Image.Image):
            continue
        text = pytesseract.image_to_string(pil_image, lang="eng+ces")
        if text.strip():
            text_parts.append(text.strip())
    return "\n\n".join(text_parts).strip()


def write_docx(text: str, output_docx: Path, source_name: str) -> None:
    doc = Document()
    doc.core_properties.title = f"Converted from {source_name}"

    if not text.strip():
        doc.add_paragraph("[No text detected in source PDF]")
    else:
        for paragraph in text.splitlines():
            if paragraph.strip():
                doc.add_paragraph(paragraph)
            else:
                doc.add_paragraph("")

    output_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_docx))


def output_path_for(source_pdf: Path, input_root: Path, output_root: Path) -> Path:
    if input_root.is_file():
        return output_root / f"{source_pdf.stem}.docx"
    rel = source_pdf.relative_to(input_root)
    return (output_root / rel).with_suffix(".docx")


def convert_one(source_pdf: Path, input_root: Path, output_root: Path, use_ocr: bool) -> ConvertResult:
    destination = output_path_for(source_pdf, input_root, output_root)

    try:
        text = extract_text_pdfplumber(source_pdf)
        if not text and use_ocr:
            text = extract_text_ocr(source_pdf)

        write_docx(text, destination, source_pdf.name)
        return ConvertResult(source_pdf, destination, True)
    except Exception as exc:  # noqa: BLE001
        return ConvertResult(source_pdf, destination, False, str(exc))


def summarize(results: Iterable[ConvertResult]) -> tuple[int, int]:
    ok = 0
    fail = 0
    for r in results:
        if r.success:
            ok += 1
        else:
            fail += 1
    return ok, fail


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Batch PDF -> DOCX compiler for single file or whole folder"
    )
    parser.add_argument("--input", required=True, type=Path, help="Input PDF file or folder")
    parser.add_argument("--output", required=True, type=Path, help="Output folder for DOCX files")
    parser.add_argument("--workers", type=int, default=4, help="Parallel workers (default: 4)")
    parser.add_argument("--ocr", action="store_true", help="Enable OCR fallback for scanned PDFs")
    parser.add_argument("--non-recursive", action="store_true", help="Do not scan subfolders")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args()

    pdfs = discover_pdfs(args.input, recursive=not args.non_recursive)
    if not pdfs:
        logging.error("No PDF files found in input: %s", args.input)
        return 2

    logging.info("Found %d PDF file(s)", len(pdfs))

    results: list[ConvertResult] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        futures = [
            executor.submit(convert_one, pdf, args.input, args.output, args.ocr)
            for pdf in pdfs
        ]
        for fut in concurrent.futures.as_completed(futures):
            result = fut.result()
            results.append(result)
            if result.success:
                logging.info("OK  %s -> %s", result.source, result.destination)
            else:
                logging.error("ERR %s -> %s | %s", result.source, result.destination, result.message)

    ok, fail = summarize(results)
    logging.info("Completed. Success: %d | Failed: %d", ok, fail)
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
