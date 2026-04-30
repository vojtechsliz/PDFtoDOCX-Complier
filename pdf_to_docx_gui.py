#!/usr/bin/env python3
from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from pdf_to_docx_compiler import ConvertResult, convert_one, discover_pdfs


class PDFtoDOCXApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("PDF → DOCX Batch Converter")
        self.geometry("980x620")
        self.minsize(900, 560)

        self.input_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.workers_var = tk.IntVar(value=4)
        self.ocr_var = tk.BooleanVar(value=True)
        self.recursive_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="Připraveno")
        self.progress_var = tk.DoubleVar(value=0.0)

        self.results_queue: queue.Queue[ConvertResult] = queue.Queue()
        self.total_files = 0
        self.processed_files = 0

        self._build_ui()
        self.after(100, self._poll_results)

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=16)
        container.pack(fill="both", expand=True)

        title = ttk.Label(container, text="PDF → DOCX Compiler", font=("Segoe UI", 18, "bold"))
        subtitle = ttk.Label(container, text="Intuitivní převod celé složky PDF souborů do Wordu (.docx)")
        title.pack(anchor="w")
        subtitle.pack(anchor="w", pady=(0, 14))

        cfg = ttk.LabelFrame(container, text="Nastavení převodu", padding=12)
        cfg.pack(fill="x")

        self._path_row(cfg, "Input (PDF soubor nebo složka)", self.input_var, self._pick_input)
        self._path_row(cfg, "Output složka (.docx)", self.output_var, self._pick_output)

        options = ttk.Frame(cfg)
        options.pack(fill="x", pady=(8, 0))

        ttk.Label(options, text="Workers:").pack(side="left")
        ttk.Spinbox(options, from_=1, to=32, width=5, textvariable=self.workers_var).pack(side="left", padx=(8, 24))
        ttk.Checkbutton(options, text="OCR fallback (pro skeny)", variable=self.ocr_var).pack(side="left", padx=(0, 24))
        ttk.Checkbutton(options, text="Rekurzivně procházet podsložky", variable=self.recursive_var).pack(side="left")

        actions = ttk.Frame(container)
        actions.pack(fill="x", pady=12)
        ttk.Button(actions, text="🔍 Zkontrolovat PDF", command=self._preview).pack(side="left")
        ttk.Button(actions, text="🚀 Spustit převod", command=self._start_conversion).pack(side="left", padx=8)

        self.progress = ttk.Progressbar(container, variable=self.progress_var, maximum=100)
        self.progress.pack(fill="x")
        ttk.Label(container, textvariable=self.status_var).pack(anchor="w", pady=(6, 8))

        self.tree = ttk.Treeview(container, columns=("source", "destination", "status", "message"), show="headings", height=16)
        for col, text, width in [
            ("source", "Zdroj PDF", 280),
            ("destination", "Výstup DOCX", 280),
            ("status", "Stav", 80),
            ("message", "Detail", 300),
        ]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True)

    def _path_row(self, parent: ttk.Frame, label: str, var: tk.StringVar, callback) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text=label, width=31).pack(side="left")
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row, text="Vybrat", command=callback).pack(side="left")

    def _pick_input(self) -> None:
        picked = filedialog.askdirectory(title="Vyber vstupní složku s PDF")
        if not picked:
            picked_file = filedialog.askopenfilename(title="Nebo vyber jeden PDF soubor", filetypes=[("PDF", "*.pdf")])
            if picked_file:
                self.input_var.set(picked_file)
            return
        self.input_var.set(picked)

    def _pick_output(self) -> None:
        picked = filedialog.askdirectory(title="Vyber výstupní složku")
        if picked:
            self.output_var.set(picked)

    def _preview(self) -> None:
        input_path = Path(self.input_var.get().strip())
        if not input_path.exists():
            messagebox.showerror("Chyba", "Input cesta neexistuje.")
            return
        pdfs = discover_pdfs(input_path, recursive=self.recursive_var.get())
        self.status_var.set(f"Nalezeno {len(pdfs)} PDF souborů")
        messagebox.showinfo("Náhled", f"Nalezeno {len(pdfs)} PDF souborů.")

    def _start_conversion(self) -> None:
        input_path = Path(self.input_var.get().strip())
        output_path = Path(self.output_var.get().strip())

        if not input_path.exists():
            messagebox.showerror("Chyba", "Input cesta neexistuje.")
            return
        if not self.output_var.get().strip():
            messagebox.showerror("Chyba", "Vyber output složku.")
            return

        pdfs = discover_pdfs(input_path, recursive=self.recursive_var.get())
        if not pdfs:
            messagebox.showwarning("Info", "Nebyly nalezeny žádné PDF soubory.")
            return

        self.tree.delete(*self.tree.get_children())
        self.total_files = len(pdfs)
        self.processed_files = 0
        self.progress_var.set(0)
        self.status_var.set(f"Zpracovávám {self.total_files} souborů...")

        threading.Thread(
            target=self._run_conversion,
            args=(pdfs, input_path, output_path, self.ocr_var.get()),
            daemon=True,
        ).start()

    def _run_conversion(self, pdfs: list[Path], input_root: Path, output_root: Path, use_ocr: bool) -> None:
        from concurrent.futures import ThreadPoolExecutor, as_completed

        with ThreadPoolExecutor(max_workers=max(1, self.workers_var.get())) as ex:
            futures = [ex.submit(convert_one, pdf, input_root, output_root, use_ocr) for pdf in pdfs]
            for future in as_completed(futures):
                self.results_queue.put(future.result())

    def _poll_results(self) -> None:
        updated = False
        while True:
            try:
                result = self.results_queue.get_nowait()
            except queue.Empty:
                break

            updated = True
            self.processed_files += 1
            status = "OK" if result.success else "ERR"
            self.tree.insert("", "end", values=(str(result.source), str(result.destination), status, result.message))

        if updated and self.total_files > 0:
            progress = (self.processed_files / self.total_files) * 100
            self.progress_var.set(progress)
            self.status_var.set(f"Hotovo {self.processed_files}/{self.total_files}")
            if self.processed_files == self.total_files:
                messagebox.showinfo("Dokončeno", f"Převod dokončen: {self.total_files} souborů")

        self.after(100, self._poll_results)


if __name__ == "__main__":
    app = PDFtoDOCXApp()
    app.mainloop()
