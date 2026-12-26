import io
import tempfile
import unittest
from pathlib import Path

from memory.knowledge import KnowledgeLibrary


class KnowledgeDocumentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.library = KnowledgeLibrary(Path(self.temp.name) / "knowledge.db")

    def tearDown(self):
        self.library.close()
        self.temp.cleanup()

    def test_text_document_is_searchable_and_readable_with_source_references(self):
        result = self.library.add(
            "Biology Notes.md",
            b"# Paramecium\nParamecium is a unicellular organism. Cilia help it move and collect food.",
        )
        self.assertFalse(result["duplicate"])
        matches = self.library.search_documents("Paramecium", limit=5)
        self.assertEqual(matches[0]["id"], result["id"])
        document = self.library.get_document(result["id"])
        self.assertIn("Paramecium is a unicellular organism", document["content"])
        self.assertTrue(document["source_refs"])

    def test_duplicate_import_does_not_create_another_document(self):
        data = b"These are some useful biology notes about cell structure and function."
        first = self.library.add("cells.txt", data)
        second = self.library.add("renamed.txt", data)
        self.assertFalse(first["duplicate"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(len(self.library.list()), 1)

    def test_document_read_is_bounded(self):
        result = self.library.add("long.txt", ("Biology information. " * 300).encode())
        document = self.library.get_document(result["id"], max_chars=200)
        self.assertEqual(len(document["content"]), 200)
        self.assertTrue(document["truncated"])

    def test_docx_paragraphs_and_tables_are_extracted(self):
        from docx import Document
        buffer = io.BytesIO()
        document = Document()
        document.add_heading("Cell Biology", level=1)
        document.add_paragraph("Mitochondria release energy through cellular respiration.")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Organelle"
        table.cell(0, 1).text = "Function"
        document.save(buffer)
        result = self.library.add("cell-biology.docx", buffer.getvalue())
        extracted = self.library.get_document(result["id"])
        self.assertIn("Mitochondria", extracted["content"])
        self.assertIn("Organelle", extracted["content"])
        self.assertTrue(any(ref.startswith("Table") for ref in extracted["source_refs"]))

    def test_invalid_docx_is_rejected(self):
        with self.assertRaises(ValueError):
            self.library.add("broken.docx", b"not a valid zip archive")

    def test_unsupported_file_type_is_rejected(self):
        with self.assertRaises(ValueError):
            self.library.add("notes.exe", b"not a supported document")


if __name__ == "__main__":
    unittest.main()
