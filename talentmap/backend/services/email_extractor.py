from typing import Optional
import re

EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
CORRESPONDING_PATTERNS = [
    re.compile(r'\*.*corresponding.*author.*?[:\s]+([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', re.IGNORECASE),
    re.compile(r'correspondence.*?[:\s]+([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', re.IGNORECASE),
    re.compile(r'E\-?mail.*?[:\s]+([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', re.IGNORECASE),
    re.compile(r'\*([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})'),
]


def extract_emails(text: str) -> list[str]:
    return EMAIL_PATTERN.findall(text)


def extract_confirmed_email(text: str) -> Optional[str]:
    """保守模式：只在有明确通讯作者标注时返回邮箱"""
    for pattern in CORRESPONDING_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(1)
    return None


def extract_first_email(text: str) -> Optional[str]:
    """激进模式：返回 PDF 第一页第一个邮箱"""
    all_emails = EMAIL_PATTERN.findall(text)
    return all_emails[0] if all_emails else None


def extract_all_emails(text: str) -> list[str]:
    """返回 PDF 文本中所有去重邮箱"""
    seen = set()
    result = []
    for e in EMAIL_PATTERN.findall(text):
        if e not in seen:
            seen.add(e)
            result.append(e)
    return result
