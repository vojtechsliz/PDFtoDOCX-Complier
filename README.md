# PDF to DOCX Compiler (Batch)

Užitečný nástroj pro hromadný převod PDF souborů do `.docx` (Word).

## Funkce
- Převod jednoho PDF nebo celé složky rekurzivně.
- Zachování základní struktury odstavců.
- Volitelný OCR fallback pro skenované PDF (`--ocr`) přes Tesseract.
- Paralelní zpracování více souborů (`--workers`).
- Přehledný report úspěch/chyba.

## Instalace
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

## Závislosti OCR (volitelné)
Pro `--ocr` je potřeba mít nainstalovaný Tesseract v systému.

- Ubuntu: `sudo apt install tesseract-ocr`
- Windows: nainstaluj Tesseract a přidej ho do PATH.

## Použití
### Převod celé složky
```bash
python pdf_to_docx_compiler.py --input ./pdfs --output ./docx --workers 4
```

### Převod celé složky včetně OCR fallbacku
```bash
python pdf_to_docx_compiler.py --input ./pdfs --output ./docx --workers 4 --ocr
```

### Převod jednoho souboru
```bash
python pdf_to_docx_compiler.py --input ./faktura.pdf --output ./out
```

## Tipy pro Visual Studio / VS Code
- Otevři složku projektu.
- Nastav Python interpreter s nainstalovanými balíčky.
- Spouštěj skript přes terminál nebo Run configuration.

## Poznámka ke kvalitě
Kvalita převodu závisí na struktuře PDF:
- textová PDF: velmi dobrý výsledek
- skenované PDF: použij `--ocr` (výsledek závisí na kvalitě skenu)


## GUI režim (doporučeno)
```bash
python pdf_to_docx_gui.py
```
GUI umožňuje:
- výběr input/output složky kliknutím
- náhled počtu nalezených PDF
- progress bar a tabulku výsledků
- jednoduché zapnutí OCR a nastavení počtu workerů
