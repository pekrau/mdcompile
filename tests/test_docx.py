import pathlib
import tempfile
import unittest

import docx
from click.testing import CliRunner

from mdcompile.cli import cli


class DocxTests(unittest.TestCase):
    def test_shading_for_indented_and_fenced_code_only(self):
        with tempfile.TemporaryDirectory() as directory:
            source = pathlib.Path(directory) / "example.md"
            output = source.with_suffix(".docx")
            source.write_text("An `inline` example.\n\n    indented\n\n```\nfenced\n```\n")
            result = CliRunner().invoke(cli, ["-D", str(source), str(output)])
            self.assertEqual(result.exit_code, 0, result.output)
            document = docx.Document(output)

        blocks = [p.text.strip() for p in document.paragraphs if p.style.name == "Code"]
        self.assertEqual(blocks, ["indented", "fenced"])
        code = document.styles["Code"].element
        self.assertEqual(code.xpath("w:pPr/w:shd/@w:fill"), ["F5F5F5"])
        body = next(p for p in document.paragraphs if p.text == "An inline example.")
        self.assertFalse(body.style.element.xpath("w:pPr/w:shd"))
        self.assertFalse(body._p.xpath(".//w:shd"))
