import fitz  # PyMuPDF
import sys, os

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

class PDFState:
    def __init__(self):
        self.doc = None
        self.page = 0

    def open_pdf(self, path):
        try:
            path_rel = resource_path(path)
            self.doc = fitz.open(path_rel)
            self.page = 0
            return self.get_page_text()
        except:
            return "Failed to open PDF"

    def get_page_text(self):
        if not self.doc:
            return "No PDF open"
        text = self.doc[self.page].get_text()
        return f"Page {self.page+1}/{len(self.doc)}\n{text[:800]}"

    def handle_pdf_command(self, cmd):
        if not self.doc:
            return "No PDF open"

        if cmd == "pdf next":
            self.page = min(self.page + 1, len(self.doc) - 1)
            return self.get_page_text()

        if cmd == "pdf prev":
            self.page = max(self.page - 1, 0)
            return self.get_page_text()

        if cmd == "pdf page":
            return f"Page {self.page+1}"

        if cmd.startswith("pdf find"):
            term = cmd[8:].strip().lower()
            results = []
            for i in range(len(self.doc)):
                if term in self.doc[i].get_text().lower():
                    results.append(str(i + 1))
            return "Found on pages: " + ", ".join(results)

        return "Unknown PDF command"

pdf_state = PDFState()
