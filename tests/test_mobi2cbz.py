# -*- coding: utf-8 -*-
"""manga-mobi2cbz 回归测试。

覆盖：多语言别名 / [] 粘贴 / 与或表达式 / 标签与文件名原子 / 处置筛选
      / overscale 标记回填 / 转换与 list 链路标记一致性（行为护栏）。
不依赖 PIL，纯单元断言 + inspect 源码护栏。运行：
    python tests/test_mobi2cbz.py
"""
import importlib.util
import inspect
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
import zipfile
from argparse import ArgumentTypeError
from pathlib import Path

from PIL import Image  # 仅 TestCbzPageOrderNatsort 行为用例使用（主程序强依赖 Pillow）

# Windows 控制台/管道默认使用区域编码，输出中文日志与用例说明会崩溃
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
MAIN = ROOT / "manga-mobi2cbz.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("_mobi2cbz_under_test", MAIN)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


mod = _load_module()
parse_atom = mod._parse_atom
parse_drop_expr = mod.parse_drop_expr
parse_inspect_arg = mod.parse_inspect_arg
parse_pages_expr = mod.parse_pages_expr
expand_pages = mod.expand_pages
parse_img_edit = mod.parse_img_edit
extract_small_ratio = mod.extract_small_ratio
eval_atom = mod.eval_filter_atom
fill_small = mod._fill_small_mark
fill_overscale = mod._fill_overscale_mark
DEFAULT_DROP_SMALL_RATIO = mod.DEFAULT_DROP_SMALL_RATIO


def mkattrs(**kw):
    """手搓图片属性 dict，避免依赖真实文件。"""
    d = {"path": "x.jpg", "zname": None, "ext": "jpg", "w": 100, "h": 150,
         "mode": "rgb", "depth": 24, "size": 1000, "dir": "portrait",
         "mark": set(), "extra": False, "cover": False, "cover_extra": False,
         "filter_hit": False, "disposition": None, "anom": False}
    d.update(kw)
    return d


