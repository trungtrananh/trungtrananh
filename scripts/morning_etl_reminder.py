#!/usr/bin/env python3
"""
Trợ lý nhắc việc buổi sáng — nhắc chạy ETL dữ liệu hàng ngày.

Chạy một lần:  python scripts/morning_etl_reminder.py
Thông báo desktop:  python scripts/morning_etl_reminder.py --notify
Lên lịch (cron): xem --cron-hint
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


def _config_paths() -> list[Path]:
    base = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
    return [
        Path(__file__).resolve().parent.parent / "config" / "reminder_config.json",
        Path(base) / "etl-morning-reminder" / "reminder_config.json",
    ]


def load_config() -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "ten_hien_thi": "bạn",
        "gio_chao": 6,
        "gio_ket_thuc": 11,
        "tieu_de_thong_bao": "Nhắc ETL buổi sáng",
        "cac_buoc_etl": [
            "Kiểm tra log pipeline đêm qua.",
            "Chạy job ETL theo quy trình.",
            "Đối chiếu dữ liệu sau load.",
        ],
        "lenh_etl_goi_y": "",
    }
    for path in _config_paths():
        if path.is_file():
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            defaults.update(data)
            break
    return defaults


def _is_morning_window(cfg: dict[str, Any]) -> bool:
    now = datetime.now()
    h = now.hour
    start = int(cfg.get("gio_chao", 6))
    end = int(cfg.get("gio_ket_thuc", 11))
    if start <= end:
        return start <= h < end
    return h >= start or h < end


def format_reminder(cfg: dict[str, Any]) -> str:
    now = datetime.now()
    name = cfg.get("ten_hien_thi", "bạn")
    steps = cfg.get("cac_buoc_etl") or []
    hint = (cfg.get("lenh_etl_goi_y") or "").strip()

    weekday_vi = [
        "Thứ Hai",
        "Thứ Ba",
        "Thứ Tư",
        "Thứ Năm",
        "Thứ Sáu",
        "Thứ Bảy",
        "Chủ Nhật",
    ]
    wd = weekday_vi[now.weekday()]
    date_s = now.strftime("%d/%m/%Y")

    lines = [
        "",
        "  ────────────────────────────────────────────",
        f"  Chào buổi sáng, {name}!",
        f"  {wd}, ngày {date_s}",
        "  ────────────────────────────────────────────",
        "",
        "  Việc ETL hôm nay:",
        "",
    ]
    for i, step in enumerate(steps, 1):
        lines.append(f"     {i}. {step}")
    lines.append("")
    if hint:
        lines.append(f"  Gợi ý lệnh: {hint}")
        lines.append("")
    if not _is_morning_window(cfg):
        lines.append(
            "  (Ngoài khung giờ sáng đã cấu hình — vẫn hiển thị checklist đầy đủ.)"
        )
        lines.append("")
    lines.append("  Chúc bạn một ngày làm việc suôn sẻ.")
    lines.append("")
    return "\n".join(lines)


def try_notify(cfg: dict[str, Any], body: str) -> bool:
    title = cfg.get("tieu_de_thong_bao", "ETL")
    if not shutil.which("notify-send"):
        return False
    summary = title[:80]
    # notify-send: escape single quotes in body for shell — use list form via subprocess
    try:
        subprocess.run(
            ["notify-send", summary, body[:400]],
            check=False,
            capture_output=True,
            timeout=10,
        )
        return True
    except (OSError, subprocess.TimeoutExpired):
        return False


def print_cron_hint(script_path: Path) -> None:
    py = shutil.which("python3") or "python3"
    sp = script_path.resolve()
    print(
        f"\nGợi ý cron (mỗi ngày 7:30 sáng):\n"
        f'  30 7 * * * cd "{sp.parent.parent}" && {py} "{sp}" --notify\n'
        f"\nThêm bằng: crontab -e\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Nhắc việc ETL buổi sáng (tiếng Việt)."
    )
    parser.add_argument(
        "--notify",
        action="store_true",
        help="Gửi thông báo desktop (cần notify-send, thường có trên Linux).",
    )
    parser.add_argument(
        "--cron-hint",
        action="store_true",
        help="In gợi ý dòng cron để lên lịch hàng ngày.",
    )
    parser.add_argument(
        "--quiet-greeting",
        action="store_true",
        help="Chỉ in checklist ngắn (cho notify body).",
    )
    args = parser.parse_args()

    cfg = load_config()
    text = format_reminder(cfg)

    if args.quiet_greeting:
        steps = cfg.get("cac_buoc_etl") or []
        text = "ETL: " + "; ".join(steps[:3])
        if len(steps) > 3:
            text += "…"

    if not args.quiet_greeting:
        sys.stdout.write(text)

    if args.notify:
        ok = try_notify(cfg, text.replace("\n", " ").strip()[:500])
        if ok:
            sys.stderr.write("Đã gửi notify-send.\n")
        else:
            sys.stderr.write(
                "Không gửi được thông báo (thiếu notify-send hoặc lỗi).\n"
            )

    if args.cron_hint:
        print_cron_hint(Path(__file__))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
