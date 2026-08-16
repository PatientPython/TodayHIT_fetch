#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""! @file today_hit_fetch.py
@brief 今日哈工大三栏目极简抓取脚本。
"""

import argparse
import datetime
import html
import json
import pathlib
import re
import subprocess
import urllib.parse
import urllib.request
from typing import Dict, List, Optional, Tuple


#! @brief 北京时间时区对象。
BEIJING_TZ = datetime.timezone(datetime.timedelta(hours=8))
#! @brief 抓取请求头，避免被站点按默认脚本 UA 限制。
REQUEST_HEADERS = {"User-Agent": "Mozilla/5.0"}
#! @brief 列表页抓取总超时时间，单位秒。
LIST_PAGE_TIMEOUT_SECONDS = 8
#! @brief 抓取结果缓存版本号；当结构变化时递增以失效旧缓存。
PAYLOAD_CACHE_VERSION = 5
#! @brief 栏目列表项提取正则。
LIST_ITEM_RE = re.compile(
    r"<li>\s*<div class=\"pull-right\">[\s\S]*?<span class=\"date\">(.*?)</span>[\s\S]*?"
    r"<span class=\"title top\">[\s\S]*?<a href=\"((?:https?://today\.hit\.edu\.cn)?/article/\d{4}/\d{2}/\d{2}/\d+)\"[^>]*>(.*?)</a>",
    re.I | re.S,
)
#! @brief HTML 标签清理正则。
TAG_RE = re.compile(r"<[^>]+>")
#! @brief 连续空白压缩正则。
SPACE_RE = re.compile(r"[\u00a0\s]+")
#! @brief 抓取结果缓存目录路径。
PAYLOAD_CACHE_DIR = pathlib.Path(__file__).resolve().parent / ".cache"


#! @brief 今日哈工大列表页基础地址。
TODAY_HIT_BASE_URL = "http://today.hit.edu.cn"
#! @brief HITUC 列表页基础地址。
HITUC_BASE_URL = "https://hituc.hit.edu.cn"
#! @brief HITUC 通知列表项提取正则。
HITUC_LIST_ITEM_RE = re.compile(
    r'<li class="news[^"]*?clearfix">[\s\S]*?<a href="([^"]+)"[^>]*>[\s\S]*?'
    r'<div class="news_meta">(.*?)</div>[\s\S]*?<div class="news_title">(.*?)</div>',
    re.I | re.S,
)


"""! @brief 四个目标栏目定义列表。"""
SOURCES = [
    {
        "name": "公告公示",
        "command": "notices",
        "url": "http://today.hit.edu.cn/category/10",
        "max_pages": 8,
        "site": "today-hit",
    },
    {
        "name": "新闻快讯",
        "command": "news",
        "url": "http://today.hit.edu.cn/category/11",
        "max_pages": 8,
        "site": "today-hit",
    },
    {
        "name": "创新创业",
        "command": "innovation",
        "url": "http://today.hit.edu.cn/taxonomy/term/10/34333",
        "max_pages": 8,
        "site": "today-hit",
    },
    {
        "name": "HIT本科生院通知公告",
        "command": "hituc-notices",
        "url": "https://hituc.hit.edu.cn/17860/list.htm",
        "max_pages": 8,
        "site": "hituc",
    },
]


def fetch_url_via_urllib(url: str, timeout_seconds: int) -> str:
    """! @brief 使用 urllib 抓取页面 HTML。
    @param url 目标页面 URL。
    @param timeout_seconds 请求超时时间，单位秒。
    @return 页面 HTML 文本。
    """
    #! @brief 当前请求对象。
    request_object = urllib.request.Request(url, headers=REQUEST_HEADERS)
    with urllib.request.urlopen(request_object, timeout=timeout_seconds) as response_object:
        return response_object.read().decode("utf-8", "ignore")


def fetch_url(url: str, timeout_seconds: int = LIST_PAGE_TIMEOUT_SECONDS) -> str:
    """! @brief 使用 curl 优先、urllib 回退抓取页面 HTML。
    @param url 目标页面 URL。
    @param timeout_seconds 请求总超时时间，单位秒。
    @return 页面 HTML 文本。
    """
    #! @brief curl 命令参数列表。
    command_parts = [
        "curl",
        "-fsSL",
        "--compressed",
        "--max-time",
        str(timeout_seconds),
        "-A",
        REQUEST_HEADERS["User-Agent"],
        url,
    ]
    try:
        #! @brief curl 子进程执行结果对象。
        completed_process = subprocess.run(
            command_parts,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if completed_process.returncode == 0 and completed_process.stdout:
            return completed_process.stdout
    except FileNotFoundError:
        pass
    return fetch_url_via_urllib(url, timeout_seconds)


def parse_beijing_datetime(text: str) -> datetime.datetime:
    """! @brief 将北京时间字符串解析为带时区的时间对象。
    @param text 时间字符串，格式：YYYY-MM-DD HH:MM。
    @return 带北京时间时区的 datetime 对象。
    """
    return datetime.datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=BEIJING_TZ)


def compute_default_window(now_beijing: Optional[datetime.datetime] = None) -> Tuple[datetime.datetime, datetime.datetime]:
    """! @brief 计算默认的 15:00 日切抓取窗口。
    @param now_beijing 当前北京时间；为空时自动取当前时间。
    @return (开始时间, 结束时间) 二元组。
    """
    #! @brief 当前北京时间。
    current_time = now_beijing or datetime.datetime.now(BEIJING_TZ)
    #! @brief 当天 15:00 的时间锚点。
    today_anchor = current_time.replace(hour=15, minute=0, second=0, microsecond=0)
    #! @brief 最近一个完整窗口的结束时间。
    end_time = today_anchor if current_time >= today_anchor else today_anchor - datetime.timedelta(days=1)
    #! @brief 最近一个完整窗口的开始时间。
    start_time = end_time - datetime.timedelta(days=1)
    return start_time, end_time


def clean_text(raw_text: str) -> str:
    """! @brief 清洗 HTML 片段为单行普通文本。
    @param raw_text 原始 HTML 片段。
    @return 清洗后的文本。
    """
    #! @brief 去除 HTML 标签后的文本。
    stripped_text = TAG_RE.sub(" ", raw_text)
    #! @brief HTML 实体解码后的文本。
    unescaped_text = html.unescape(stripped_text)
    return SPACE_RE.sub(" ", unescaped_text).strip()


def normalize_url(url_text: str) -> str:
    """! @brief 归一化链接文本，便于跨来源按同链接去重。
    @param url_text 原始链接文本。
    @return 归一化后的链接字符串。
    """
    #! @brief 去掉首尾空白后的链接文本。
    stripped_url = str(url_text).strip()
    return stripped_url[:-1] if stripped_url.endswith("/") else stripped_url


def format_beijing_datetime(time_object: datetime.datetime) -> str:
    """! @brief 将北京时间对象格式化为标准时间文本。
    @param time_object 带北京时间时区的 datetime 对象。
    @return 标准化后的时间字符串。
    """
    return time_object.astimezone(BEIJING_TZ).strftime("%Y-%m-%d %H:%M")


def build_range_end(day_start_time: datetime.datetime) -> datetime.datetime:
    """! @brief 计算某一天结束时刻的闭区间右端点。
    @param day_start_time 当天 00:00 的时间对象。
    @return 当天 23:59:59.999999 的时间对象。
    """
    return day_start_time + datetime.timedelta(days=1) - datetime.timedelta(microseconds=1)


def infer_list_time_range(date_text: str, reference_time: datetime.datetime) -> Optional[Tuple[datetime.datetime, datetime.datetime]]:
    """! @brief 将列表页时间文本转换为可能的发布时间范围。
    @param date_text 列表页展示的时间文本。
    @param reference_time 当前参考北京时间。
    @return (最早可能发布时间, 最晚可能发布时间)；无法解析时返回空。
    """
    #! @brief 清洗后的列表时间文本。
    normalized_text = clean_text(date_text)
    if not normalized_text:
        return None
    if normalized_text == "刚刚":
        return reference_time - datetime.timedelta(minutes=1), reference_time

    #! @brief “x分钟前”正则匹配结果。
    minute_match = re.fullmatch(r"(\d+)分钟前", normalized_text)
    if minute_match:
        #! @brief 分钟级相对时间数值。
        minute_count = int(minute_match.group(1))
        #! @brief 最晚可能发布时间。
        latest_time = reference_time - datetime.timedelta(minutes=minute_count)
        return latest_time - datetime.timedelta(minutes=1), latest_time

    #! @brief “x小时前”正则匹配结果。
    hour_match = re.fullmatch(r"(\d+)小时前", normalized_text)
    if hour_match:
        #! @brief 小时级相对时间数值。
        hour_count = int(hour_match.group(1))
        #! @brief 最晚可能发布时间。
        latest_time = reference_time - datetime.timedelta(hours=hour_count)
        return latest_time - datetime.timedelta(hours=1), latest_time

    #! @brief “x天前”正则匹配结果。
    day_match = re.fullmatch(r"(\d+)天前", normalized_text)
    if day_match:
        #! @brief 天级相对时间数值。
        day_count = int(day_match.group(1))
        #! @brief 最晚可能发布时间。
        latest_time = reference_time - datetime.timedelta(days=day_count)
        return latest_time - datetime.timedelta(days=1), latest_time

    #! @brief “MM月DD日”正则匹配结果。
    month_day_match = re.fullmatch(r"(\d{1,2})月(\d{1,2})日", normalized_text)
    if month_day_match:
        #! @brief 月份数值。
        month_value = int(month_day_match.group(1))
        #! @brief 日期数值。
        day_value = int(month_day_match.group(2))
        #! @brief 先按当前年份构造日期对象。
        day_start_time = datetime.datetime(reference_time.year, month_value, day_value, tzinfo=BEIJING_TZ)
        if day_start_time > reference_time:
            day_start_time = day_start_time.replace(year=reference_time.year - 1)
        return day_start_time, build_range_end(day_start_time)

    #! @brief “YYYY-MM-DD”正则匹配结果。
    date_match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", normalized_text)
    if date_match:
        #! @brief 日期起始时间对象。
        day_start_time = datetime.datetime(
            int(date_match.group(1)),
            int(date_match.group(2)),
            int(date_match.group(3)),
            tzinfo=BEIJING_TZ,
        )
        return day_start_time, build_range_end(day_start_time)
    return None


def build_source_page_url(source_item: Dict, page_index: int) -> str:
    """! @brief 为不同站点生成分页 URL。
    @param source_item 栏目配置字典。
    @param page_index 页码索引，从 0 开始。
    @return 对应页的完整 URL。
    """
    if page_index == 0:
        return str(source_item["url"])
    if str(source_item["site"]) == "hituc":
        return urllib.parse.urljoin(HITUC_BASE_URL, f"/17860/list{page_index + 1}.htm")
    return f'{source_item["url"]}?page={page_index}'


def extract_source_items(page_html: str, site_name: str) -> List[Dict]:
    """! @brief 按站点类型从列表页提取条目。
    @param page_html 列表页 HTML 文本。
    @param site_name 站点类型名。
    @return 条目列表。
    """
    return extract_hituc_items(page_html) if site_name == "hituc" else extract_notice_items(page_html)


def try_build_result_item(
    source_item: Dict,
    notice_item: Dict,
    start_time: datetime.datetime,
    end_time: datetime.datetime,
    reference_time: datetime.datetime,
) -> Optional[Dict]:
    """! @brief 将原始列表条目转换为窗口内结果条目。
    @param source_item 栏目配置字典。
    @param notice_item 原始列表条目字典。
    @param start_time 时间窗口开始时间。
    @param end_time 时间窗口结束时间。
    @param reference_time 当前参考北京时间。
    @return 命中窗口时返回结果条目，否则返回空。
    """
    #! @brief 当前站点类型名。
    site_name = str(source_item["site"])
    #! @brief 当前条目展示时间文本。
    date_text = str(notice_item["listDateText"])
    if site_name == "hituc":
        try:
            #! @brief HITUC 列表日期对象。
            day_time = datetime.datetime.strptime(date_text, "%Y-%m-%d").replace(tzinfo=BEIJING_TZ)
        except ValueError:
            return None
        #! @brief 窗口起始日期对象。
        start_day = start_time.astimezone(BEIJING_TZ).date()
        #! @brief 窗口结束日期对象。
        end_day = end_time.astimezone(BEIJING_TZ).date()
        #! @brief 当前条目日期对象。
        item_day = day_time.date()
        if not (start_day <= item_day <= end_day):
            return None
        #! @brief 用于排序的稳定时间对象；HITUC 只有日期，没有更细时间。
        sort_time = day_time.replace(hour=12, minute=0, second=0, microsecond=0)
    else:
        #! @brief 列表页时间文本推断出的发布时间范围。
        time_range = infer_list_time_range(date_text, reference_time)
        if time_range is None:
            return None
        #! @brief 可能发布时间范围左右端点。
        earliest_time, latest_time = time_range
        if latest_time < start_time or earliest_time > end_time:
            return None
        if earliest_time < start_time or latest_time > end_time:
            return None
        sort_time = latest_time
    return {
        "source": str(source_item["name"]),
        "publishedAt": format_beijing_datetime(sort_time),
        "title": str(notice_item["title"]),
        "url": normalize_url(str(notice_item["url"])),
        "sortTimestamp": int(sort_time.timestamp()),
    }


def extract_notice_items(page_html: str) -> List[Dict]:
    """! @brief 从栏目页提取条目。
    @param page_html 栏目页 HTML 文本。
    @return 条目列表。
    """
    #! @brief 列表页正则匹配结果。
    list_matches = LIST_ITEM_RE.findall(page_html)
    #! @brief 去重后的条目映射。
    notice_map = {}
    for date_text, href_text, title_html in list_matches:
        #! @brief 标准化后的完整文章 URL。
        article_url = href_text if href_text.startswith("http") else urllib.parse.urljoin(TODAY_HIT_BASE_URL, href_text)
        #! @brief 文章标题文本。
        article_title = clean_text(title_html)
        article_url = normalize_url(article_url)
        if article_url in notice_map:
            continue
        notice_map[article_url] = {
            "title": article_title,
            "url": article_url,
            "listDateText": clean_text(date_text),
        }
    return list(notice_map.values())


def extract_hituc_items(page_html: str) -> List[Dict]:
    """! @brief 从 HITUC 列表页提取条目。
    @param page_html 列表页 HTML 文本。
    @return 条目列表。
    """
    #! @brief HITUC 列表正则匹配结果。
    list_matches = HITUC_LIST_ITEM_RE.findall(page_html)
    #! @brief 去重后的条目映射。
    notice_map = {}
    for href_text, date_text, title_html in list_matches:
        #! @brief 标准化后的完整文章 URL。
        article_url = href_text if href_text.startswith("http") else urllib.parse.urljoin(HITUC_BASE_URL, href_text)
        #! @brief 归一化后的文章 URL。
        normalized_url = normalize_url(article_url)
        #! @brief 条目标题文本。
        article_title = clean_text(title_html)
        if normalized_url in notice_map:
            continue
        notice_map[normalized_url] = {
            "title": article_title,
            "url": normalized_url,
            "listDateText": clean_text(date_text),
        }
    return list(notice_map.values())


def build_cache_path(start_time: datetime.datetime, end_time: datetime.datetime) -> pathlib.Path:
    """! @brief 生成当前窗口对应的缓存文件路径。
    @param start_time 时间窗口开始时间。
    @param end_time 时间窗口结束时间。
    @return 缓存文件绝对路径。
    """
    #! @brief 当前窗口对应的缓存文件名。
    cache_file_name = (
        f'digest-'
        f'{start_time.strftime("%Y-%m-%d_%H-%M")}-'
        f'{end_time.strftime("%Y-%m-%d_%H-%M")}.json'
    )
    return PAYLOAD_CACHE_DIR / cache_file_name


def load_cached_payload(start_time: datetime.datetime, end_time: datetime.datetime) -> Optional[Dict]:
    """! @brief 读取当前窗口的本地缓存结果。
    @param start_time 时间窗口开始时间。
    @param end_time 时间窗口结束时间。
    @return 命中缓存时返回结构化载荷，否则返回空。
    """
    #! @brief 当前窗口对应的缓存文件路径。
    cache_path = build_cache_path(start_time, end_time)
    if not cache_path.exists():
        return None
    try:
        #! @brief 缓存文件反序列化后的结果对象。
        cached_payload = json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if cached_payload.get("cacheVersion") != PAYLOAD_CACHE_VERSION:
        return None
    return cached_payload


def save_cached_payload(payload: Dict) -> None:
    """! @brief 将完整抓取结果写入本地缓存。
    @param payload 待缓存的完整载荷。
    @return 无返回值。
    """
    PAYLOAD_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    #! @brief 当前载荷对应的缓存文件路径。
    cache_path = build_cache_path(
        parse_beijing_datetime(str(payload["window"]["start"])),
        parse_beijing_datetime(str(payload["window"]["end"])),
    )
    cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def collect_notice_candidates(start_time: datetime.datetime, end_time: datetime.datetime) -> List[Dict]:
    """! @brief 从三个栏目页收集窗口内候选条目。
    @param start_time 时间窗口开始时间。
    @param end_time 时间窗口结束时间。
    @return 候选条目列表。
    """
    #! @brief 当前参考北京时间，用于解释“xx小时前/xx天前”等列表时间。
    reference_time = datetime.datetime.now(BEIJING_TZ)
    #! @brief 窗口内候选条目列表。
    result_items = []
    #! @brief 已加入结果的链接集合，用于跨页去重。
    seen_urls = set()
    for source_item in SOURCES:
        #! @brief 当前栏目的连续旧页计数；当连续两页都落在窗口前时提前停止。
        consecutive_old_pages = 0
        for page_index in range(int(source_item["max_pages"])):
            #! @brief 当前栏目页 URL。
            page_url = build_source_page_url(source_item, page_index)
            #! @brief 当前栏目页 HTML 文本。
            page_html = fetch_url(page_url)
            #! @brief 当前页面解析出的条目列表。
            notice_items = extract_source_items(page_html, str(source_item["site"]))
            if not notice_items:
                break

            #! @brief 当前页是否仍然包含未早于窗口起点的条目。
            page_has_recent_item = False
            for notice_item in notice_items:
                #! @brief 当前条目转成窗口内结果的尝试结果。
                result_item = try_build_result_item(source_item, notice_item, start_time, end_time, reference_time)
                #! @brief 当前页条目时间文本。
                date_text = str(notice_item["listDateText"])
                if str(source_item["site"]) == "hituc":
                    try:
                        #! @brief HITUC 条目日期对象。
                        item_day = datetime.datetime.strptime(date_text, "%Y-%m-%d").date()
                    except ValueError:
                        item_day = None
                    if item_day is not None and item_day >= start_time.astimezone(BEIJING_TZ).date():
                        page_has_recent_item = True
                else:
                    #! @brief today-hit 列表条目的时间范围。
                    time_range = infer_list_time_range(date_text, reference_time)
                    if time_range is not None and time_range[1] >= start_time:
                        page_has_recent_item = True
                if result_item is None:
                    continue
                if str(result_item["url"]) in seen_urls:
                    continue
                seen_urls.add(str(result_item["url"]))
                result_items.append(result_item)

            if page_has_recent_item:
                consecutive_old_pages = 0
            else:
                consecutive_old_pages += 1
            if consecutive_old_pages >= 2:
                break
    return result_items


def build_output_payload(start_time: datetime.datetime, end_time: datetime.datetime, limit_count: Optional[int]) -> Dict:
    """! @brief 生成最终输出载荷。
    @param start_time 时间窗口开始时间。
    @param end_time 时间窗口结束时间。
    @param limit_count 结果条数上限。
    @return 最终 JSON 载荷。
    """
    #! @brief 命中的完整窗口缓存。
    cached_payload = load_cached_payload(start_time, end_time)
    #! @brief 全量通知条目列表。
    all_items = list(cached_payload["items"]) if cached_payload is not None else collect_notice_candidates(start_time, end_time)
    #! @brief 按当天发布时间从早到晚排序后的条目列表。
    sorted_items = sorted(all_items, key=lambda item: (int(item["sortTimestamp"]), str(item["title"])))
    if cached_payload is None:
        save_cached_payload({
            "cacheVersion": PAYLOAD_CACHE_VERSION,
            "command": "digest",
            "window": {
                "start": start_time.strftime("%Y-%m-%d %H:%M"),
                "end": end_time.strftime("%Y-%m-%d %H:%M"),
                "timezone": "Asia/Shanghai",
            },
            "count": len(sorted_items),
            "items": sorted_items,
        })
    #! @brief 按条数限制截断后的结果列表。
    final_items = sorted_items[:limit_count] if limit_count is not None else sorted_items
    return {
        "cacheVersion": PAYLOAD_CACHE_VERSION,
        "command": "digest",
        "window": {
            "start": start_time.strftime("%Y-%m-%d %H:%M"),
            "end": end_time.strftime("%Y-%m-%d %H:%M"),
            "timezone": "Asia/Shanghai",
        },
        "count": len(final_items),
        "items": final_items,
    }


def parse_arguments() -> argparse.Namespace:
    """! @brief 解析命令行参数。
    @return argparse 解析结果。
    """
    #! @brief 命令行解析器对象。
    parser_object = argparse.ArgumentParser(description="今日哈工大通知公告极简抓取脚本")
    parser_object.add_argument("command", choices=["digest", "notices", "news", "innovation"], help="抓取子命令")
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
    if args.start and args.end:
        #! @brief 用户显式指定的开始时间对象。
        start_time = parse_beijing_datetime(args.start)
        #! @brief 用户显式指定的结束时间对象。
        end_time = parse_beijing_datetime(args.end)
    else:
        #! @brief 默认计算得到的窗口起点与终点。
        start_time, end_time = compute_default_window()
    #! @brief 最终输出载荷。
    payload = build_output_payload(start_time, end_time, args.limit)
    print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