def _make_mini_epub(d: Path, broken: bool = False) -> Path:
    """构造自包含最小 epub（1 张 1x1 PNG，无外部依赖）；broken=True 截断为损坏样本。

    broken 样本保留 PK 魔数头部、截断正文：可通过 precheck（只查魔数），
    但解包必然失败，从而计入转换失败（failed_files），用于退出码 1 场景。
    """
    png = bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
        "0000000d4944415478da63fcffff3f030005fe02fea73d5d900000000049454e44ae426082")
    opf = (
        '<?xml version="1.0"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="uid">\n'
        ' <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        '  <dc:title>Mini Test</dc:title>\n'
        '  <dc:language>zh</dc:language>\n'
        ' </metadata>\n'
        ' <manifest>\n'
        '  <item id="p1" href="p1.xhtml" media-type="application/xhtml+xml"/>\n'
        '  <item id="img" href="img.png" media-type="image/png"/>\n'
        ' </manifest>\n'
        ' <spine><itemref idref="p1"/></spine>\n'
        '</package>')
    xh = ('<?xml version="1.0" encoding="utf-8"?>\n'
          '<html xmlns="http://www.w3.org/1999/xhtml"><head><title>t</title></head>'
          '<body><p>hi</p><img src="img.png"/></body></html>')
    ep = d / ("broken.epub" if broken else "mini.epub")
    with zipfile.ZipFile(ep, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("content.opf", opf)
        z.writestr("p1.xhtml", xh)
        z.writestr("img.png", png)
    if broken:
        head = ep.read_bytes()[:256]
        ep.write_bytes(head)
    return ep


def _child_env() -> dict:
    """子进程强制 UTF-8 输出：Windows 管道默认用区域编码，中文提示会崩溃。"""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def _run_cli(*args) -> subprocess.CompletedProcess:
    """子进程运行主脚本，返回 CompletedProcess（UTF-8 解码防中文崩溃）。"""
    return subprocess.run(
        [sys.executable, str(MAIN), *args],
        capture_output=True, encoding="utf-8", errors="replace",
        env=_child_env(),
    )


def _make_img_epub(d: Path, dims, name: str = "multi.epub",
                   guide_href: str | None = None, fmt: str = "PNG") -> Path:
    """构造含多张指定尺寸图片的最小 epub（OPF spine 每页一张图）。

    dims: [(w, h), ...]；guide_href 非 None 时写入 OPF guide cover 引用。
    """
    ext = "png" if fmt == "PNG" else fmt.lower()
    manifest, spine, payload = [], [], {}
    for i, (w, h) in enumerate(dims, 1):
        buf = io.BytesIO()
        Image.new("RGB", (w, h), "white").save(buf, format=fmt)
        fn = f"p{i}.{ext}"
        payload[fn] = buf.getvalue()
        manifest.append(f'<item id="i{i}" href="{fn}" media-type="image/{ext}"/>')
        xh = ('<?xml version="1.0" encoding="utf-8"?>\n'
              '<html xmlns="http://www.w3.org/1999/xhtml"><head><title>t</title></head>'
              f'<body><img src="{fn}"/></body></html>')
        payload[f"c{i}.xhtml"] = xh
        manifest.append(f'<item id="c{i}" href="c{i}.xhtml" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="c{i}"/>')
    guide = f'<guide><reference type="cover" href="{guide_href}"/></guide>' if guide_href else ''
    opf = ('<?xml version="1.0"?>\n'
           '<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="uid">\n'
           ' <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
           '  <dc:title>Multi</dc:title><dc:language>en</dc:language>\n'
           ' </metadata>\n'
           f' <manifest>{"".join(manifest)}</manifest>\n'
           f' <spine>{"".join(spine)}</spine>\n'
           f'{guide}\n'
           '</package>')
    ep = d / name
    with zipfile.ZipFile(ep, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("content.opf", opf)
        for k, v in payload.items():
            z.writestr(k, v)
    return ep


def _img_bytes(w: int, h: int, fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, format=fmt)
    return buf.getvalue()


def _make_cbz(p: Path, entries: dict) -> Path:
    with zipfile.ZipFile(p, "w") as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return p


def _last_json(r: subprocess.CompletedProcess) -> dict:
    """取 stdout 最后一行的紧凑 JSON（主程序 --json 为单行输出）。"""
    return json.loads(r.stdout.strip().splitlines()[-1])


def _image_names_in(cbz: Path) -> list:
    with zipfile.ZipFile(cbz) as zf:
        return [n for n in zf.namelist()
                if Path(n).suffix.lower() in mod.IMAGE_EXTENSIONS]


class TestMultiLangAlias(unittest.TestCase):
    """四语别名 + [] 粘贴 + 大小写不敏感。"""

    def _check(self, alias, expect):
        got = parse_atom(alias)
        self.assertIsNotNone(got, f"alias 未解析: {alias!r}")
        self.assertEqual(got, expect, f"alias={alias!r}")

    def test_cover(self):
        for a in ("cover", "COVER", "Cover", "封面", "表紙", "[封面]", "[cover]"):
            self._check(a, ("mark", "cover"))

    def test_double(self):
        for a in ("double", "双页", "雙頁", "見開き", "[双页]", "[雙頁]"):
            self._check(a, ("mark", "double"))

    def test_overscale(self):
        for a in ("overscale", "超大页", "超大頁", "特大ページ", "[超大页]"):
            self._check(a, ("mark", "overscale"))

    def test_rotated_double(self):
        for a in ("rotated_double", "疑似旋转跨页", "疑似旋轉跨頁",
                  "縦向き見開き", "回転見開き", "[疑似旋转跨页]"):
            self._check(a, ("mark", "rotated_double"))

    def test_anom(self):
        for a in ("anom", "异常", "異常", "[异常]"):
            self._check(a, ("mark", "anom"))

    def test_disposition(self):
        for a in ("append", "追加", "[追加]"):
            self._check(a, ("mark", "append"))
        for a in ("drop", "舍弃", "捨棄", "破棄", "[舍弃]"):
            self._check(a, ("mark", "drop"))
        for a in ("filter", "filtered", "筛选", "篩選", "フィルタ", "[筛选]"):
            self._check(a, ("mark", "filter"))

    def test_existing_atoms_unchanged(self):
        for a in ("jpg", "gif", "extra", "landscape", "portrait", "square",
                  "gray", "rgb", "index", "8bit", "24bit", "thumbnail", "small",
                  "animated"):
            self.assertIsNotNone(parse_atom(a), f"原有词不应被破坏: {a!r}")

    def test_name_atom(self):
        self.assertEqual(parse_atom("name=cover"), ("name", "cover"))
        self.assertEqual(parse_atom("name=image00"), ("name", "image00"))
        self.assertEqual(parse_atom("name=IMAGE00"), ("name", "image00"))
        self.assertEqual(parse_atom("name=表紙"), ("name", "表紙"))

    def test_res_size_atom(self):
        self.assertEqual(parse_atom("res<200"), ("res", "<", 200))
        self.assertEqual(parse_atom("size>1mb"), ("size", ">", 1048576))


class TestParseDropExpr(unittest.TestCase):
    """逗号=OR、+=AND、[] 粘贴、关闭词、非法 token。"""

    def test_or(self):
        self.assertEqual(parse_drop_expr("封面,超大页"),
                         [[("mark", "cover")], [("mark", "overscale")]])

    def test_and(self):
        self.assertEqual(parse_drop_expr("封面+超大页"),
                         [[("mark", "cover"), ("mark", "overscale")]])

    def test_bracket(self):
        self.assertEqual(parse_drop_expr("[封面],[疑似旋转跨页]"),
                         [[("mark", "cover")], [("mark", "rotated_double")]])

    def test_mixed(self):
        self.assertEqual(parse_drop_expr("封面+超大页,异常"),
                         [[("mark", "cover"), ("mark", "overscale")],
                          [("mark", "anom")]])

    def test_name_mix(self):
        self.assertEqual(parse_drop_expr("name=cover,res<200"),
                         [[("name", "cover")], [("res", "<", 200)]])

    def test_close_words(self):
        for v in ("off", "0", "no", "false", "none", ""):
            self.assertIsNone(parse_drop_expr(v), f"{v!r} 应为关闭")
        self.assertIsNone(parse_drop_expr(None))

    def test_invalid_token(self):
        for v in ("不存在的词", "[封面] [追加]"):
            with self.assertRaises(ArgumentTypeError, msg=f"{v!r} 应报错"):
                parse_drop_expr(v)


class TestParsePagesExpr(unittest.TestCase):
    """--pages 表达式：单页/闭区间/开区间/逗号/多 flag、去重排序合并、非法。"""

    def test_single(self):
        self.assertEqual(parse_pages_expr(["5"]).segs, [[5, 5]])

    def test_range_comma(self):
        self.assertEqual(parse_pages_expr(["1-3,5"]).segs, [[1, 3], [5, 5]])

    def test_open(self):
        self.assertEqual(parse_pages_expr(["7-*"]).segs, [[7, None]])

    def test_mix_multiple_flags(self):
        self.assertEqual(parse_pages_expr(["1-3", "5,7-*"]).segs,
                         [[1, 3], [5, 5], [7, None]])

    def test_merge_overlap_adjacent(self):
        self.assertEqual(parse_pages_expr(["1-3", "2-6"]).segs, [[1, 6]])
        self.assertEqual(parse_pages_expr(["1-3", "4-5"]).segs, [[1, 5]])

    def test_open_swallows_adjacent_only(self):
        # 开区间与邻接前区间合并覆盖到结尾
        self.assertEqual(parse_pages_expr(["1-3", "3-*"]).segs, [[1, None]])
        # 开区间不吞并与其不邻接的闭区间（保留中间页）
        self.assertEqual(parse_pages_expr(["1,3,5", "7-*"]).segs,
                         [[1, 1], [3, 3], [5, 5], [7, None]])

    def test_dedupe(self):
        self.assertEqual(parse_pages_expr(["1-3", "1-3"]).segs, [[1, 3]])

    def test_none_empty(self):
        self.assertIsNone(parse_pages_expr(None))
        self.assertIsNone(parse_pages_expr([]))
        self.assertIsNone(parse_pages_expr([""]))

    def test_invalid(self):
        # 仍非法的输入：0/-1/倒序区间/残缺区间/未知筛选词
        for v in ("0", "-1", "3-1", "1-", "unknown-atom-zzz"):
            with self.assertRaises(ValueError, msg=f"{v!r} 应报错"):
                parse_pages_expr([v])

    def test_filter_words(self):
        # 数字段 + 筛选词同 flag（逗号切分）：数字页段与 filter_groups 并存
        p = parse_pages_expr(["1-3,name=cover"])
        self.assertEqual(p.segs, [[1, 3]])
        self.assertTrue(p.filter_groups)
        self.assertIn("name=cover", p.tokens)
        # 纯筛选词：segs 为空、filter_groups 非空
        p2 = parse_pages_expr(["封面"])
        self.assertEqual(p2.segs, [])
        self.assertTrue(p2.filter_groups)
        # '+'=AND 分组（如 封面+双页 为一组内 AND）
        p3 = parse_pages_expr(["封面+双页"])
        self.assertTrue(p3.filter_groups)
        # 逗号=OR：两个筛选词各成一组
        p4 = parse_pages_expr(["封面,双页"])
        self.assertEqual(len(p4.filter_groups), 2)
        # format_pages_hint 含筛选词尾巴
        self.assertIn("name=cover", mod.format_pages_hint(p))


class TestExpandPages(unittest.TestCase):
    """--pages 展开：0-based 选中索引 + 越界汇总。"""

    def test_all_selected(self):
        self.assertEqual(expand_pages([[1, 3], [5, 5]], 5), ([0, 1, 2, 4], []))

    def test_open_to_total(self):
        self.assertEqual(expand_pages([[3, None]], 5), ([2, 3, 4], []))

    def test_out_of_range_mixed(self):
        self.assertEqual(expand_pages([[1, 2], [8, 9]], 5), ([0, 1], [8, 9]))

    def test_out_of_range_all(self):
        self.assertEqual(expand_pages([[6, 7]], 5), ([], [6, 7]))

    def test_none_pages(self):
        self.assertEqual(expand_pages(None, 5), (None, []))

    def test_open_all_out_of_range(self):
        # 开区间起点已超过总页数：range 空 → 空命中（触发空命中终止）
        self.assertEqual(expand_pages([[6, None]], 5), ([], []))

    def test_neg_prefix(self):
        # v3.5.0：'-' 前缀 = 排除（负向条件），递归解析内层原子
        self.assertEqual(parse_atom("-gif"), ("neg", ("ext", "gif")))
        self.assertEqual(parse_atom("-webp"), ("neg", ("ext", "webp")))
        self.assertEqual(parse_atom("-small"), ("neg", ("small", None)))
        self.assertEqual(parse_atom("-封面"), ("neg", ("mark", "cover")))
        self.assertEqual(parse_drop_expr("-gif,small=0.6"),
                         [[("neg", ("ext", "gif"))], [("small", 0.6)]])
        self.assertEqual(parse_inspect_arg("all,-gif"), ("all", [[("neg", ("ext", "gif"))]]))
        # '-' 单独或 '--' 开头视为非法
        for bad in ("-", "--gif"):
            with self.assertRaises(ArgumentTypeError, msg=f"{bad!r} 应报错"):
                parse_atom(bad)


class TestEvalAtom(unittest.TestCase):
    """原子判定，重点：cover_extra 修复、name、处置、anom。"""

    def test_cover_hits_cover_extra(self):
        a = mkattrs(cover_extra=True)
        self.assertTrue(eval_atom(a, ("mark", "cover")))
        self.assertTrue(eval_atom(a, ("extra",)))  # 封面补位同时计入 [多余]

    def test_cover_hits_in_spine(self):
        self.assertTrue(eval_atom(mkattrs(cover=True), ("mark", "cover")))
        self.assertFalse(eval_atom(mkattrs(), ("mark", "cover")))

    def test_extra(self):
        self.assertTrue(eval_atom(mkattrs(extra=True), ("extra",)))
        self.assertFalse(eval_atom(mkattrs(), ("extra",)))

    def test_name_ci_substring(self):
        a = mkattrs(path="Cover00196.jpeg")
        self.assertTrue(eval_atom(a, ("name", "cover")))
        self.assertTrue(eval_atom(a, ("name", "00196")))
        self.assertFalse(eval_atom(a, ("name", "zzz")))

    def test_name_glob_wildcard(self):
        # name= 值含 * / ? 时按 glob 匹配；[] 仅当字面量（方括号文件名不误伤）
        base = mkattrs(path="[组名]vol03_封面_p002.png")
        self.assertTrue(eval_atom(base, ("name", "*_封面_*")))
        self.assertTrue(eval_atom(base, ("name", "vol0?_封面*")))
        self.assertTrue(eval_atom(base, ("name", "vol0?_封面_p00?")))
        self.assertTrue(eval_atom(base, ("name", "[组名]*")))       # [] 字面
        self.assertTrue(eval_atom(base, ("name", "*p002.png")))
        self.assertFalse(eval_atom(base, ("name", "vol0_封面*")))    # 缺尾数字符
        self.assertFalse(eval_atom(base, ("name", "vol0?_封_*")))    # 字符不符
        self.assertFalse(eval_atom(base, ("name", "vol0?_封面_p00x")))  # 字面不符

    def test_name_glob_case_insensitive(self):
        a = mkattrs(path="CoverP001.JPG")
        self.assertTrue(eval_atom(a, ("name", "coverp00?")))
        self.assertTrue(eval_atom(a, ("name", "*p001.*")))
        self.assertTrue(eval_atom(a, ("name", "COVER*")))

    def test_name_no_glob_keeps_substring(self):
        # 无通配符时维持子串语义（回归护栏：含方括号文件名正常命中）
        a = mkattrs(path="xxx[abc]yyy_封面.png")
        self.assertTrue(eval_atom(a, ("name", "封面")))
        self.assertTrue(eval_atom(a, ("name", "[abc]")))
        self.assertFalse(eval_atom(a, ("name", "zzz")))

    def test_mark_tags(self):
        a = mkattrs(mark={"overscale"})
        self.assertTrue(eval_atom(a, ("mark", "overscale")))
        self.assertFalse(eval_atom(a, ("mark", "rotated_double")))
        a2 = mkattrs(mark={"overscale", "rotated_double"})
        self.assertTrue(eval_atom(a2, ("mark", "rotated_double")))
        # 原有 double/animated/thumbnail/small 标记判定不破坏
        for tag in ("double", "animated", "thumbnail", "small"):
            self.assertTrue(eval_atom(mkattrs(mark={tag}), ("mark", tag)))

    def test_anom(self):
        self.assertTrue(eval_atom(mkattrs(anom=True), ("mark", "anom")))
        self.assertFalse(eval_atom(mkattrs(), ("mark", "anom")))

    def test_disposition(self):
        self.assertTrue(eval_atom(mkattrs(disposition="drop"), ("mark", "drop")))
        self.assertTrue(eval_atom(mkattrs(disposition="append"), ("mark", "append")))
        self.assertFalse(eval_atom(mkattrs(), ("mark", "drop")))
        self.assertFalse(eval_atom(mkattrs(), ("mark", "append")))
        self.assertTrue(eval_atom(mkattrs(filter_hit=True), ("mark", "filter")))
        self.assertFalse(eval_atom(mkattrs(), ("mark", "filter")))

    def test_res_size(self):
        self.assertTrue(eval_atom(mkattrs(w=1200, h=2000), ("res", ">", 1000)))
        self.assertTrue(eval_atom(mkattrs(w=120, h=200), ("res", "<", 200)))
        self.assertFalse(eval_atom(mkattrs(w=1200, h=2000), ("res", "<", 1000)))
        self.assertTrue(eval_atom(mkattrs(size=5000), ("size", ">", 1024)))
        self.assertTrue(eval_atom(mkattrs(size=500), ("size", "<", 1024)))
        self.assertFalse(eval_atom(mkattrs(size=None), ("size", ">", 1)))

    def test_neg_eval(self):
        # v3.5.0：neg 原子取反——命中内层条件的返回 False，未命中的返回 True
        gif = mkattrs(ext="gif")
        self.assertFalse(eval_atom(gif, ("neg", ("ext", "gif"))), "-gif 应排除 gif")
        self.assertTrue(eval_atom(mkattrs(ext="jpg"), ("neg", ("ext", "gif"))), "-gif 应放行 jpg")
        self.assertFalse(eval_atom(mkattrs(cover=True), ("neg", ("mark", "cover"))), "-封面 应排除封面")
        self.assertTrue(eval_atom(mkattrs(), ("neg", ("mark", "cover"))), "-封面 应放行非封面")


class TestMarkFilling(unittest.TestCase):
    """_fill_small_mark / _fill_overscale_mark 标记回填与 anom 汇总。"""

    def _mkimg(self, w, h, **kw):
        return mkattrs(w=w, h=h, dir=None, **kw)

    def test_small(self):
        # 面积口径：宽×高 < 中位面积×ratio 判小图（ratio=None 不标）
        lst = [self._mkimg(960, 1500), self._mkimg(1000, 1500), self._mkimg(100, 150)]
        fill_small(lst, 0.5)
        self.assertIn("small", lst[2]["mark"])
        self.assertNotIn("small", lst[0]["mark"])
        # 边长不小但面积小（600x800 宽>中位宽×0.5）→ 面积口径命中
        lst2 = [self._mkimg(960, 1500), self._mkimg(1000, 1500), self._mkimg(600, 800)]
        fill_small(lst2, 0.5)
        self.assertIn("small", lst2[2]["mark"])
        # ratio=None 不标
        lst3 = [self._mkimg(960, 1500), self._mkimg(1000, 1500), self._mkimg(100, 150)]
        fill_small(lst3, None)
        self.assertNotIn("small", lst3[2]["mark"])

    def test_overscale_and_rotated(self):
        # 正常页中位 (960,1500) ratio≈0.64；2000x3000 超大；1486x1920 ratio≈0.77 旋转跨页
        lst = [self._mkimg(960, 1500), self._mkimg(950, 1500), self._mkimg(1000, 1500),
               self._mkimg(2000, 3000), self._mkimg(1486, 1920)]
        fill_overscale(lst)
        self.assertIn("overscale", lst[3]["mark"])
        self.assertIn("overscale", lst[4]["mark"])
        self.assertIn("rotated_double", lst[4]["mark"])
        self.assertNotIn("overscale", lst[0]["mark"])
        self.assertTrue(lst[4]["anom"])
        self.assertTrue(lst[3]["anom"])
        self.assertFalse(lst[0]["anom"])

    def test_overscale_cover_not_exempt(self):
        # 封面尺寸异常照标 [异常]（封面不豁免）
        lst = [self._mkimg(960, 1500), self._mkimg(950, 1500), self._mkimg(1000, 1500),
               self._mkimg(3000, 1500, cover=True)]
        fill_overscale(lst)
        self.assertIn("overscale", lst[3]["mark"])
        self.assertTrue(lst[3]["anom"])


class TestInspectArg(unittest.TestCase):
    """v3.3.0：--inspect [MODE][,FILTER] 解析 → (mode, filter)。"""

    def test_defaults(self):
        self.assertEqual(parse_inspect_arg(None), ("sample", None))
        self.assertEqual(parse_inspect_arg(""), ("sample", None))
        self.assertEqual(parse_inspect_arg("sample"), ("sample", None))
        self.assertEqual(parse_inspect_arg("all"), ("all", None))

    def test_with_filter(self):
        self.assertEqual(parse_inspect_arg("all,small=0.6"),
                         ("all", [[("small", 0.6)]]))
        self.assertEqual(parse_inspect_arg("small=0.6"),
                         ("sample", [[("small", 0.6)]]))
        self.assertEqual(parse_inspect_arg("sample,封面,超大页"),
                         ("sample", [[("mark", "cover")], [("mark", "overscale")]]))

    def test_off(self):
        self.assertEqual(parse_inspect_arg("off"), ("sample", None))

    def test_invalid_token(self):
        with self.assertRaises(ArgumentTypeError):
            parse_inspect_arg("all,不存在的词")


class TestExtractSmallRatio(unittest.TestCase):
    """v3.3.0：从丢弃/过滤表达式提取 small 比例（三链路统一口径）。"""

    def test_none(self):
        self.assertIsNone(extract_small_ratio(None))
        self.assertIsNone(extract_small_ratio([[("mark", "cover")]]))

    def test_implicit_ratio_uses_default(self):
        self.assertEqual(extract_small_ratio([[("small", None)]]),
                         DEFAULT_DROP_SMALL_RATIO)

    def test_explicit_ratio(self):
        self.assertEqual(extract_small_ratio([[("small", 0.6)]]), 0.6)
        # 混合组：多组时取首个 small 比例
        self.assertEqual(extract_small_ratio(
            [[("small", 0.3)], [("mark", "cover")]]), 0.3)


class TestSmallParamAlias(unittest.TestCase):
    """v3.3.0：small 独立带参条件词，多语言别名可带比例。"""

    def _check(self, alias, expect):
        got = parse_atom(alias)
        self.assertIsNotNone(got, f"alias 未解析: {alias!r}")
        self.assertEqual(got, expect, f"alias={alias!r}")

    def test_small_implicit(self):
        for a in ("small", "异常小图", "異常小圖", "異常小画像", "極小画像", "[small]"):
            self._check(a, ("small", None))

    def test_small_with_ratio(self):
        self._check("small=0.6", ("small", 0.6))
        self._check("異常小圖=0.5", ("small", 0.5))
        self._check("異常小画像=0.7", ("small", 0.7))
        self._check("極小画像=0.8", ("small", 0.8))
        self._check("small=auto", ("small", None))

    def test_small_invalid(self):
        for v in ("small=2", "small=0", "small=abc", "small=-0.1"):
            with self.assertRaises(ArgumentTypeError, msg=f"{v!r} 应报错"):
                parse_atom(v)


class TestChainConsistency(unittest.TestCase):
    """行为护栏：转换/清单两条链路对 small/overscale 标记与统一 --drop 语义保持一致。"""

    def _list_record(self, src: Path, *opts) -> dict:
        j = src.parent / "list.json"
        r = _run_cli("--list-images", *opts, "--json-out", str(j), str(src))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return json.loads(j.read_text(encoding="utf-8"))

    def _list_marks(self, src: Path, *opts) -> list:
        data = self._list_record(src, *opts)
        return [m for img in data["files"][0]["images"] for m in img["marks"]]

    def test_conversion_drops_overscale(self):
        # 转换链路必须回填 overscale 标记，--drop overscale 才能命中
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_img_epub(d, [(100, 150), (100, 150), (300, 400)])
            out = d / "out"
            r = _run_cli("--json", "--drop", "overscale", "--output-dir", str(out), str(ep))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(len(_image_names_in(out / "multi.cbz")), 2,
                             "超大页应被 --drop overscale 丢弃")
            self.assertEqual(_last_json(r)["files"][0]["dropped_filter"], 1)

    def test_list_small_marks_both_chains(self):
        # cbz 直读与 epub 解包两条链路都必须回填 small 标记
        for kind in ("cbz", "epub"):
            with self.subTest(chain=kind), tempfile.TemporaryDirectory() as td:
                d = Path(td)
                if kind == "cbz":
                    src = _make_cbz(d / "v.cbz", {
                        "a.png": _img_bytes(100, 150),
                        "b.png": _img_bytes(100, 150),
                        "c.png": _img_bytes(20, 15)})
                else:
                    src = _make_img_epub(d, [(100, 150), (100, 150), (20, 15)])
                data = self._list_record(src, "--drop", "small")
                self.assertEqual(data["summary"]["small"], 1)
                self.assertEqual(data["summary"]["dropped"], 1)

    def test_list_overscale_marks_both_chains(self):
        for kind in ("cbz", "epub"):
            with self.subTest(chain=kind), tempfile.TemporaryDirectory() as td:
                d = Path(td)
                if kind == "cbz":
                    src = _make_cbz(d / "v.cbz", {
                        "a.png": _img_bytes(100, 150),
                        "b.png": _img_bytes(100, 150),
                        "c.png": _img_bytes(300, 400)})
                else:
                    src = _make_img_epub(d, [(100, 150), (100, 150), (300, 400)])
                self.assertIn("overscale", self._list_marks(src))

    def test_list_expr_small_priority(self):
        # 清单表达式内 small 条件（--list-images small=...）同样驱动标记
        with tempfile.TemporaryDirectory() as td:
            src = _make_cbz(Path(td) / "v.cbz", {
                "a.png": _img_bytes(100, 150),
                "b.png": _img_bytes(100, 150),
                "c.png": _img_bytes(20, 15)})
            data = self._list_record(src, "small=0.9")
            self.assertEqual(data["summary"]["small"], 1)
            self.assertEqual(data["summary"]["dropped"], 1)



class TestZipSafety(unittest.TestCase):
    """_safe_zip_extract 驱动器相对路径（C:foo）与 .. 跳转逃逸防护（v3.1.0 P0 修复护栏）。"""

    def test_drive_relative_and_dotdot_blocked(self):
        import io
        from zipfile import ZipFile, ZipInfo
        buf = io.BytesIO()
        with ZipFile(buf, "w") as zf:
            zf.writestr(ZipInfo("C:evil.txt"), b"x")  # 驱动器相对路径
            zf.writestr("../evil.txt", b"x")          # .. 跳转
            zf.writestr("ok.txt", b"y")               # 合法条目
        buf.seek(0)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            with ZipFile(buf) as zf:
                mod._safe_zip_extract(zf, out)
            self.assertTrue((out / "ok.txt").exists(), "合法条目应解出")
            self.assertFalse((out / "evil.txt").exists(), "C:foo 条目不得写出")
            self.assertFalse((out.parent / "evil.txt").exists(), ".. 跳转不得逃逸")


class TestRepack(unittest.TestCase):
    """--repack 输出名还原 + 已有 ComicInfo 原样带回 + 已存在跳过。"""

    @staticmethod
    def _args(**kw):
        base = dict(no_comicinfo=False, setinfo=None, output_dir=None, overwrite=False)
        base.update(kw)
        return types.SimpleNamespace(**base)

    def test_repack_restores_name_with_comicinfo(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            src = base / "vol_cbz"
            src.mkdir()
            (src / "p1.jpg").write_bytes(b"fake-jpg")
            (src / "ComicInfo.xml").write_text(
                "<ComicInfo><Title>Vol 1</Title></ComicInfo>", encoding="utf-8")
            self.assertTrue(mod.repack_one(src, self._args()))
            out = base / "vol.cbz"
            self.assertTrue(out.exists(), "应还原为 vol.cbz")
            with zipfile.ZipFile(out) as zf:
                names = zf.namelist()
                self.assertIn("p1.jpg", names)
                self.assertIn("ComicInfo.xml", names)
                self.assertIn("Vol 1", zf.read("ComicInfo.xml").decode("utf-8"),
                              "已有 ComicInfo 应原样带回")

    def test_repack_skips_existing_without_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            src = base / "vol_cbz"
            src.mkdir()
            (src / "p1.jpg").write_bytes(b"fake-jpg")
            existing = base / "vol.cbz"
            existing.write_bytes(b"OLD")
            self.assertTrue(mod.repack_one(src, self._args()))
            self.assertEqual(existing.read_bytes(), b"OLD", "已存在且无 overwrite 应跳过")


class TestWindowsPathName(unittest.TestCase):
    """name 原子对 WindowsPath 文件名不崩溃（v3.1.0 修复护栏）。"""

    def test_name_atom_with_windows_path(self):
        from pathlib import PureWindowsPath
        a = mkattrs(path=PureWindowsPath(r"D:\manga\Cover001.jpeg"))
        self.assertTrue(eval_atom(a, ("name", "cover")), "WindowsPath 应正常匹配纯文件名")
        self.assertFalse(eval_atom(a, ("name", "zzz")))
        self.assertFalse(eval_atom(a, ("name", "manga")), "目录路径不应计入 name= 匹配")


class TestExitCodeSemantics(unittest.TestCase):
    """v3.5.0 退出码语义：0=全部成功、1=有失败文件、2=参数用法/目标不存在。"""

    def test_bad_flag_exit_2(self):
        self.assertEqual(_run_cli("--no-such-flag").returncode, 2, "参数用法错误应退出 2")

    def test_missing_path_exit_2(self):
        self.assertEqual(_run_cli(str(MAIN.parent / "no_such_dir_xyz")).returncode, 2, "目标路径不存在应退出 2")

    def test_broken_convert_exit_1(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d, broken=True)
            r = _run_cli("--output-dir", str(d / "out"), str(ep))
            self.assertEqual(r.returncode, 1, "转换失败应退出 1")

    def test_success_convert_exit_0(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d, broken=False)
            r = _run_cli("--output-dir", str(d / "out"), str(ep))
            self.assertEqual(r.returncode, 0, "全部成功应退出 0")

    def test_repack_no_dir_exit_2(self):
        """v3.5.0：--repack 无可用解包目录 / 无 _cbz 目录 → 退出 2 且计入失败。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "empty").mkdir()
            r = _run_cli("--repack", str(d / "empty"))
            self.assertEqual(r.returncode, 2, "repack 无 _cbz 解包目录应退出 2")
            r2 = _run_cli("--repack", str(d))
            self.assertEqual(r2.returncode, 2, "repack 空目录应退出 2")

    def test_unpack_broken_exit_1(self):
        """v3.5.0：--unpack 解包失败 → 退出 1。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d, broken=True)
            r = _run_cli("--unpack", str(ep))
            self.assertEqual(r.returncode, 1, "unpack 失败应退出 1")

    def test_inspect_broken_exit_1(self):
        """v3.5.0：--inspect 异常/损坏 → 退出 1。目标路径须置于 --inspect 之前（带值选项）。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d, broken=True)
            r = _run_cli(str(ep), "--inspect")
            self.assertEqual(r.returncode, 1, "inspect 损坏样本应退出 1")

    def test_ctrl_c_exit_130_guard(self):
        """v3.5.0 源码护栏：转换链路 Ctrl+C 分支应 sys.exit(130)（128+SIGINT）。"""
        src = inspect.getsource(mod)
        self.assertIn("sys.exit(130", src, "转换链路应含 Ctrl+C 退出 130 分支")


class TestInspectJsonFormats(unittest.TestCase):
    """v3.4.0 --inspect --json formats 汇总字段（源码护栏 + 子进程实测）。"""

    def test_summary_helper_keeps_only_formats(self):
        helper = mod._inspect_img_summary
        self.assertEqual(list(inspect.signature(helper).parameters), ["fmt_counter"])
        self.assertEqual(set(helper({"jpeg": 42}).keys()), {"formats"})
        self.assertEqual(helper({"jpeg": 42})["formats"], {"jpeg": 42})
        self.assertIsNone(helper({})["formats"], "空计数时 formats 应为 null")

    def test_base_fields_include_formats(self):
        src = inspect.getsource(mod._emit_inspect_json)
        self.assertIn('"filter_hits", "formats")', src, "精简行 base_fields 应含 formats")

    def test_summary_wired_to_both_branches(self):
        src = inspect.getsource(mod)
        self.assertGreaterEqual(
            src.count("_inspect_img_summary("), 3,
            "helper 定义 + CBZ 分支 + EPUB 分支均应出现 _inspect_img_summary 调用")

    def test_inspect_json_stdout_has_formats(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d, broken=False)
            r = _run_cli("--inspect", "all", "--json", str(ep))
            self.assertEqual(r.returncode, 0)
            self.assertIn('"formats"', r.stdout, "inspect --json 精简行应带 formats")


class TestVersionGuard(unittest.TestCase):
    """v3.8.0 版本号同步护栏：__version__ / docstring 更新日志。"""

    def test_version_is_3_8_0(self):
        self.assertEqual(mod.__version__, "3.8.0")

    def test_docstring_changelog_has_3_8_0(self):
        self.assertIn("v3.8.0", mod.__doc__)
        self.assertIn("退出码", mod.__doc__)


class TestImgEditOps(unittest.TestCase):
    """--img-edit 三操作（quality/flip/trim）解析与边界（v3.6.0）。"""

    def test_flip_accepts_xyboth(self):
        self.assertEqual(parse_img_edit(["flip=x"]), [("flip", "x")])
        self.assertEqual(parse_img_edit(["flip=y"]), [("flip", "y")])
        self.assertEqual(parse_img_edit(["flip=both"]), [("flip", "both")])

    def test_flip_bad_value(self):
        for v in ("z", "", "diag", "xy"):
            with self.subTest(v=v):
                with self.assertRaises(ValueError):
                    parse_img_edit([f"flip={v}"])

    def test_quality_bounds(self):
        self.assertEqual(parse_img_edit(["quality=1"]), [("quality", 1)])
        self.assertEqual(parse_img_edit(["quality=100"]), [("quality", 100)])
        self.assertEqual(parse_img_edit(["quality=80"]), [("quality", 80)])
        for v in ("0", "101", "-1", "abc", "", "95.5"):
            with self.subTest(v=v):
                with self.assertRaises(ValueError):
                    parse_img_edit([f"quality={v}"])

    def test_quality_requires_value(self):
        with self.assertRaises(ValueError):
            parse_img_edit(["quality"])

    def test_trim_defaults_and_bounds(self):
        self.assertEqual(parse_img_edit(["trim"]), [("trim", 0.05)])
        self.assertEqual(parse_img_edit(["trim=auto"]), [("trim", 0.05)])
        self.assertEqual(parse_img_edit(["trim=0.2"]), [("trim", 0.2)])
        self.assertEqual(parse_img_edit(["trim=1"]), [("trim", 1.0)])
        for v in ("1.5", "-0.1", "abc", "2"):
            with self.subTest(v=v):
                with self.assertRaises(ValueError):
                    parse_img_edit([f"trim={v}"])

    def test_conflict_rule_extended(self):
        with self.assertRaises(ValueError):
            parse_img_edit(["quality=80", "quality=90"])
        with self.assertRaises(ValueError):
            parse_img_edit(["flip=x", "flip=y"])
        with self.assertRaises(ValueError):
            parse_img_edit(["trim=auto", "trim=0.1"])
        self.assertEqual(parse_img_edit(["quality=80", "quality=80"]), [("quality", 80)])

    def test_scale_percent_and_width(self):
        # 百分比相对缩放
        self.assertEqual(parse_img_edit(["scale=200%"]), [("scale", ("percent", 200.0))])
        self.assertEqual(parse_img_edit(["scale=50%"]), [("scale", ("percent", 50.0))])
        self.assertEqual(parse_img_edit(["scale=100%"]), [("scale", ("percent", 100.0))])
        # 目标宽度像素
        self.assertEqual(parse_img_edit(["scale=1200w"]), [("scale", ("width", 1200))])
        self.assertEqual(parse_img_edit(["scale=1w"]), [("scale", ("width", 1))])
        self.assertEqual(parse_img_edit(["scale=100000w"]), [("scale", ("width", 100000))])
        # 大小写不敏感 & 空格容忍
        self.assertEqual(parse_img_edit(["scale=200W"]), [("scale", ("width", 200))])
        self.assertEqual(parse_img_edit(["scale= 150% "]), [("scale", ("percent", 150.0))])

    def test_scale_bad_values(self):
        for v in ("", "abc", "200", "w", "0%", "-5%", "1001%", "0w", "100001w", "12.5w",
                  "1.5x", "abc%", "50w%", "999999999999w"):
            with self.subTest(v=v):
                with self.assertRaises(ValueError):
                    parse_img_edit([f"scale={v}"])
        with self.assertRaises(ValueError):
            parse_img_edit(["scale"])

    def test_scale_conflict_rule(self):
        # 两种语法互异元组 → 冲突
        with self.assertRaises(ValueError):
            parse_img_edit(["scale=200%", "scale=1200w"])
        with self.assertRaises(ValueError):
            parse_img_edit(["scale=50%", "scale=60%"])
        with self.assertRaises(ValueError):
            parse_img_edit(["scale=1200w", "scale=1000w"])
        # 相同值幂等忽略
        self.assertEqual(parse_img_edit(["scale=200%", "scale=200%"]),
                         [("scale", ("percent", 200.0))])
        self.assertEqual(parse_img_edit(["scale=1200w", "scale=1200w"]),
                         [("scale", ("width", 1200))])

    def test_unknown_op_supported_lists_new_ops(self):
        with self.assertRaises(ValueError) as cm:
            parse_img_edit(["sepia"])
        msg = str(cm.exception)
        for op in ("rotate", "flip", "quality", "trim", "strip", "scale"):
            self.assertIn(op, msg, f"supported 提示应含 {op}")

    def test_pipeline_order_kept(self):
        ops = dict(parse_img_edit(["strip+quality=80+flip=both+trim+scale=1200w"]))
        self.assertEqual(list(ops), ["flip", "quality", "scale", "trim", "strip"])
        self.assertEqual(ops["flip"], "both")
        self.assertEqual(ops["quality"], 80)
        self.assertEqual(ops["scale"], ("width", 1200))
        self.assertEqual(ops["trim"], 0.05)

    def test_grayscale_no_value(self):
        self.assertEqual(parse_img_edit(["grayscale"]), [("grayscale", None)])
        with self.assertRaises(ValueError):
            parse_img_edit(["grayscale=1"])
        with self.assertRaises(ValueError):
            parse_img_edit(["grayscale=on"])

    def test_format_parse_values(self):
        # jpeg/png/webp + 别名 jpg；bg=None 表示走默认补白（写入层填白）
        self.assertEqual(parse_img_edit(["format=jpeg"]),
                         [("format", ("JPEG", "jpg", None))])
        self.assertEqual(parse_img_edit(["format=jpg"]),
                         [("format", ("JPEG", "jpg", None))])
        self.assertEqual(parse_img_edit(["format=png"]),
                         [("format", ("PNG", "png", None))])
        self.assertEqual(parse_img_edit(["format=webp"]),
                         [("format", ("WEBP", "webp", None))])
        # 大小写与空格容忍
        self.assertEqual(parse_img_edit(["format= JPEG "]),
                         [("format", ("JPEG", "jpg", None))])

    def test_format_backfill_colors(self):
        # 补色：white / black / #RRGGBB；非 JPEG 忽略补色
        self.assertEqual(parse_img_edit(["format=jpeg,white"]),
                         [("format", ("JPEG", "jpg", (255, 255, 255)))])
        self.assertEqual(parse_img_edit(["format=jpeg,black"]),
                         [("format", ("JPEG", "jpg", (0, 0, 0)))])
        self.assertEqual(parse_img_edit(["format=jpeg,#ff0000"]),
                         [("format", ("JPEG", "jpg", (255, 0, 0)))])
        # png/webp 保留 alpha，补色参数无意义 → 忽略为 None
        self.assertEqual(parse_img_edit(["format=png,black"]),
                         [("format", ("PNG", "png", None))])

    def test_format_bad_values(self):
        for v in ("", "bmp", "gif", "#ff00", "abc", "0",
                  "jpeg,#12345", "jpeg,rgb(1,2,3)", "jpeg,notacolor"):
            with self.subTest(v=v):
                with self.assertRaises(ValueError):
                    parse_img_edit([f"format={v}"])
        with self.assertRaises(ValueError):
            parse_img_edit(["format"])

    def test_format_conflict_idempotent(self):
        with self.assertRaises(ValueError):
            parse_img_edit(["format=jpeg", "format=png"])
        with self.assertRaises(ValueError):
            parse_img_edit(["format=jpeg", "format=jpeg,black"])
        self.assertEqual(parse_img_edit(["format=jpeg", "format=jpeg"]),
                         [("format", ("JPEG", "jpg", None))])

    def test_pipeline_order_grayscale_before_format(self):
        # 固定管线顺序：flip → grayscale → format → quality → scale → trim → strip
        ops = dict(parse_img_edit(
            ["strip+format=webp+grayscale+flip=x+quality=80+trim+scale=1200w"]))
        self.assertEqual(list(ops),
                         ["flip", "grayscale", "format", "quality", "scale", "trim", "strip"])


class TestImgEditGuard(unittest.TestCase):
    """--img-edit 三操作实现痕迹护栏（常量/文档/CLI 行为）。"""

    def test_pipeline_order_contains_trim(self):
        self.assertIn("trim", mod._IMAGEDIT_PIPELINE_ORDER)
        # flip/quality 均在 strip 前、trim 也参与管线
        self.assertLess(mod._IMAGEDIT_PIPELINE_ORDER.index("flip"),
                        mod._IMAGEDIT_PIPELINE_ORDER.index("strip"))
        self.assertLess(mod._IMAGEDIT_PIPELINE_ORDER.index("quality"),
                        mod._IMAGEDIT_PIPELINE_ORDER.index("strip"))
        self.assertLess(mod._IMAGEDIT_PIPELINE_ORDER.index("trim"),
                        mod._IMAGEDIT_PIPELINE_ORDER.index("strip"))

    def test_quality_default_constant(self):
        self.assertEqual(mod._IMAGEDIT_QUALITY_DEFAULT, 95)

    def test_trim_safe_constant(self):
        self.assertEqual(mod._IMAGEDIT_TRIM_SAFE, 8)

    def test_docstring_mentions_new_ops(self):
        doc = mod.__doc__ if isinstance(mod.__doc__, str) else ""
        for kw in ("flip（x=水平镜像", "quality=1-100", "trim（自动白边裁剪",
                   "scale=NNN%", "scale=NNNw", "grayscale（灰度化", "format=jpeg|png|webp"):
            self.assertIn(kw, doc, f"docstring v3.6.0 段应提到 {kw}")

    def test_cli_bad_quality_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d)
            r = _run_cli(str(ep), "--img-edit", "quality=0")
            self.assertEqual(r.returncode, 2)

    def test_cli_bad_flip_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d)
            r = _run_cli(str(ep), "--img-edit", "flip=diag")
            self.assertEqual(r.returncode, 2)

    def test_cli_bad_trim_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d)
            r = _run_cli(str(ep), "--img-edit", "trim=1.5")
            self.assertEqual(r.returncode, 2)

    def test_cli_bad_scale_exit_2(self):
        for v in ("0%", "-5%", "1001%", "0w", "100001w", "abc", "1200"):
            with self.subTest(v=v):
                with tempfile.TemporaryDirectory() as td:
                    d = Path(td)
                    ep = _make_mini_epub(d)
                    r = _run_cli(str(ep), "--img-edit", f"scale={v}")
                    self.assertEqual(r.returncode, 2, f"scale={v} 应退出 2")

    def test_scale_applies_inplace_cbz(self):
        """就地修正 CBZ：scale=NNN% 等比放大、scale=NNNw 锁定目标宽度（高按比例）。"""
        png = TestCbzPageOrderNatsort._make_png_bytes()  # 16x8 PNG
        cbz = Path(tempfile.mkdtemp()) / "s.cbz"
        with zipfile.ZipFile(cbz, "w") as z:
            z.writestr("p001.png", png)
        from PIL import Image as PImage

        def _size(path):
            with zipfile.ZipFile(path) as z:
                return PImage.open(io.BytesIO(z.read("p001.png"))).size

        # 百分比：16x8 → 200% → 32x16
        r = _run_cli(str(cbz), "--img-edit", "scale=200%")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(_size(cbz), (32, 16))

        # 目标宽度：重置为原图后 800w → 宽 800、高按 8/16 比例 = 400
        cbz2 = Path(tempfile.mkdtemp()) / "s.cbz"
        with zipfile.ZipFile(cbz2, "w") as z:
            z.writestr("p001.png", png)
        r = _run_cli(str(cbz2), "--img-edit", "scale=800w")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(_size(cbz2), (800, 400))

    def test_pipeline_order_guard_grayscale_format(self):
        # flip < grayscale < format < quality < scale < trim < strip
        order = mod._IMAGEDIT_PIPELINE_ORDER
        self.assertIn("grayscale", order)
        self.assertIn("format", order)
        for op in ("flip", "grayscale", "format", "quality", "scale", "trim", "strip"):
            self.assertTrue(op in order, f"管线顺序应含 {op}")
        self.assertLess(order.index("flip"), order.index("grayscale"))
        self.assertLess(order.index("grayscale"), order.index("format"))
        self.assertLess(order.index("format"), order.index("quality"))
        self.assertLess(order.index("quality"), order.index("strip"))
        # implemented 集合含二者
        for op in ("grayscale", "format"):
            self.assertIn(op, mod._IMAGEDIT_IMPLEMENTED)

    def test_format_constants(self):
        self.assertEqual(mod._IMAGEDIT_FORMAT_ALIASES,
                         {"jpeg": "JPEG", "jpg": "JPEG", "png": "PNG", "webp": "WEBP"})
        self.assertEqual(mod._IMAGEDIT_FORMAT_SUFFIX,
                         {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"})
        self.assertEqual(mod._IMAGEDIT_FORMAT_TRANSPARENT, (255, 255, 255))

    def test_help_texts_mention_grayscale_format(self):
        # 四语 help.img_edit 均提到 grayscale 与 format（源码护栏）
        src = inspect.getsource(mod)
        for block in ("无效的 format 值", "無效的 format 值",
                      "grayscale", "format=jpeg|png|webp",
                      "グレースケール化", "灰階化",
                      "fixed pipeline order rotate→flip→grayscale→format"):
            self.assertIn(block, src, f"源码应含 {block}")

    def test_cli_bad_format_exit_2(self):
        for v in ("", "bmp", "gif", "jpeg,#12345", "jpeg,notacolor"):
            with self.subTest(v=v):
                with tempfile.TemporaryDirectory() as td:
                    d = Path(td)
                    ep = _make_mini_epub(d)
                    r = _run_cli(str(ep), "--img-edit", f"format={v}")
                    self.assertEqual(r.returncode, 2, f"format={v} 应退出 2")

    def test_grayscale_applies_inplace_cbz(self):
        """就地修正 CBZ：grayscale 灰度化 → 三通道等值、仍为 RGB。"""
        png = TestCbzPageOrderNatsort._make_png_bytes()  # 16x8 渐变 RGB
        cbz = Path(tempfile.mkdtemp()) / "g.cbz"
        with zipfile.ZipFile(cbz, "w") as z:
            z.writestr("p001.png", png)
        r = _run_cli(str(cbz), "--img-edit", "grayscale")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with zipfile.ZipFile(cbz) as z:
            from PIL import Image as PImage
            img = PImage.open(io.BytesIO(z.read("p001.png"))).convert("RGB")
            self.assertEqual(img.mode, "RGB")  # 泛灰后仍 RGB
            w, h = img.size
            px = img.load()
            # 抽查多个点：三通道等值（L=R=G=B）
            for x, y in ((0, 0), (5, 3), (15, 7), (7, 2)):
                rv, gv, bv = px[x, y]
                self.assertEqual((rv, gv, bv),
                                 (rv, rv, rv), f"({x},{y}) 应灰阶等值")

    def test_format_switch_suffix_inplace_cbz(self):
        """就地修正 CBZ：format=png → 条目后缀 .png、内容为 PNG；同名旧条目替换。"""
        png = TestCbzPageOrderNatsort._make_png_bytes()  # 16x8 RGB PNG
        cbz = Path(tempfile.mkdtemp()) / "f.cbz"
        with zipfile.ZipFile(cbz, "w") as z:
            z.writestr("p001.png", png)
        r = _run_cli(str(cbz), "--img-edit", "format=png")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with zipfile.ZipFile(cbz) as z:
            self.assertIn("p001.png", z.namelist())  # 同名 PNG 仍存在
            from PIL import Image as PImage
            img = PImage.open(io.BytesIO(z.read("p001.png")))
            self.assertEqual(img.format, "PNG")


class TestCbzPageOrderNatsort(unittest.TestCase):
    """就地修正（--img-edit/--pages）页号基准 = 文件名自然排序（与 --list-images 一致）。

    构造内部条目乱序的 CBZ（存储序 p003→p001→p002→p004，目录名自然序 p001→…→p004），
    验证 --pages 2 命中自然序第 2 张 p002，而非存储序第 2 张 p001（防回退）。
    """

    @staticmethod
    def _make_png_bytes() -> bytes:
        img = Image.new("RGB", (16, 8))
        px = img.load()
        for x in range(16):
            for y in range(8):
                px[x, y] = (x * 15, y * 30, 128)
        b = io.BytesIO()
        img.save(b, format="PNG")
        return b.getvalue()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cbz = Path(self.tmp.name) / "jumbled.cbz"
        self.png = self._make_png_bytes()
        order = ["p003.png", "p001.png", "p002.png", "p004.png"]  # 存储序 ≠ 自然序
        with zipfile.ZipFile(self.cbz, "w") as z:
            for n in order:
                z.writestr(n, self.png)

    def tearDown(self):
        self.tmp.cleanup()

    def _changed(self) -> list[str]:
        out = []
        with zipfile.ZipFile(self.cbz) as z:
            for n in ("p001.png", "p002.png", "p003.png", "p004.png"):
                if z.read(n) != self.png:
                    out.append(n)
        return out

    def test_pages_hit_natsorted_index(self):
        edited, total = mod._rewrite_cbz_images(
            self.cbz, [("flip", "both")], pages_expr=parse_pages_expr(["2"]))
        self.assertEqual(edited, 1)
        self.assertEqual(total, 4)
        self.assertEqual(self._changed(), ["p002.png"])

    def test_guard_sort_present(self):
        src = inspect.getsource(mod._rewrite_cbz_images)
        self.assertIn(
            "img_infos.sort(key=lambda i: natural_key(Path(i.filename)))", src)

    def test_cli_pages_on_jumbled_cbz(self):
        r = _run_cli(str(self.cbz), "--img-edit", "flip=both", "--pages", "2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self._changed(), ["p002.png"])

    def test_pages_name_filter(self):
        # 方案A：就地修正按压缩包内文件名筛页（name= 子串命中）
        edited, total = mod._rewrite_cbz_images(
            self.cbz, [("flip", "both")], pages_expr=parse_pages_expr(["name=p003"]))
        self.assertEqual(edited, 1)
        self.assertEqual(self._changed(), ["p003.png"])

    def test_pages_name_glob_wildcard(self):
        # name= 含 * / ? 时按 glob 匹配文件名选中多页
        edited, total = mod._rewrite_cbz_images(
            self.cbz, [("flip", "both")], pages_expr=parse_pages_expr(["name=p00?"]))
        self.assertEqual(edited, 4)
        self.assertEqual(total, 4)
        self.assertEqual(self._changed(),
                         ["p001.png", "p002.png", "p003.png", "p004.png"])

    def test_pages_name_glob_specific_subset(self):
        # glob 精确到特定页：p00? 只配三位数字文件名
        edited, total = mod._rewrite_cbz_images(
            self.cbz, [("flip", "both")], pages_expr=parse_pages_expr(["name=*003"]))
        self.assertEqual(edited, 1)
        self.assertEqual(self._changed(), ["p003.png"])

    def test_pages_name_glob_no_empty_hit_raises(self):
        # glob 零命中 → 本文件失败（与子串筛页空命中语义一致），不中断整批
        with self.assertRaises(mod.PagesEmptyError):
            mod._rewrite_cbz_images(
                self.cbz, [("flip", "both")],
                pages_expr=parse_pages_expr(["name=zzz_*"]))
    def test_pages_name_filter_dryrun_lists_hits(self):
        # dry-run：正式改写前必须输出命中清单（页号+文件名），且不落盘
        r = _run_cli(str(self.cbz), "--img-edit", "flip=both",
                     "--pages", "name=p002", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2", r.stdout)          # 自然序第 2 页
        self.assertIn("p002.png", r.stdout)   # 命中文件名入清单
        self.assertEqual(self._changed(), []) # dry-run 不改文件

    def test_pages_filter_empty_hit_counts_failure(self):
        # 筛选词空命中 → 本文件计失败，退出码 1（不再 sys.exit 打断批量）
        r = _run_cli(str(self.cbz), "--img-edit", "flip=both",
                     "--pages", "name=zzz_no_match")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_pages_name_exact_match(self):
        # name== 精确匹配整个文件名（含扩展名，不区分大小写）
        edited, total = mod._rewrite_cbz_images(
            self.cbz, [("flip", "both")], pages_expr=parse_pages_expr(["name==P003.PNG"]))
        self.assertEqual(edited, 1)
        self.assertEqual(self._changed(), ["p003.png"])

    def test_pages_name_exact_ignores_substr(self):
        # name== 不做子串：p1 是 p003 的父串，但文件名 p1 不是完整文件名 → 空命中本文件失败
        with self.assertRaises(mod.PagesEmptyError):
            mod._rewrite_cbz_images(
                self.cbz, [("flip", "both")], pages_expr=parse_pages_expr(["name==p1"]))
        self.assertEqual(self._changed(), [])

    def test_atom_parse_name_exact(self):
        self.assertEqual(mod._parse_atom("name==p003.png"), ("name_exact", "p003.png"))
        self.assertEqual(mod._parse_atom("name=p003"), ("name", "p003"))
        # 双等号（精确）优先于单等号（子串）
        self.assertEqual(mod._parse_atom("name==cover"), ("name_exact", "cover"))

    def test_atom_parse_name_quoted_exact(self):
        # 引号包裹 = 精确（等价 name==），双引号/单引号均可
        for q in ('"', "'"):
            self.assertEqual(mod._parse_atom(f"name={q}p003.png{q}"),
                             ("name_exact", "p003.png"))
        # 未包裹仍为子串
        self.assertEqual(mod._parse_atom("name=p003"), ("name", "p003"))

    def test_pages_name_quoted_exact_match(self):
        # name="文件名" 精确命中（含扩展名、大小写不敏感）
        edited, total = mod._rewrite_cbz_images(
            self.cbz, [("flip", "both")],
            pages_expr=parse_pages_expr(['name="P003.PNG"']))
        self.assertEqual(edited, 1)
        self.assertEqual(self._changed(), ["p003.png"])


class TestPathInside(unittest.TestCase):
    """_path_inside 边界校验（v3.6.4 P1 修复护栏）。"""

    def test_normal_child_ok(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "manga"
            root.mkdir()
            child = root / "images" / "a.jpg"
            child.parent.mkdir()
            child.write_bytes(b"x")
            self.assertTrue(mod._path_inside(root, child))
            self.assertTrue(mod._path_inside(root, root), "root 自身视为内部")

    def test_dotdot_escape_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "manga"
            root.mkdir()
            evil = Path(td) / "evil.jpg"
            evil.write_bytes(b"x")
            joined = (root / "../evil.jpg").resolve()
            self.assertTrue(joined.exists(), "样本文件应存在")
            self.assertFalse(mod._path_inside(root, joined), ".. 跳转应被拒绝")

    def test_absolute_and_parent_escape_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "manga"
            root.mkdir()
            # 系统绝对路径天然在 root 之外
            abs_path = Path("C:/Windows/System32/notepad.exe").resolve()
            self.assertFalse(mod._path_inside(root, abs_path), "绝对路径应被拒绝")
            # root 的父目录整体
            self.assertFalse(mod._path_inside(root, Path(td)), "父目录应被拒绝")

    def test_identity_ok(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "manga"
            root.mkdir()
            self.assertTrue(mod._path_inside(root, root / "sub" / ".." / "a.png"))


class TestUnpackSafety(unittest.TestCase):
    """--unpack 临时目录提交 + reserved 一致性（v3.6.4 P1/P2 修复护栏）。"""

    PNG1X1 = bytes.fromhex(
        "89504e470d0a1a0a0000000d494844520000000100000001080600000"
        "01f15c4890000000d49444154789c626001000000ffff030000060005"
        "7fbfabd40000000049454e44ae426082")

    @staticmethod
    def _make_cbz(d: Path, name: str = "vol.cbz") -> Path:
        p = d / name
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("p001.png", TestUnpackSafety.PNG1X1)
            z.writestr("p002.png", TestUnpackSafety.PNG1X1)
        return p

    def test_broken_unpack_leaves_no_output_dir(self):
        """损坏 zip：解包抛异常，不得残留最终输出目录或临时目录。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d, broken=True)
            out_root = d / "out"
            out_root.mkdir()
            with self.assertRaises(zipfile.BadZipFile):
                mod.unpack_ebook(ep, out_root)
            self.assertFalse((out_root / f"{ep.stem}_epub").exists(),
                             "失败解包不应残留最终输出目录")
            leftovers = [p for p in out_root.iterdir() if p.name.startswith(".manga_unpack_")]
            self.assertEqual(leftovers, [], "失败解包不应残留临时目录")

    def test_pages_empty_hit_leaves_no_output_dir(self):
        """--pages 全部越界空命中：本文件失败且不残留输出目录。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            cbz = self._make_cbz(d)
            out_root = d / "out"
            out_root.mkdir()
            with self.assertRaises(mod.PagesEmptyError):
                mod.unpack_ebook(cbz, out_root, pages_expr=parse_pages_expr(["99"]))
            self.assertFalse((out_root / "vol_cbz").exists(),
                             "空命中不应残留最终输出目录")

    def test_does_not_touch_existing_user_dir(self):
        """已存在同名用户目录：避让到 (N)，原目录原样保留不误删。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            cbz = self._make_cbz(d)
            out_root = d / "out"
            out_root.mkdir()
            user = out_root / "vol_cbz"
            user.mkdir()
            sentinel = user / "keep.txt"
            sentinel.write_text("user data", encoding="utf-8")
            got = mod.unpack_ebook(cbz, out_root)
            self.assertEqual(got.name, "vol_cbz (2)", "已存在目录应避让到 (2)")
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "user data",
                             "用户目录不得被删改")
            self.assertTrue((got / "p001.png").exists(), "新解包目录应有内容")

    def test_unpack_success_creates_output(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            cbz = self._make_cbz(d)
            out_root = d / "out"
            out_root.mkdir()
            got = mod.unpack_ebook(cbz, out_root)
            self.assertEqual(got, out_root / "vol_cbz")
            self.assertTrue((got / "p001.png").exists())
            self.assertTrue((got / "p002.png").exists())

    def test_dryrun_matches_real_reserved_allocation(self):
        """同名同后缀双输入（不同目录 vol.cbz + vol.cbz）：dry-run 预览与实跑一致。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            d1 = d / "a"
            d2 = d / "b"
            d1.mkdir()
            d2.mkdir()
            cbz1 = self._make_cbz(d1, "vol.cbz")
            cbz2 = self._make_cbz(d2, "vol.cbz")
            out_root = d / "out"
            out_root.mkdir()
            dry: set = set()
            targets_dry = [mod._unpack_target_dir(f, out_root, dry) for f in (cbz1, cbz2)]
            real: set = set()
            targets_real = [mod.unpack_ebook(f, out_root, reserved=real) for f in (cbz1, cbz2)]
            self.assertEqual(targets_dry, targets_real,
                             "dry-run 预览与实跑目标目录应一致")
            self.assertEqual([t.name for t in targets_real], ["vol_cbz", "vol_cbz (2)"])


class TestExtractPathEscape(unittest.TestCase):
    """OPF/HTML 资源路径越界拒绝（v3.6.4 P1 修复护栏）。"""

    PNG1X1 = bytes.fromhex(
        "89504e470d0a1a0a0000000d494844520000000100000001080600000"
        "01f15c4890000000d49444154789c626001000000ffff030000060005"
        "7fbfabd40000000049454e44ae426082")

    def test_html_src_dotdot_escape_blocked(self):
        """<img src="../outside.png"> 越界：拒绝；合法相对引用仍可解析。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            manga = d / "manga"
            manga.mkdir()
            (d / "outside.png").write_bytes(self.PNG1X1)
            (manga / "a.html").write_text(
                '<html><body><img src="../outside.png"/></body></html>',
                encoding="utf-8")
            self.assertEqual(mod.extract_images_from_html(manga / "a.html"), [],
                             "越界 img src 不得被解析")
            (manga / "in.png").write_bytes(self.PNG1X1)
            (manga / "b.html").write_text(
                '<html><body><img src="in.png"/></body></html>', encoding="utf-8")
            got = mod.extract_images_from_html(manga / "b.html")
            self.assertEqual([p.name for p in got], ["in.png"], "合法引用应可解析")

    def test_spine_href_escape_blocked(self):
        """OPF spine itemref href="../outside.xhtml"：越界 spine 不得返回图片。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            opf_dir = d / "OEBPS"
            opf_dir.mkdir()
            (d / "outside.xhtml").write_text(
                '<html><body><img src="evil.png"/></body></html>', encoding="utf-8")
            opf = opf_dir / "content.opf"
            opf.write_text(
                '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf">'
                '<manifest>'
                '<item id="p1" href="../outside.xhtml" media-type="application/xhtml+xml"/>'
                '</manifest>'
                '<spine><itemref idref="p1"/></spine></package>',
                encoding="utf-8")
            self.assertIsNone(mod.extract_images_by_spine(opf),
                              "越界 spine href 不得返回图片")

    def test_find_ncx_escape_blocked(self):
        """OPF manifest dtbncx href="../evil.ncx"：find_ncx 不得返回越界 ncx。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "book"
            opf_dir = d / "OEBPS"
            opf_dir.mkdir(parents=True)
            (Path(td) / "evil.ncx").write_text("<ncx/>", encoding="utf-8")
            opf = opf_dir / "content.opf"
            opf.write_text(
                '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf">'
                '<manifest>'
                '<item id="ncx" href="../evil.ncx" media-type="application/x-dtbncx+xml"/>'
                '</manifest></package>',
                encoding="utf-8")
            self.assertIsNone(mod.find_ncx(d), "越界 ncx href 不得被定位")

    def test_toc_href_escape_blocked(self):
        """目录条目 href="../outside.png"：_resolve_toc_href_to_image 拒绝。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            anchor = d / "OEBPS"
            anchor.mkdir()
            (d / "outside.png").write_bytes(self.PNG1X1)
            got = mod._resolve_toc_href_to_image(anchor, "../outside.png", anchor)
            self.assertIsNone(got, "越界目录 href 不得解析为图片")


class TestReviewFixes(unittest.TestCase):
    """代码评审后新增行为：超时中止、分页失败不中断、元数据同步、清理与边界。"""

    def test_reserved_windows_names_sanitized(self):
        for name in ("CON", "nul", "COM1", "LPT9", "aux.txt"):
            self.assertTrue(mod.sanitize_filename_component(name).startswith("_"), name)

    def test_exth_truncated_header_keeps_parsed_fields(self):
        import struct
        head = bytearray(61)
        head[20:24] = b"EXTH"
        head[28:32] = struct.pack(">I", 3)
        pos = 32
        for type_id, length, text in ((100, 13, b"Titus"), (503, 14, b"Title!")):
            head[pos:pos + 4] = struct.pack(">I", type_id)
            head[pos + 4:pos + 8] = struct.pack(">I", length)
            head[pos + 8:pos + 8 + len(text)] = text
            pos += length
        head[pos:pos + 2] = b"\x03\xe7"  # 第三条记录头被截断
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "t.mobi"
            p.write_bytes(head)
            meta = mod.read_exth_metadata(p)
        self.assertEqual(meta.get("author"), "Titus")
        self.assertEqual(meta.get("title"), "Title!")

    def test_comicinfo_page_refs_updated_after_format_change(self):
        with tempfile.TemporaryDirectory() as td:
            cbz = Path(td) / "vol.cbz"
            png = io.BytesIO()
            Image.new("RGB", (8, 8), "white").save(png, format="PNG")
            with zipfile.ZipFile(cbz, "w") as z:
                z.writestr("001.png", png.getvalue())
                z.writestr("ComicInfo.xml",
                           '<?xml version="1.0"?><ComicInfo><PageCount>1</PageCount>'
                           '<Pages><Page Image="001.png"/></Pages></ComicInfo>')
            edited, total = mod._rewrite_cbz_images(cbz, parse_img_edit(["format=jpeg"]))
            self.assertEqual((edited, total), (1, 1))
            with zipfile.ZipFile(cbz) as z:
                self.assertIn("001.jpg", z.namelist())
                self.assertIn(b'Image="001.jpg"', z.read("ComicInfo.xml"))

    def test_unpack_mobi_cleans_parent_temp_dir(self):
        base = Path(tempfile.mkdtemp(prefix="probe_unpack_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(base, ignore_errors=True))
        src = base / "book.mobi"
        src.write_bytes(b"fake")
        created: list[Path] = []

        def fake_extract(_path):
            td = Path(tempfile.mkdtemp(prefix="mobi_extract_", dir=str(base)))
            created.append(td)
            for sub in ("mobi7", "mobi8"):
                d = td / sub
                d.mkdir()
                (d / "001.jpg").write_bytes(b"jpg")
            return str(td), None

        original = mod.mobi
        mod.mobi = types.SimpleNamespace(extract=fake_extract)
        try:
            mod.unpack_ebook(src, base / "out", prefer="auto")
        finally:
            mod.mobi = original
        self.assertTrue(created)
        self.assertFalse(created[0].exists(), "mobi.extract 的父临时目录必须清理")
        self.assertTrue((base / "out" / "book_mobi" / "001.jpg").exists())

    def test_timeout_daemon_thread_does_not_delay_exit(self):
        code = (
            "import importlib.util,time;"
            f"spec=importlib.util.spec_from_file_location('m',{str(MAIN)!r});"
            "m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);"
            "print(m.run_with_timeout(time.sleep,1,5))"
        )
        start = time.perf_counter()
        r = subprocess.run([sys.executable, "-c", code], capture_output=True,
                           encoding="utf-8", errors="replace", env=_child_env())
        elapsed = time.perf_counter() - start
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(True, None)", r.stdout)
        self.assertLess(elapsed, 3.5, "超时后进程退出不应等待残留线程")

    def test_abort_event_blocks_late_write(self):
        import threading
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "late.txt"

            def late_write(path, abort_event=None):
                time.sleep(0.4)
                if abort_event is not None and abort_event.is_set():
                    return
                path.write_text("late")

            event = threading.Event()
            timed_out, _ = mod.run_with_timeout(late_write, 0.1,
                                                target, abort_event=event)
            self.assertTrue(timed_out)
            event.set()
            time.sleep(0.6)
            self.assertFalse(target.exists(), "中止后晚到的结果不得落盘")

    def test_pages_empty_counts_failure_for_every_cbz(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            for name in ("a.cbz", "b.cbz"):
                png = io.BytesIO()
                Image.new("RGB", (4, 4), "white").save(png, format="PNG")
                with zipfile.ZipFile(d / name, "w") as z:
                    z.writestr("001.png", png.getvalue())
            r = _run_cli(str(d), "--img-edit", "flip=both", "--pages", "name=zzz")
            output = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, output)
            self.assertIn("a.cbz", output)
            self.assertIn("b.cbz", output)

    def test_timeout_scratch_confined_and_cleaned(self):
        """超时后：工作线程内 mkdtemp 的目录必须落在 scratch 内并被主线程清理。"""
        made: list = []

        def blocking(box):
            import tempfile as _tf
            box.append(Path(_tf.mkdtemp(prefix="mobiex_probe_")))
            time.sleep(5)

        old_tempdir = mod.tempfile.tempdir
        try:
            timed_out, _ = mod.run_with_timeout(blocking, 0.2, made)
        finally:
            mod.tempfile.tempdir = old_tempdir
        self.assertTrue(timed_out)
        self.assertEqual(len(made), 1, "工作线程应已创建临时目录")
        self.assertTrue(made[0].parent.name.startswith(mod._SCRATCH_PREFIX),
                        "临时目录必须圈养在专用 scratch 下")
        self.assertFalse(made[0].exists(), "超时后主线程必须清理 scratch 全树")
        self.assertEqual(mod.tempfile.tempdir, old_tempdir, "tempdir 全局必须恢复")

    def test_normal_run_scratch_cleaned(self):
        """正常完成时 scratch 也要清理，不留空目录。"""
        made: list = []

        def quick(box):
            import tempfile as _tf
            box.append(Path(_tf.mkdtemp(prefix="mobiex_ok_")))
            return "done"

        timed_out, result = mod.run_with_timeout(quick, 5, made)
        self.assertFalse(timed_out)
        self.assertEqual(result, "done")
        self.assertFalse(made[0].exists(), "正常路径 scratch 同样应清理")

    def test_scratch_delete_fail_enqueues_for_next_start(self):
        """删除失败（文件占用）时登记队列；恢复后启动清理能删干净并清空队列。"""
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            q = Path(td) / "q.jsonl"
            scratch = Path(td) / "m2c_task_busy"
            scratch.mkdir()
            (scratch / "leftover.bin").write_bytes(b"x")
            with mock.patch.object(mod, "_cleanup_queue_path", return_value=q), \
                 mock.patch.object(mod.shutil, "rmtree", side_effect=OSError("busy")):
                mod._cleanup_task_scratch(scratch)
            self.assertTrue(q.exists(), "删除失败时应登记清理队列")
            with mock.patch.object(mod, "_cleanup_queue_path", return_value=q), \
                 mock.patch.object(mod.tempfile, "gettempdir", return_value=td):
                mod.cleanup_pending_scratch()
            self.assertFalse(scratch.exists(), "下次启动应重试删除成功")
            self.assertFalse(q.exists(), "清理成功后队列应清空")

    def test_cleanup_pending_scratch_skips_foreign_paths(self):
        """启动清理只处理本工具前缀的目录，外来路径原样保留。"""
        import json as _json
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            q = Path(td) / "q.jsonl"
            good = Path(td) / "m2c_task_good"
            good.mkdir()
            foreign = Path(td) / "mobiex_other_tool"
            foreign.mkdir()
            q.write_text("\n".join(
                _json.dumps({"path": str(p), "ts": 0}) for p in (good, foreign)
            ) + "\n", encoding="utf-8")
            with mock.patch.object(mod, "_cleanup_queue_path", return_value=q), \
                 mock.patch.object(mod.tempfile, "gettempdir", return_value=td):
                mod.cleanup_pending_scratch()
            self.assertFalse(good.exists())
            self.assertTrue(foreign.exists(), "非本工具目录不得误删")
            kept = q.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(kept), 1)
            self.assertIn("mobiex_other_tool", kept[0])



class TestHighPriorityRegressions(unittest.TestCase):
    """v3.7.x 高优先级修复回归：drop small 单次执行 / pages double / inspect 标记 /
    残留临时文件扫描 / 无电子书退出码。"""

    def test_drop_small_runs_once(self):
        """--drop small 只按完整图集中位数判定一次，不得对剩余图二次丢弃。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            # 面积 300/550/1000/1000：全集中位 775 → 阈值 387.5，仅 300 应被丢；
            # 旧实现丢完 300 后剩余中位 1000 → 阈值 500，会再误丢 550。
            ep = _make_img_epub(d, [(20, 15), (25, 22), (40, 25), (50, 20)])
            out = d / "out"
            r = _run_cli("--json", "--drop", "small", "--output-dir", str(out), str(ep))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            cbz = out / "multi.cbz"
            self.assertEqual(len(_image_names_in(cbz)), 3, "只能丢弃最小的 1 张")
            rec = _last_json(r)["files"][0]
            self.assertEqual(rec["dropped_small"], 1, "汇总应只计一次 small 丢弃")

    def test_pages_double_in_repack(self):
        """--repack + --pages double 应命中宽高比 ≥2 的跨页图（double_ratio 需透传）。"""
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            src = base / "vol_cbz"
            src.mkdir()
            (src / "a.jpg").write_bytes(_img_bytes(100, 150, "JPEG"))
            (src / "b.jpg").write_bytes(_img_bytes(300, 100, "JPEG"))
            args = types.SimpleNamespace(
                no_comicinfo=True, setinfo=None, output_dir=None, overwrite=False,
                pages_expr=parse_pages_expr(["double"]), double_page=2.0,
                img_edit_ops=None)
            self.assertEqual(mod.repack_one(src, args), "ok")
            self.assertEqual(_image_names_in(base / "vol.cbz"), ["b.jpg"],
                             "只应打包宽高比 ≥2 的跨页图")

    def test_pages_double_in_cbz_preview(self):
        """CBZ --img-edit 预览的 --pages double 也应命中（_cbz_attrs_roll 需透传 ratio）。"""
        with tempfile.TemporaryDirectory() as td:
            cbz = _make_cbz(Path(td) / "vol.cbz", {
                "a.png": _img_bytes(100, 150), "b.png": _img_bytes(300, 100)})
            n = mod._preview_img_edit_count(
                cbz, parse_pages_expr(["double"]), 2.0)
            self.assertEqual(n, 1, "跨页图应命中 1 张")

    def test_inspect_filter_marks_double_and_anom(self):
        """--inspect 的筛选回填应包含 double/overscale/anom（此前恒为 False）。"""
        with tempfile.TemporaryDirectory() as td:
            cbz = _make_cbz(Path(td) / "vol.cbz", {
                "wide.png": _img_bytes(300, 100), "tiny.png": _img_bytes(10, 10)})
            st, info = mod.inspect_ebook(
                cbz, 0, "mobi8", None, None, [[("mark", "double")]], 2.0)
            self.assertEqual(len(info["filter_hits"]), 1, "宽页应命中 double")
            st2, info2 = mod.inspect_ebook(
                cbz, 0, "mobi8", None, None, [[("mark", "anom")]], 2.0)
            self.assertEqual(len(info2["filter_hits"]), 2,
                             "overscale/缩略图都应计入 anom")

    def test_stale_tmp_scan_matches_pid_suffix(self):
        """启动扫描应命中实际命名 vol.cbz.tmp.<pid>（旧 rglob(*.cbz.tmp) 永不命中）。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d)
            out = d / "out"
            out.mkdir()
            (out / "vol.cbz.tmp.4242").write_bytes(b"x")
            r = _run_cli("--language", "en", "--output-dir", str(out), str(ep))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("leftover", (r.stdout + r.stderr).lower(),
                          "应提示残留半成品临时文件")

    def test_no_ebooks_exit_2_with_empty_json(self):
        """找不到电子书：退出码 2，且 --json 输出空的 files 数组。"""
        with tempfile.TemporaryDirectory() as td:
            r = _run_cli("--json", td)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertEqual(_last_json(r)["files"], [])


class TestMidPriorityRegressions(unittest.TestCase):
    """v3.7.x 中优先级修复回归。"""

    def test_validate_cbz_fast_skips_full_extract(self):
        """deep=False 的跳过判定不得调用 zf.testzip（避免每轮全量解压）。"""
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            cbz = _make_cbz(Path(td) / "vol.cbz", {"a.png": _img_bytes(10, 10)})
            with mock.patch.object(zipfile.ZipFile, "testzip",
                                   side_effect=AssertionError("testzip should not run")):
                ok, _ = mod.validate_cbz(cbz, deep=False)
            self.assertTrue(ok, "浅校验应直接通过")

    def test_skip_json_has_target_and_reason(self):
        """已存在跳过时 JSON 的 target/reason 不应为 null。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d)
            out = d / "out"
            self.assertEqual(_run_cli("--json", "--output-dir", str(out), str(ep)).returncode, 0)
            r = _run_cli("--json", "--output-dir", str(out), str(ep))
            rec = _last_json(r)["files"][0]
            self.assertEqual(rec["status"], "skip")
            self.assertEqual(rec["reason"], "exists")
            self.assertEqual(rec["target"], str(out / "mini.cbz"))

    def test_skip_not_counted_as_success_in_repack(self):
        """repack 已存在跳过应返回 skip，而不是计入成功。"""
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            src = base / "vol_cbz"
            src.mkdir()
            (src / "p1.jpg").write_bytes(b"fake-jpg")
            (base / "vol.cbz").write_bytes(b"OLD")
            args = types.SimpleNamespace(no_comicinfo=False, setinfo=None,
                                         output_dir=None, overwrite=False)
            self.assertEqual(mod.repack_one(src, args), "skip")

    def test_reconvert_when_only_comicinfo_missing(self):
        """旧包仅缺 ComicInfo.xml 时按当前参数重生成，不误报损坏。"""
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ep = _make_mini_epub(d)
            out = d / "out"
            out.mkdir()
            _make_cbz(out / "mini.cbz", {"img.png": _img_bytes(10, 10)})
            r = _run_cli("--language", "en", "--output-dir", str(out), str(ep))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("failed validation", (r.stdout + r.stderr).lower())
            with zipfile.ZipFile(out / "mini.cbz") as zf:
                self.assertIn("ComicInfo.xml", zf.namelist(),
                              "应重新生成并写入 ComicInfo.xml")

    def test_open_range_oob_hint(self):
        """--pages 99-* 在 2 页书上应提示开区间起点越界，而不只是'没有有效页'。"""
        with tempfile.TemporaryDirectory() as td:
            cbz = _make_cbz(Path(td) / "vol.cbz", {
                "p1.png": _img_bytes(10, 10), "p2.png": _img_bytes(10, 10)})
            r = _run_cli("--language", "en", "--unpack", "--pages", "99-*", str(cbz))
            self.assertEqual(r.returncode, 1)
            self.assertIn("beyond", (r.stdout + r.stderr).lower(),
                          "应提示开区间起点超过总页数")

    def test_list_images_all_fail_exit_1(self):
        """--list-images 全部文件解析失败时退出码应为 1。"""
        with tempfile.TemporaryDirectory() as td:
            # 合法 zip 但无图片：precheck 通过，_list_cbz 解析失败返回 None
            bad = _make_cbz(Path(td) / "bad.cbz", {"readme.txt": b"no images"})
            r = _run_cli(str(bad), "--list-images")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_rewrite_preserves_zipinfo_metadata(self):
        """透传条目应保留 date_time/external_attr，不因 writestr 丢元数据。"""
        with tempfile.TemporaryDirectory() as td:
            cbz = Path(td) / "vol.cbz"
            zi = zipfile.ZipInfo("note.txt", date_time=(2001, 2, 3, 4, 5, 6))
            zi.external_attr = 0o600 << 16
            with zipfile.ZipFile(cbz, "w") as zf:
                zf.writestr(zi, b"hello")
                zf.writestr("p.png", _img_bytes(10, 10))
            edited, total = mod._rewrite_cbz_images(cbz, parse_img_edit(["flip=x"]))
            self.assertEqual((edited, total), (1, 1))
            with zipfile.ZipFile(cbz) as zf:
                info = zf.getinfo("note.txt")
            self.assertEqual(info.date_time, (2001, 2, 3, 4, 5, 6))
            self.assertEqual(info.external_attr, 0o600 << 16)

    def test_rewrite_cleans_tmpdir_on_exception(self):
        """管线抛异常时临时目录不得泄漏（tmpdir 必须在 try 内创建/清理）。"""
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            cbz = _make_cbz(Path(td) / "vol.cbz", {"p.png": _img_bytes(10, 10)})
            before = set(Path(tempfile.gettempdir()).glob("imi_cbz_*"))
            with mock.patch.object(mod, "apply_image_pipeline",
                                   side_effect=RuntimeError("boom")):
                with self.assertRaises(RuntimeError):
                    mod._rewrite_cbz_images(cbz, parse_img_edit(["flip=x"]))
            after = set(Path(tempfile.gettempdir()).glob("imi_cbz_*"))
            self.assertEqual(after, before, "异常路径不得残留 imi_cbz_ 临时目录")

    def test_format_rename_conflict_gets_unique_name(self):
        """format 改名与同名现有条目冲突时应追加序号，zip 内不得重名。"""
        with tempfile.TemporaryDirectory() as td:
            cbz = _make_cbz(Path(td) / "vol.cbz", {
                "a.jpg": _img_bytes(10, 10, "JPEG"),
                "a.png": _img_bytes(10, 10, "PNG")})
            mod._rewrite_cbz_images(cbz, parse_img_edit(["format=png"]))
            with zipfile.ZipFile(cbz) as zf:
                names = zf.namelist()
            self.assertEqual(len(names), len(set(names)), "zip 内不得出现重名条目")
            self.assertIn("a.png", names)
            self.assertIn("a (2).png", names)

    def test_animated_gif_not_renamed_on_format(self):
        """多帧 GIF 被跳过重编码时不得改成 .png 条目（字节仍是 GIF）。"""
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            src = base / "vol_cbz"
            src.mkdir()
            frames = [Image.new("RGB", (20, 20), c) for c in ("white", "black")]
            gif = io.BytesIO()
            frames[0].save(gif, format="GIF", save_all=True, append_images=frames[1:])
            (src / "anim.gif").write_bytes(gif.getvalue())
            args = types.SimpleNamespace(
                no_comicinfo=True, setinfo=None, output_dir=None, overwrite=False,
                pages_expr=None, double_page=None,
                img_edit_ops=parse_img_edit(["format=png"]))
            self.assertEqual(mod.repack_one(src, args), "ok")
            with zipfile.ZipFile(base / "vol.cbz") as zf:
                names = zf.namelist()
                self.assertIn("anim.gif", names, "跳过的动图应保留原后缀")
                self.assertTrue(zf.read("anim.gif").startswith(b"GIF8"))

    def test_list_ebook_cover_href_inside_guard(self):
        """--list-images 的 OPF guide 封面必须做解包目录越界校验。"""
        src = inspect.getsource(mod._list_ebook)
        self.assertIn("_path_inside(opf_path.parent", src)
        self.assertIn("_path_inside(base_dir", src)

    def test_require_mobi_keeps_explicit_language(self):
        """缺 mobi 依赖时不得用 set_language('auto') 覆盖用户显式语种。"""
        src = inspect.getsource(mod._require_mobi)
        self.assertNotIn("\n        set_language(", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
