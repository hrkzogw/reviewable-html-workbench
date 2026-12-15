"""スマホ・タブレットでは表のセルを固定しない (iOS のブラウザが落ちるのを防ぐ)。"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

STYLE_CSS = Path(__file__).resolve().parents[1] / "templates" / "style.css"

# 表のセルを sticky にしている規則のセレクタ。増やしたら MOBILE_STATIC にも足す。
STICKY_TABLE_SELECTORS = (
    ".block-content th",
    ".block-content th:first-child",
    ".block-content td:first-child",
    "table.cmp thead th",
    "table.cmp th.axis",
    "table.cmp td.axis",
)


class MobileTableStickyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.css = STYLE_CSS.read_text(encoding="utf-8")
        match = re.search(
            r"@media \(max-width: 1040px\), \(pointer: coarse\) \{\s*([^{}]+)\{\s*position: static;\s*\}\s*\}",
            self.css,
        )
        self.assertIsNotNone(match, "スマホ幅で表の固定を外す @media がない")
        self.match = match

    def test_every_sticky_table_selector_is_reset(self) -> None:
        selectors = {s.strip() for s in self.match.group(1).split(",")}
        for selector in STICKY_TABLE_SELECTORS:
            self.assertIn(selector, selectors)

    def test_reset_comes_after_all_table_sticky_rules(self) -> None:
        # 同じ詳細度の規則は後ろが勝つ。@media が sticky の規則より前にあると効かない。
        table_sticky = [
            m.start()
            for m in re.finditer(r"position: sticky;", self.css)
            if re.search(r"(th|td)[^{}]*\{[^{}]*$", self.css[: m.start()])
        ]
        self.assertGreaterEqual(len(table_sticky), 4)
        self.assertGreater(self.match.start(), max(table_sticky))

    def test_no_unlisted_table_cell_is_sticky(self) -> None:
        # 表のセルを sticky にする規則を足したのに、上の一覧と @media に足し忘れるのを防ぐ。
        found = set()
        for m in re.finditer(r"([^{}]+)\{[^{}]*position: sticky;[^{}]*\}", self.css):
            for selector in m.group(1).split(","):
                selector = re.sub(r"/\*.*?\*/", "", selector, flags=re.S).strip()
                if re.search(r"\b(th|td)\b", selector):
                    found.add(selector)
        self.assertEqual(found, set(STICKY_TABLE_SELECTORS))


if __name__ == "__main__":
    unittest.main()
