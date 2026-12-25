"""Every English string shown on screen needs Japanese in texts.py, with the same {names}."""
import ast
import re
import unittest
from pathlib import Path

from texts import JA

HERE = Path(__file__).parent
SOURCES = ["studio.py", "engine.py", "desk.py"]
SHOWS = {"tr": 0, "ValueError": 0, "label": 1, "button": 1, "check": 1, "say": 1, "append": 0}
JAPANESE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")


def strings(node):
    """Literal strings in an expression, without the arguments of calls inside it."""
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else []
    if isinstance(node, ast.IfExp):
        return strings(node.body)+strings(node.orelse)
    return []


class TestTexts(unittest.TestCase):
    def test_all(self):
        used = set()
        for name in SOURCES:
            tree = ast.parse((HERE/name).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    used.add(node.value)
                if not isinstance(node, ast.Call):
                    continue
                called = getattr(node.func, "id", getattr(node.func, "attr", ""))
                at = SHOWS.get(called)
                if at is not None and len(node.args) > at:
                    for text in strings(node.args[at]):
                        # tr(row[2]) and friends pass text that is checked where it is made.
                        self.assertIn(text, JA, f"{name}:{node.lineno}")
        ends = [text for text in JA if text not in used and not text.startswith("Choose a file name that ends with ")]
        self.assertEqual(ends, [], "Japanese for text that no longer exists")

    def test_pairs(self):
        names = lambda text: sorted(re.findall(r"\{\w+\}", text))
        for en, ja in JA.items():
            self.assertTrue(ja.strip())
            self.assertEqual(names(en), names(ja), en)
            self.assertIsNone(JAPANESE.search(en.replace("日本語", "")), en)


if __name__ == "__main__":
    unittest.main()
