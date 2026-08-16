#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""! @file today_hit_email.py
@brief 今日哈工大邮件内容生成脚本。
"""

import argparse
import json
from typing import Dict, List, Optional, Tuple

import today_hit_fetch


def build_subject(payload: Dict) -> str:
    """! @brief 根据抓取结果构造邮件主题。
    @param payload 抓取结果载荷。
    @return 邮件主题文本。
    """
    #! @brief 结果窗口信息字典。
    window_object = payload["window"]
    return f'今日哈工大汇总（{window_object["start"]}至{window_object["end"]}，北京时间）'


def build_body_lines(payload: Dict) -> List[str]:
    """! @brief 根据抓取结果构造极简邮件正文行列表。
    @param payload 抓取结果载荷。
    @return 邮件正文行列表。
    """
    #! @brief 抓取结果条目列表。
    items = payload.get("items", [])
    if not items:
        return ["无"]

    #! @brief 邮件正文逐行缓存。
    body_lines = []
    for item in items:
        body_lines.append(str(item.get("title", "")).strip())
        body_lines.append(str(item.get("url", "")).strip())
        body_lines.append("")
    while body_lines and body_lines[-1] == "":
        body_lines.pop()
    return body_lines


def build_email_payload(command_name: str, start_text: str, end_text: str, limit_count: Optional[int]) -> Dict:
    """! @brief 生成结构化邮件载荷。
    @param command_name 抓取子命令占位参数；当前统一走聚合列表抓取。
    @param start_text 开始时间文本。
    @param end_text 结束时间文本。
    @param limit_count 条数限制。
    @return 包含主题与正文的邮件载荷。
    """
    #! @brief 北京时间开始时间对象。
    start_time = today_hit_fetch.parse_beijing_datetime(start_text)
    #! @brief 北京时间结束时间对象。
    end_time = today_hit_fetch.parse_beijing_datetime(end_text)
    #! @brief 抓取结果载荷。
    digest_payload = today_hit_fetch.build_output_payload(start_time, end_time, limit_count)
    #! @brief 生成后的正文行列表。
    body_lines = build_body_lines(digest_payload)
    return {
        "subject": build_subject(digest_payload),
        "body": "\n".join(body_lines),
        "count": digest_payload["count"],
    }


def normalize_email_payload(raw_payload: Dict) -> Dict:
    """! @brief 将邮件载荷收口为自动化固定输出契约。
    @param raw_payload 原始邮件载荷。
    @return 仅包含 subject/body/count 的规范化载荷。
    """
    #! @brief 规范化后的邮件主题。
    subject_text = str(raw_payload.get("subject", "")).strip()
    #! @brief 规范化后的邮件正文。
    body_text = str(raw_payload.get("body", "")).strip()
    #! @brief 规范化后的结果条数。
    count_value = int(raw_payload.get("count", 0))
    if count_value <= 0:
        count_value = 0
        body_text = "无"
    return {
        "subject": subject_text,
        "body": body_text,
        "count": count_value,
    }


def resolve_window_text(start_text: Optional[str], end_text: Optional[str]) -> Tuple[str, str]:
    """! @brief 解析邮件窗口文本；未显式传参时回退到默认 15:00 窗口。
    @param start_text 用户传入的开始时间文本。
    @param end_text 用户传入的结束时间文本。
    @return (开始时间文本, 结束时间文本)。
    """
    if start_text and end_text:
        return start_text, end_text
    #! @brief 默认窗口的开始时间对象。
    default_start_time, default_end_time = today_hit_fetch.compute_default_window()
    return (
        default_start_time.strftime("%Y-%m-%d %H:%M"),
        default_end_time.strftime("%Y-%m-%d %H:%M"),
    )


def parse_arguments() -> argparse.Namespace:
    """! @brief 解析命令行参数。
    @return argparse 参数对象。
    """
    #! @brief 命令行解析器对象。
    parser_object = argparse.ArgumentParser(description="今日哈工大邮件内容生成脚本")
    parser_object.add_argument("--start", type=str, help="北京时间开始时间，格式：YYYY-MM-DD HH:MM")
    parser_object.add_argument("--end", type=str, help="北京时间结束时间，格式：YYYY-MM-DD HH:MM")
    parser_object.add_argument("--limit", type=int, help="最多输出多少条")
    parser_object.add_argument("--json", action="store_true", help="输出 JSON")
    return parser_object.parse_args()


def main() -> None:
    """! @brief 脚本主入口。
    @return 无返回值。
    """
    #! @brief 解析后的命令行参数对象。
    args = parse_arguments()
    #! @brief 实际使用的开始时间文本。
    resolved_start_text, resolved_end_text = resolve_window_text(args.start, args.end)
    #! @brief 原始邮件结构化载荷。
    raw_email_payload = build_email_payload("notices", resolved_start_text, resolved_end_text, args.limit)
    #! @brief 最终固定输出契约载荷。
    email_payload = normalize_email_payload(raw_email_payload)
    print(json.dumps(email_payload, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
