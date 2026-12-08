#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
GitHub Release 描述 Markdown 安全检查。

## 为什么需要这个工具

2026-11-19 发布 v1.1.2RC 时，直接复制本地 `.md` 到 GitHub Release 描述框，
出现 3 处渲染错误被用户当场发现：

  1. `**加粗**` 紧邻中文全角标点时不渲染（27 处）
  2. shield.io 外链图片在 Release 描述里不显示（4 个）
  3. 嵌套图片链接 `[![..](..)](..)` 解析不可靠

详见 docs/Release-Markdown安全写法.md

## 用法

    python tools/check_release_md.py docs/Release-说明-1.1.0.md
    python tools/check_release_md.py docs/*.md --strict

退出码：0 = 全部通过；1 = 有问题
"""
from __future__ import annotations

import argparse
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

CJK = r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]"

# GitHub 允许的行内 HTML 标签
ALLOWED_TAGS = {
    "b", "i", "code", "pre", "br", "p", "a", "img",
    "ul", "ol", "li", "table", "tr", "td", "th", "thead", "tbody",
    "details", "summary", "sub", "sup", "del", "ins", "kbd", "hr",
}


class Checker:
    def __init__(self, path: str, strict: bool = True):
        self.path = path
        self.strict = strict
        self.src = open(path, encoding="utf-8").read()
        self.lines = self.src.split("\n")
        self.problems: list[str] = []
        self.warnings: list[str] = []

    def add(self, msg: str, warn: bool = False) -> None:
        (self.warnings if warn else self.problems).append(msg)

    # ---------- 各检查项 ----------

    def check_bold_asterisks(self) -> None:
        n = self.src.count("**")
        if n:
            self.add("`**` 残留 {} 个（Release 描述里应改用 <b></b>）".format(n))
            for i, l in enumerate(self.lines, 1):
                if "**" in l:
                    self.add("    L{}: {}".format(i, l.strip()[:100]))

    def check_bold_adjacent_cjk(self) -> None:
        pat = re.compile(r"\*\*" + CJK + "|" + CJK + r"\*\*")
        hits = [(i, l) for i, l in enumerate(self.lines, 1) if pat.search(l)]
        if hits:
            self.add("`**` 紧邻中文 {} 处（这是最常见的渲染失败原因）".format(len(hits)))
            for i, l in hits[:10]:
                self.add("    L{}: {}".format(i, l.strip()[:100]))

    def check_tag_pairs(self) -> None:
        nb, nbc = self.src.count("<b>"), self.src.count("</b>")
        if nb != nbc:
            self.add("<b>={} 与 </b>={} 不配对".format(nb, nbc))
        for i, l in enumerate(self.lines, 1):
            ob, cb = l.count("<b>"), l.count("</b>")
            if ob != cb:
                self.add("L{} <b> 跨行/不配对（每个 <b> 应在同一行闭合）: {}".format(i, l.strip()[:90]))

    def check_images(self) -> None:
        md_imgs = re.findall(r"!\[[^\]]*\]\([^)]*\)", self.src)
        if md_imgs:
            self.add("markdown 图片 {} 个（Release 描述里外链图片不会被加载）".format(len(md_imgs)))
            for s in md_imgs[:5]:
                self.add("    {}".format(s[:100]))

        nested = re.findall(r"\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)", self.src)
        if nested:
            self.add("嵌套图片链接 {} 个（`[![..](..)](..)` 在 Release 里解析不可靠）".format(len(nested)))

    def check_shields(self) -> None:
        n = self.src.count("img.shields.io")
        if n:
            self.add("img.shields.io 引用 {} 处（badge 在 Release 描述里不显示）".format(n))

    def check_code_fences(self) -> None:
        n = sum(1 for l in self.lines if l.strip().startswith("```"))
        if n % 2 != 0:
            self.add("代码块围栏 ``` 为奇数（{} 行），可能有未闭合的代码块".format(n))

    def check_tags_whitelist(self) -> None:
        tags = set(t.lower() for t in re.findall(r"</?([a-zA-Z][a-zA-Z0-9]*)[\s>/]", self.src))
        unknown = tags - ALLOWED_TAGS
        if unknown:
            self.add("使用了不在 GitHub 白名单的 HTML 标签: {}".format(sorted(unknown)))

    def check_tables(self) -> None:
        depth_table = False
        for i, l in enumerate(self.lines, 1):
            s = l.strip()
            if s.startswith("|"):
                if not s.endswith("|"):
                    self.warnings.append("L{} 表格行未以 | 结尾: {}".format(i, s[:80]))

    def check_scope_keyword(self) -> None:
        """提醒：发布到国际平台应包含范围说明。"""
        has_cn = "中国大陆" in self.src
        has_en = "Mainland China" in self.src
        if not has_cn:
            self.warnings.append("未出现「中国大陆」字样")
        if not has_en:
            self.warnings.append("未出现「Mainland China」英文范围说明")

    def run(self) -> bool:
        self.check_bold_asterisks()
        self.check_bold_adjacent_cjk()
        self.check_tag_pairs()
        self.check_images()
        self.check_shields()
        self.check_code_fences()
        self.check_tags_whitelist()
        self.check_tables()
        self.check_scope_keyword()
        return not self.problems and (not self.strict or not self.warnings)


def main() -> int:
    ap = argparse.ArgumentParser(description="GitHub Release Markdown 安全检查")
    ap.add_argument("files", nargs="+", help="要检查的 .md 文件")
    ap.add_argument("--strict", action="store_true", help="警告也视为失败")
    ap.add_argument("--quiet", action="store_true", help="只输出结论")
    args = ap.parse_args()

    all_ok = True
    for path in args.files:
        if not os.path.exists(path):
            print("❌ 文件不存在:", path)
            all_ok = False
            continue

        c = Checker(path, strict=args.strict)
        ok = c.run()
        all_ok = all_ok and ok

        name = os.path.basename(path)
        size = os.path.getsize(path)
        if not args.quiet:
            print("=" * 64)
            print("{}  ({} 字节, {} 行)".format(name, size, len(c.lines)))
            print("=" * 64)

        if c.problems:
            print("  ❌ {} 个问题:".format(len(c.problems)))
            for p in c.problems:
                print("     " + p)
        if c.warnings and not args.quiet:
            print("  ⚠️  {} 个警告:".format(len(c.warnings)))
            for w in c.warnings[:10]:
                print("     " + w)

        if not c.problems:
            print("  ✅ 结构检查通过")
            print("     <b>{0} 对 / `**` {1} / 图片 {2} / shield {3}".format(
                c.src.count("<b>"),
                c.src.count("**"),
                len(re.findall(r"!\[[^\]]*\]\(", c.src)),
                c.src.count("img.shields.io"),
            ))

    print()
    print("总判定:", "✅ 全部通过" if all_ok else "❌ 有问题，请修复后重试")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
