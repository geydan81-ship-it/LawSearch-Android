"""
阶段 A：把 LawRefBook 的「部门规章」补充进法规库。

背景：当前库只有 1874 部（宪法8/法律439/行政法规876/司法解释551），
没有部门规章（约 2917 个 md）。本脚本把它们转换并合并进现有库。

流程：
1. 用 lawrefbook_import.convert() 把 Laws-master/部门规章/ 的每个 md 转成 JSON
2. group 设为「部门规章」
3. 与现有 laws 目录的 JSON 合并（按 title 去重，避免与已有法规撞名）
4. 重新生成 _meta.json 和 _index.json
5. 用 bundle_laws.py 打包进 assets
"""
import os
import sys
import re
import gzip
import glob
import json
import hashlib
import shutil

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
# 复用 Exp 项目的转换函数
EXP_TOOLS = r"C:\Users\Pancake\Documents\deepseek-harness\default-workspace\LawSearch-Glass-Exp\tools"
sys.path.insert(0, EXP_TOOLS)
from lawrefbook_import import convert  # noqa: E402

WS = r"C:\Users\Pancake\Documents\deepseek-harness\default-workspace"
SRC = os.path.join(WS, "lawrefbook-src", "Laws-master", "部门规章")
LAWS_DIR = os.path.join(WS, "laws")            # 现有 1874 部 JSON
ASSETS = os.path.join(WS, "LawSearch-Glass-K24", "app", "src", "main", "assets", "laws")

GROUP = "部门规章"


def existing_titles():
    """收集现有 laws 的所有标题（去重用）"""
    titles = set()
    for f in glob.glob(os.path.join(LAWS_DIR, "*.json")):
        try:
            j = json.load(open(f, encoding="utf-8"))
            titles.add(j.get("title", ""))
        except Exception:
            pass
    return titles


def convert_bumen(path, title_set):
    """转换一个部门规章 md；已存在同名法规则跳过（返回 None）"""
    rec = convert(path, GROUP)
    if rec is None or not rec.get("blocks"):
        return None
    title = rec["title"]
    # 去重：部门规章若与现有法规同名，跳过（保留现有的）
    if title in title_set:
        return None
    title_set.add(title)
    # subgroup 用一级子目录（发布机关），如「中国人民银行」
    rel = os.path.relpath(path, SRC)
    sub = rel.split(os.sep)[0] if os.sep in rel else "其他"
    rec["subgroup"] = sub
    rec["group"] = GROUP
    # bbbs 用 标题+发布机关 生成
    rec["bbbs"] = hashlib.md5((title + "|" + sub).encode("utf-8")).hexdigest()[:32]
    return rec


def main():
    if not os.path.isdir(SRC):
        print(f"❌ 部门规章目录不存在: {SRC}")
        return

    title_set = existing_titles()
    print(f"现有法规: {len(title_set)} 部（去重基准）")

    # 1. 转换全部部门规章
    converted = []
    skipped_dup = 0
    skipped_empty = 0
    for f in sorted(glob.glob(os.path.join(SRC, "**", "*.md"), recursive=True)):
        base = os.path.basename(f)
        if base.startswith("_"):
            continue
        try:
            rec = convert_bumen(f, title_set)
            if rec is None:
                skipped_dup += 1
            else:
                converted.append(rec)
        except Exception:
            skipped_empty += 1

    print(f"转换成功: {len(converted)} 部")
    print(f"跳过（同名）: {skipped_dup} 部")
    print(f"失败: {skipped_empty} 部")

    if not converted:
        print("❌ 没有转换出任何部门规章，中止。")
        return

    # 2. 写入 laws 目录
    n_written = 0
    for rec in converted:
        out = os.path.join(LAWS_DIR, rec["bbbs"] + ".json")
        with open(out, "w", encoding="utf-8") as fo:
            json.dump(rec, fo, ensure_ascii=False, separators=(",", ":"))
        n_written += 1
    print(f"已写入 laws/: {n_written} 部")

    # 3. 统计新的分组
    groups = {}
    for f in glob.glob(os.path.join(LAWS_DIR, "*.json")):
        try:
            g = json.load(open(f, encoding="utf-8")).get("group", "(空)")
            groups[g] = groups.get(g, 0) + 1
        except Exception:
            pass
    total = sum(groups.values())
    print("\n合并后分组:")
    for k, v in sorted(groups.items(), key=lambda x: -x[1]):
        print(f"  {k:16} {v}")
    print(f"  合计: {total} 部")

    # 4. 重新生成 _meta.json（供 bundle 使用）
    meta = {
        "laws": {},
        "groups": groups,
        "updatedAt": "2026-12-07",
        "rebuiltAt": "2026-12-07",
    }
    # laws 字段：标题 -> {title, gbrq, group, subgroup, articleCount, savedAt} 的映射（按 bbbs）
    lawmap = {}
    for f in glob.glob(os.path.join(LAWS_DIR, "*.json")):
        try:
            j = json.load(open(f, encoding="utf-8"))
            lawmap[j["bbbs"]] = {
                "title": j.get("title", ""),
                "gbrq": j.get("gbrq", ""),
                "group": j.get("group", ""),
                "subgroup": j.get("subgroup", ""),
                "articleCount": j.get("articleCount", 0),
                "savedAt": "",
            }
        except Exception:
            pass
    meta["laws"] = lawmap
    meta_path = os.path.join(LAWS_DIR, "_meta.json")
    with open(meta_path, "w", encoding="utf-8") as fo:
        json.dump(meta, fo, ensure_ascii=False, separators=(",", ":"))
    print(f"\n已生成 _meta.json（{len(lawmap)} 部）")

    # 5. 生成 _index.json
    index = {"laws": sorted(lawmap.keys())}
    with open(os.path.join(LAWS_DIR, "_index.json"), "w", encoding="utf-8") as fo:
        json.dump(index, fo, ensure_ascii=False, separators=(",", ":"))
    print(f"已生成 _index.json（{len(index['laws'])} 个 bbbs）")


if __name__ == "__main__":
    main()
