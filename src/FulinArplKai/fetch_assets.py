"""下载 FulinArplKai 构建所需的外部字体资源并解压。

用法：
    # 默认：读 src/FulinArplKai/fonts-cns11643-links.txt，下载 Fonts_Kai.zip 和解压 UKai
    python src/FulinArplKai/fetch_assets.py

    # 指定输出目录
    python src/FulinArplKai/fetch_assets.py --dest tmp/cns11643/extract

    # 只下载指定文件名（白名单）
    python src/FulinArplKai/fetch_assets.py --only Fonts_Kai.zip
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path
from urllib.request import urlopen


REPO_ROOT = Path(__file__).resolve().parents[2]
LINKS_FILE = Path(__file__).resolve().parent / "fonts-cns11643-links.txt"
DEFAULT_DEST = REPO_ROOT / "tmp" / "cns11643" / "extract"
DEFAULT_UKAI_ZIP = REPO_ROOT / "external" / "CJKUnifontsArphic" / "fonts-arphic-ukai.zip"


def download(url: str, dest: Path, timeout: int = 60) -> None:
    """下载文件到 dest，失败即报错。"""
    import shutil

    dest.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(url, timeout=timeout) as resp:
        with open(dest, "wb") as f:
            shutil.copyfileobj(resp, f)
    size = dest.stat().st_size
    if size == 0:
        raise RuntimeError(f"下载到 0 字节：{url} → {dest}")
    print(f"  ✓ 下载 {dest.name}: {size:,} bytes")


def unzip(zip_path: Path, dest: Path) -> list[Path]:
    """解压 zip 到 dest，返回解压后的文件列表。只解压顶层文件，不保留目录结构。"""
    dest.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            # 只解压顶层文件名（去掉路径前缀）
            top_name = Path(info.filename).name
            target = dest / top_name
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as dst:
                dst.write(src.read())
            extracted.append(target)
    return extracted


def fetch_tw_kai(only: set[str] | None, dest: Path) -> None:
    """从 links 文件解析 URL，下载并解压 TW-Kai 系列字体。"""
    from FulinArplKai.links import parse_links_file

    links = parse_links_file(LINKS_FILE)

    for link in links:
        if only is not None and link.filename not in only:
            print(f"  ⏭ skip {link.filename}（未命中 --only 白名单）")
            continue

        zip_path = dest.parent / link.filename
        print(f"→ 下载 {link.filename}（tag={link.tag}）")
        download(link.full_url, zip_path)

        # 校验 zip 能打开
        with zipfile.ZipFile(zip_path) as zf:
            test_names = zf.namelist()[:5]
            if not test_names:
                raise RuntimeError(f"{zip_path} 是空 zip")
            print(f"    zip 内含 {len(zf.namelist())} 个文件")

        # 解压
        print(f"  → 解压到 {dest}")
        extracted = unzip(zip_path, dest)
        names = {p.name for p in extracted}
        print(f"  ✓ 解压 {len(extracted)} 个文件：{sorted(names)}")


def fetch_ukai(dest: Path, ukai_zip: Path = DEFAULT_UKAI_ZIP) -> None:
    """从 external/CJKUnifontsArphic/fonts-arphic-ukai.zip 解压 ukai.ttc。"""
    if not ukai_zip.is_file():
        raise FileNotFoundError(f"UKai 压缩包不存在：{ukai_zip}")

    print(f"→ 解压 UKai：{ukai_zip}")
    extracted = unzip(ukai_zip, dest)
    names = {p.name for p in extracted}
    print(f"  ✓ 解压 {len(extracted)} 个文件：{sorted(names)}")

    # 断言关键文件存在
    if "ukai.ttc" not in names:
        raise RuntimeError(f"UKai zip 解压后缺少 ukai.ttc，实际得到：{names}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST,
                        help=f"解压输出目录（默认 {DEFAULT_DEST}）")
    parser.add_argument("--ukai-zip", type=Path, default=DEFAULT_UKAI_ZIP,
                        help=f"UKai zip 路径（默认 {DEFAULT_UKAI_ZIP}）")
    parser.add_argument("--only", default=None,
                        help="逗号分隔的文件名白名单，只下载命中的；不指定则下载全部")
    parser.add_argument("--skip-ukai", action="store_true",
                        help="跳过 UKai 解压（已存在时）")
    parser.add_argument("--skip-twkai", action="store_true",
                        help="跳过 TW-Kai 下载（已存在时）")
    args = parser.parse_args()

    only_set = set(args.only.split(",")) if args.only else None

    print(f"输出目录：{args.dest}")
    print(f"links 文件：{LINKS_FILE}")
    if only_set:
        print(f"白名单：{sorted(only_set)}")

    args.dest.mkdir(parents=True, exist_ok=True)

    if not args.skip_twkai:
        fetch_tw_kai(only_set, args.dest)
    else:
        print("⏭ 跳过 TW-Kai 下载")

    if not args.skip_ukai:
        fetch_ukai(args.dest, args.ukai_zip)
    else:
        print("⏭ 跳过 UKai 解压")

    # 最终断言
    twkai = args.dest / "TW-Kai.ttf"
    ukai = args.dest / "ukai.ttc"
    missing: list[str] = []
    if not twkai.is_file():
        missing.append(str(twkai))
    if not ukai.is_file():
        missing.append(str(ukai))
    if missing:
        print("❌ 缺少关键文件：", file=sys.stderr)
        for m in missing:
            print(f"   {m}", file=sys.stderr)
        return 1

    print(f"✅ 输入就绪：TW-Kai={twkai.stat().st_size:,} B, ukai.ttc={ukai.stat().st_size:,} B")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
