"""
修复 LawRefBook 转换遗留的格式问题。

## 问题
LawRefBook 的 Markdown 转成我们的 Block 时，有两种写法：
- 正确：`{"type":"article", "text":"第一条", "content":"正文..."}`
- 错误：`{"type":"article", "text":"第一条 正文...", "content":""}`

后者导致阅读器渲染时取 `content` 拿到空串，用户看到「点进去没有正文」。
全库 1874 部里有 688 部踩了这个坑（37%）。

## 修复策略
对 `type == "article"` 且 `content` 为空的块：
  - 如果 `text` 以「第X条」开头，把「第X条」之后的文字移到内容里
  - 如果 `text` 完全不带编号，整个 text 当作正文

同时修正 `no` / `noNum` 字段（有些块 no 是 "第一条" 而不是 "一"）。
"""
import gzip
import json
import os
import glob
import re
import shutil

SRC_DIRS = [
    r'C:\Users\Pancake\Documents\deepseek-harness\default-workspace\laws',
    r'C:\Users\Pancake\Documents\deepseek-harness\default-workspace\LawSearch-Glass-K24\app\src\main\assets\laws',
]

# 「第一条」「第二十二条」 开头
ARTICLE_PREFIX = re.compile(r'^第\s*([零〇一二两三四五六七八九十百千]+)\s*条\s*[:：]?\s*')


def fix_block(b):
    """修复单个 article 块，返回是否改动"""
    if b.get('type') != 'article':
        return False
    content = (b.get('content') or '').strip()
    text = (b.get('text') or '').strip()

    # 正文已经有了，只需要保证 no 干净
    if content:
        no = (b.get('no') or '').strip()
        if no.startswith('第') and no.endswith('条'):
            b['no'] = no[1:-1]
            return True
        return False

    if not text:
        return False

    m = ARTICLE_PREFIX.match(text)
    if m:
        cn = m.group(1)
        rest = text[m.end():].strip()
        b['no'] = cn
        b['text'] = f'第{cn}条'
        b['content'] = rest
    else:
        # 没有「第X条」前缀，整段当正文
        b['content'] = text
    return True


def process_file(path):
    try:
        if path.endswith('.gz'):
            with gzip.open(path, 'rt', encoding='utf-8') as f:
                j = json.load(f)
        else:
            with open(path, encoding='utf-8') as f:
                j = json.load(f)
    except Exception:
        return False

    blocks = j.get('blocks') or []
    changed = False
    for b in blocks:
        if fix_block(b):
            changed = True

    if not changed:
        return False

    out = json.dumps(j, ensure_ascii=False, separators=(',', ':'))
    if path.endswith('.gz'):
        with gzip.open(path, 'wt', encoding='utf-8', compresslevel=9) as f:
            f.write(out)
    else:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(out)
    return True


def main():
    for d in SRC_DIRS:
        if not os.path.isdir(d):
            print(f'跳过（不存在）: {d}')
            continue
        fixed = 0
        total = 0
        for f in glob.glob(os.path.join(d, '*.json*')):
            if os.path.basename(f).startswith('_'):
                continue
            total += 1
            if process_file(f):
                fixed += 1
        print(f'{os.path.basename(os.path.dirname(d))}/{os.path.basename(d)}: 扫描 {total}，修复 {fixed}')


if __name__ == '__main__':
    main()
