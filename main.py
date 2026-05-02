#!/usr/bin/env python3
import os
import re
import asyncio
from urllib.parse import urljoin, urlparse, urlunparse
from pathlib import Path
from datetime import datetime
from string import Template

from bs4 import BeautifulSoup
from markdown import markdown
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode


BASE_URL = "https://eziapp.dev/"
OUTPUT_DIR = Path(__file__).parent / "docs"
MARKDOWN_DIR = OUTPUT_DIR / "markdown"
HTML_OUTPUT = OUTPUT_DIR / "ezidoc.html"


class ContentCleaner:
    @staticmethod
    def clean_markdown_content(markdown_text: str, title: str = "") -> str:
        raw_content = ContentCleaner._fix_merged_headings_in_text(markdown_text)
        
        lines = raw_content.split("\n")
        
        cleaned_lines = ContentCleaner._remove_navigation_elements(lines, title)
        
        raw_content = "\n".join(cleaned_lines)
        
        raw_content = ContentCleaner._fix_heading_patterns_in_content(raw_content)
        
        raw_content = re.sub(
            r'\[Previous\s+page[^\]]*\]\([^\)]*\)\s*',
            '',
            raw_content,
            flags=re.IGNORECASE
        )
        raw_content = re.sub(
            r'\[Next\s+page[^\]]*\]\([^\)]*\)\s*',
            '',
            raw_content,
            flags=re.IGNORECASE
        )
        raw_content = re.sub(
            r'Previous\s+page\s*\[?[^\]]*\]?\s*\([^\)]*\)\s*',
            '',
            raw_content,
            flags=re.IGNORECASE
        )
        raw_content = re.sub(
            r'Next\s+page\s*\[?[^\]]*\]?\s*\([^\)]*\)\s*',
            '',
            raw_content,
            flags=re.IGNORECASE
        )
        
        raw_content = re.sub(
            r'\[​\]\([^)]+\)\s*',
            '',
            raw_content
        )
        
        raw_content = re.sub(
            r'\[\u200b\]\([^)]+\)\s*',
            '',
            raw_content
        )
        
        raw_content = re.sub(
            r'<a\s+[^>]*>\s*[​\u200b\s]*\s*</a>\s*',
            '',
            raw_content,
            flags=re.IGNORECASE
        )
        
        raw_content = re.sub(
            r'#\s+([^\[]*?)\s*\[​\]\([^)]+\)\s*',
            r'# \1',
            raw_content
        )
        raw_content = re.sub(
            r'##\s+([^\[]*?)\s*\[​\]\([^)]+\)\s*',
            r'## \1',
            raw_content
        )
        raw_content = re.sub(
            r'###\s+([^\[]*?)\s*\[​\]\([^)]+\)\s*',
            r'### \1',
            raw_content
        )
        
        raw_content = re.sub(r'\n{3,}', '\n\n', raw_content)
        raw_content = re.sub(r'\n\n+```', '\n```', raw_content)
        raw_content = re.sub(r'```\n\n+', '```\n', raw_content)
        
        final_lines = []
        for line in raw_content.split("\n"):
            stripped = line.strip()
            if stripped == "" or stripped == "\u200b" or stripped == "​":
                continue
            
            if re.search(r'Previous\s+page', stripped, re.IGNORECASE):
                continue
            if re.search(r'Next\s+page', stripped, re.IGNORECASE):
                continue
            
            final_lines.append(line)
        
        result = "\n".join(final_lines)
        result = re.sub(r'\n{3,}', '\n\n', result)
        
        return result.strip()

    @staticmethod
    def _fix_merged_heading(line: str) -> str:
        stripped = line.strip()
        
        heading_match = re.match(r'^(#{1,6})\s+(.+)$', stripped)
        if heading_match:
            level = heading_match.group(1)
            content = heading_match.group(2)
            
            for sub_level in range(6, 1, -1):
                sub_marker = '#' * sub_level
                pattern = r'\s+' + re.escape(sub_marker) + r'\s+'
                if re.search(pattern, content):
                    parts = re.split(pattern, content, maxsplit=1)
                    if len(parts) == 2:
                        first_part = parts[0].strip()
                        rest = sub_marker + ' ' + parts[1].strip()
                        if first_part:
                            return f"{level} {first_part}\n{rest}"
                        else:
                            return rest
            
            list_patterns = [
                r'^(.+?)\s+\*\s+(.+)$',
                r'^(.+?)\s+\*\s+\[([^\]]+)\]\(([^)]+)\)(.*)$',
                r'^(.+?)\s+\*\s+\*\*([^*]+)\*\*\s*[：:]\s*(.+)$',
            ]
            
            for pattern in list_patterns:
                list_match = re.match(pattern, content)
                if list_match:
                    groups = list_match.groups()
                    heading_text = groups[0].strip() if groups[0] else ""
                    
                    if heading_text and not heading_text.endswith(':') and not heading_text.endswith('：'):
                        if len(groups) >= 3:
                            if '[' in groups[1] or ']' in groups[1]:
                                link_text = groups[1]
                                link_url = groups[2]
                                rest = groups[3] if len(groups) > 3 else ""
                                return f"{level} {heading_text}\n* [{link_text}]({link_url}){rest}"
                            else:
                                bold_text = groups[1]
                                rest_content = groups[2]
                                return f"{level} {heading_text}\n* **{bold_text}**：{rest_content}"
                        else:
                            list_content = groups[1] if len(groups) > 1 else ""
                            return f"{level} {heading_text}\n* {list_content}"
            
            separated = ContentCleaner._try_separate_heading_content(content)
            if separated:
                heading_part, content_part = separated
                return f"{level} {heading_part}\n{content_part}"
        
        return line

    @staticmethod
    def _try_separate_heading_content(content: str) -> tuple:
        if len(content) < 15:
            return None
        
        words = content.split()
        if len(words) < 2:
            return None
        
        for i in range(1, min(len(words), 8)):
            current_word = words[i]
            
            if len(current_word) >= 2 and current_word[0].isupper():
                heading_part = ' '.join(words[:i]).strip()
                content_part = ' '.join(words[i:]).strip()
                
                if heading_part and content_part:
                    if len(heading_part) < 40:
                        if re.search(r'[\u4e00-\u9fff]', heading_part):
                            if re.search(r'^[A-Z]', content_part):
                                return (heading_part, content_part)
                        
                        if re.search(r'[？?！!。.]\s*$', heading_part):
                            return (heading_part, content_part)
                        
                        if re.search(r'^[A-Z]', content_part) and not re.search(r'^[A-Z]', heading_part):
                            return (heading_part, content_part)
        
        return None

    @staticmethod
    def _fix_all_merged_headings(lines: list) -> list:
        result = []
        
        for line in lines:
            stripped = line.strip()
            
            heading_match = re.match(r'^(#{1,6})\s+(.+)$', stripped)
            if heading_match:
                level = heading_match.group(1)
                content = heading_match.group(2)
                
                if re.search(r'\s+\*\s+', content):
                    pattern = r'^(.+?)\s+\*\s+(.+)$'
                    match = re.match(pattern, content)
                    if match:
                        heading_text = match.group(1).strip()
                        list_content = match.group(2).strip()
                        if heading_text and list_content:
                            if not heading_text.endswith(':') and not heading_text.endswith('：'):
                                result.append(f"{level} {heading_text}")
                                result.append(f"* {list_content}")
                                continue
                
                words = content.split()
                if len(words) >= 2:
                    for i in range(1, min(len(words), 6)):
                        current_word = words[i]
                        if len(current_word) >= 2 and current_word[0].isupper():
                            heading_part = ' '.join(words[:i]).strip()
                            content_part = ' '.join(words[i:]).strip()
                            
                            if heading_part and content_part and len(heading_part) < 40:
                                if re.search(r'[\u4e00-\u9fff]', heading_part):
                                    if re.search(r'^[A-Z]', content_part):
                                        result.append(f"{level} {heading_part}")
                                        result.append(content_part)
                                        break
                                
                                if re.search(r'[？?！!。.]\s*$', heading_part):
                                    result.append(f"{level} {heading_part}")
                                    result.append(content_part)
                                    break
                    else:
                        result.append(line)
                else:
                    result.append(line)
            else:
                result.append(line)
        
        return result

    @staticmethod
    def _fix_merged_headings_in_text(text: str) -> str:
        lines = text.split("\n")
        result = []
        
        for line in lines:
            stripped = line.strip()
            
            if re.match(r'^#{1,3}\s+', stripped):
                fixed = ContentCleaner._fix_heading_line(stripped)
                if "\n" in fixed:
                    result.extend(fixed.split("\n"))
                else:
                    result.append(fixed)
            else:
                result.append(line)
        
        return "\n".join(result)

    @staticmethod
    def _fix_heading_line(line: str) -> str:
        heading_match = re.match(r'^(#{1,3})\s+(.+)$', line)
        if not heading_match:
            return line
        
        level = heading_match.group(1)
        content = heading_match.group(2)
        
        list_pattern = r'^(.+?)\s+\*\s+(.+)$'
        list_match = re.match(list_pattern, content)
        if list_match:
            heading_text = list_match.group(1).strip()
            list_content = list_match.group(2).strip()
            if heading_text and list_content:
                if not heading_text.endswith(':') and not heading_text.endswith('：'):
                    return f"{level} {heading_text}\n* {list_content}"
        
        words = content.split()
        if len(words) < 2:
            return line
        
        for i in range(1, min(len(words), 6)):
            current_word = words[i]
            if len(current_word) >= 2 and current_word[0].isupper():
                heading_part = ' '.join(words[:i]).strip()
                content_part = ' '.join(words[i:]).strip()
                
                if heading_part and content_part:
                    if re.search(r'[？?！!。.]\s*$', heading_part):
                        return f"{level} {heading_part}\n{content_part}"
                    
                    if re.search(r'[\u4e00-\u9fff]', heading_part):
                        if len(heading_part) < 30:
                            if re.search(r'^[A-Z]', content_part):
                                return f"{level} {heading_part}\n{content_part}"
        
        return line

    @staticmethod
    def _fix_heading_patterns_in_content(content: str) -> str:
        result = content
        
        result = re.sub(
            r'^(## [^*\n]+) \* \*\*',
            r'\1\n* **',
            result,
            flags=re.MULTILINE
        )
        
        result = re.sub(
            r'^(## [^*\n]+) \* ',
            r'\1\n* ',
            result,
            flags=re.MULTILINE
        )
        
        result = re.sub(
            r'^(# [^*\n]+) \* \*\*',
            r'\1\n* **',
            result,
            flags=re.MULTILINE
        )
        
        result = re.sub(
            r'^(# [^*\n]+) \* ',
            r'\1\n* ',
            result,
            flags=re.MULTILINE
        )
        
        result = re.sub(
            r'^(# [^\n]*？) ([A-Z][a-zA-Z]+ )',
            r'\1\n\2',
            result,
            flags=re.MULTILINE
        )
        
        result = re.sub(
            r'^(# [^\n]*[！!。.]) ([A-Z][a-zA-Z]+ )',
            r'\1\n\2',
            result,
            flags=re.MULTILINE
        )
        
        result = re.sub(
            r'^(# [\u4e00-\u9fff]+) ([A-Z][a-zA-Z]+ 通过)',
            r'\1\n\2',
            result,
            flags=re.MULTILINE
        )
        
        result = re.sub(
            r'^(# [\u4e00-\u9fff]+) ([A-Z][a-zA-Z]+ )',
            r'\1\n\2',
            result,
            flags=re.MULTILINE
        )
        
        return result

    @staticmethod
    def _preprocess_lines(lines: list) -> list:
        processed = []
        for line in lines:
            fixed = ContentCleaner._fix_merged_heading(line)
            if "\n" in fixed:
                processed.extend(fixed.split("\n"))
            else:
                processed.append(fixed)
        return processed

    @staticmethod
    def _remove_navigation_elements(lines: list, title: str = "") -> list:
        cleaned = []
        in_front_matter = False
        front_matter_count = 0
        in_sidebar = False
        sidebar_section_count = 0
        sidebar_link_count = 0
        in_on_this_page = False
        skip_next = False
        
        h1_indices = []
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("# ") and not stripped.startswith("##"):
                h1_indices.append(i)
        
        content_start_idx = 0
        if len(h1_indices) >= 1:
            first_h1_idx = h1_indices[0]
            pre_h1_lines = lines[:first_h1_idx]
            has_sidebar_pattern = ContentCleaner._detect_sidebar_pattern(pre_h1_lines)
            
            if has_sidebar_pattern:
                content_start_idx = first_h1_idx
            elif len(h1_indices) >= 2:
                second_h1_idx = h1_indices[1]
                between_h1_lines = lines[first_h1_idx + 1:second_h1_idx]
                if ContentCleaner._detect_sidebar_pattern(between_h1_lines):
                    content_start_idx = second_h1_idx
        
        for i, line in enumerate(lines):
            stripped = line.strip()
            
            if skip_next:
                skip_next = False
                continue
            
            if not stripped:
                continue
            
            if i < content_start_idx:
                continue
            
            if stripped == "---":
                if front_matter_count < 2:
                    front_matter_count += 1
                    in_front_matter = front_matter_count == 1
                    cleaned.append(line)
                    continue
            
            if in_front_matter:
                cleaned.append(line)
                continue
            
            if stripped.startswith("Skip to content"):
                continue
            if stripped.startswith("[Skip to content]"):
                continue
            
            if stripped == "On this page":
                in_on_this_page = True
                continue
            
            if in_on_this_page:
                if stripped.startswith("* ") or stripped.startswith("  * "):
                    continue
                if stripped.startswith("#"):
                    in_on_this_page = False
                else:
                    continue
            
            if "Main Navigation" in stripped or "Sidebar Navigation" in stripped:
                in_sidebar = True
                sidebar_section_count = 0
                sidebar_link_count = 0
                continue
            
            if stripped.startswith("![") and "ezi-logo" in stripped:
                continue
            if stripped.startswith("[") and "](" in stripped and "ezi-logo" in stripped:
                continue
            
            if stripped.startswith("[EziApp 文档]"):
                continue
            
            if stripped == "Search" or stripped == "Menu" or stripped == "Return to top":
                continue
            
            if "Appearance" in stripped:
                continue
            
            if stripped.startswith("[") and "](" in stripped and ("github.com" in stripped.lower()):
                continue
            
            if stripped == "Pager":
                continue
            
            if stripped.startswith("Edit this page") or stripped.startswith("[Edit"):
                continue
            
            if stripped == "​" or stripped == "\u200b":
                continue
            
            if stripped.startswith("ts") and i + 1 < len(lines) and lines[i + 1].strip().startswith("```"):
                continue
            if stripped.startswith("TypeScript") and i + 1 < len(lines) and lines[i + 1].strip().startswith("```"):
                continue
            if stripped == "ts" or stripped == "js" or stripped == "typescript" or stripped == "javascript":
                if i > 0 and lines[i - 1].strip().startswith("```"):
                    continue
                if i + 1 < len(lines) and lines[i + 1].strip().startswith("```"):
                    continue
            
            if stripped.startswith("```") and len(stripped) > 3:
                lang = stripped[3:].strip()
                if lang in ["ts", "typescript", "js", "javascript", "python", "bash", "shell", "json"]:
                    cleaned.append(f"```{lang}")
                else:
                    cleaned.append("```")
                continue
            
            if stripped == "---":
                continue
            
            cleaned.append(line)
        
        return cleaned

    @staticmethod
    def _detect_sidebar_pattern(lines: list) -> bool:
        h2_count = 0
        link_count = 0
        non_link_count = 0
        
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            
            if stripped.startswith("## ") and not stripped.startswith("###"):
                h2_count += 1
            elif stripped.startswith("[") and "](" in stripped:
                link_count += 1
            elif stripped.startswith("* [") or stripped.startswith("  * ["):
                link_count += 1
            elif stripped.startswith("# ") or stripped.startswith("```"):
                non_link_count += 1
        
        if h2_count >= 3 and link_count >= 5:
            return True
        
        if h2_count >= 2 and link_count >= 3 and non_link_count == 0:
            return True
        
        return False

    @staticmethod
    def extract_main_content(html_content: str) -> str:
        soup = BeautifulSoup(html_content, "html.parser")
        
        for selector in [
            ".VPSidebar", 
            ".VPLocalNav", 
            ".VPSkipLink",
            ".VPNav",
            ".VPFooter",
            ".edit-link",
            ".pager",
            ".aside-curtain",
            "[data-vp-sidebar]",
            ".sidebar",
            "nav",
            "header"
        ]:
            for element in soup.select(selector):
                element.decompose()
        
        main_content = soup.select_one(".VPContent") or soup.select_one("main") or soup.select_one(".content")
        if main_content:
            return str(main_content)
        
        return html_content


CSS_STYLES = """
    :root {
        --primary-color: #6366f1;
        --primary-hover: #4f46e5;
        --text-primary: #1f2937;
        --text-secondary: #6b7280;
        --text-muted: #9ca3af;
        --bg-primary: #ffffff;
        --bg-secondary: #f9fafb;
        --bg-tertiary: #f3f4f6;
        --border-color: #e5e7eb;
        --border-light: #f3f4f6;
        --sidebar-width: 280px;
        --content-max-width: 900px;
        --code-bg: #f8fafc;
        --code-text: #e11d48;
        --shadow-sm: 0 1px 2px 0 rgb(0 0 0 / 0.05);
        --shadow-md: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);
        --radius-sm: 6px;
        --radius-md: 8px;
        --radius-lg: 12px;
        --transition-fast: 150ms ease;
        --transition-normal: 200ms ease;
    }

    * {
        margin: 0;
        padding: 0;
        box-sizing: border-box;
    }

    html {
        scroll-behavior: smooth;
    }

    body {
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;
        color: var(--text-primary);
        background-color: var(--bg-secondary);
        line-height: 1.7;
        -webkit-font-smoothing: antialiased;
    }

    .layout {
        display: flex;
        min-height: 100vh;
    }

    .sidebar {
        width: var(--sidebar-width);
        background-color: var(--bg-primary);
        border-right: 1px solid var(--border-color);
        position: fixed;
        top: 0;
        bottom: 0;
        left: 0;
        overflow-y: auto;
        z-index: 50;
        display: flex;
        flex-direction: column;
    }

    .sidebar-header {
        padding: 24px 20px;
        border-bottom: 1px solid var(--border-light);
        flex-shrink: 0;
    }

    .sidebar-header h1 {
        font-size: 20px;
        font-weight: 700;
        color: var(--primary-color);
        margin-bottom: 4px;
        letter-spacing: -0.025em;
    }

    .sidebar-header p {
        font-size: 12px;
        color: var(--text-muted);
    }

    .nav-container {
        flex: 1;
        overflow-y: auto;
        padding: 16px 12px;
    }

    .nav-section {
        margin-bottom: 20px;
    }

    .nav-section-title {
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: var(--text-muted);
        padding: 0 12px 8px;
        margin-bottom: 4px;
    }

    .nav-list {
        list-style: none;
    }

    .nav-item {
        margin-bottom: 2px;
    }

    .nav-link {
        display: block;
        padding: 8px 12px;
        color: var(--text-secondary);
        text-decoration: none;
        border-radius: var(--radius-md);
        font-size: 14px;
        font-weight: 500;
        transition: all var(--transition-fast);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    .nav-link:hover {
        background-color: var(--bg-secondary);
        color: var(--primary-color);
    }

    .nav-link.active {
        background-color: rgba(99, 102, 241, 0.1);
        color: var(--primary-color);
        font-weight: 600;
    }

    .main-wrapper {
        flex: 1;
        margin-left: var(--sidebar-width);
        min-width: 0;
    }

    .content-wrapper {
        max-width: var(--content-max-width);
        margin: 0 auto;
        padding: 48px 56px;
    }

    .page-section {
        background-color: var(--bg-primary);
        border-radius: var(--radius-lg);
        box-shadow: var(--shadow-sm);
        border: 1px solid var(--border-light);
        padding: 40px;
        margin-bottom: 32px;
        scroll-margin-top: 32px;
    }

    .page-section:last-child {
        margin-bottom: 0;
    }

    .page-header {
        margin-bottom: 32px;
        padding-bottom: 24px;
        border-bottom: 1px solid var(--border-light);
    }

    .page-header h2 {
        font-size: 28px;
        font-weight: 700;
        color: var(--text-primary);
        margin-bottom: 8px;
        letter-spacing: -0.025em;
    }

    .page-meta {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 13px;
        color: var(--text-muted);
    }

    .page-meta a {
        color: var(--primary-color);
        text-decoration: none;
        transition: color var(--transition-fast);
    }

    .page-meta a:hover {
        text-decoration: underline;
    }

    .markdown-body {
        font-size: 15px;
        line-height: 1.8;
        color: var(--text-primary);
    }

    .markdown-body > *:first-child {
        margin-top: 0;
    }

    .markdown-body h1,
    .markdown-body h2,
    .markdown-body h3,
    .markdown-body h4,
    .markdown-body h5,
    .markdown-body h6 {
        margin-top: 32px;
        margin-bottom: 16px;
        font-weight: 600;
        line-height: 1.4;
        color: var(--text-primary);
        scroll-margin-top: 24px;
    }

    .markdown-body h1 {
        font-size: 26px;
        padding-bottom: 12px;
        border-bottom: 2px solid var(--primary-color);
        margin-top: 0;
    }

    .markdown-body h2 {
        font-size: 22px;
        padding-bottom: 8px;
        border-bottom: 1px solid var(--border-color);
    }

    .markdown-body h3 {
        font-size: 18px;
    }

    .markdown-body h4 {
        font-size: 16px;
    }

    .markdown-body p {
        margin-bottom: 16px;
        color: var(--text-primary);
    }

    .markdown-body p code {
        background-color: var(--code-bg);
        padding: 2px 6px;
        border-radius: var(--radius-sm);
        font-family: 'JetBrains Mono', 'Fira Code', Consolas, 'Courier New', monospace;
        font-size: 13px;
        color: var(--code-text);
        font-weight: 500;
    }

    .markdown-body ul,
    .markdown-body ol {
        margin-bottom: 16px;
        padding-left: 24px;
        color: var(--text-primary);
    }

    .markdown-body li {
        margin-bottom: 6px;
        line-height: 1.7;
    }

    .markdown-body li > ul,
    .markdown-body li > ol {
        margin-top: 6px;
        margin-bottom: 0;
    }

    .markdown-body pre {
        background-color: var(--code-bg);
        padding: 16px 20px;
        border-radius: var(--radius-md);
        overflow-x: auto;
        margin-bottom: 20px;
        border: 1px solid var(--border-color);
    }

    .markdown-body pre code {
        background: none;
        padding: 0;
        font-family: 'JetBrains Mono', 'Fira Code', Consolas, 'Courier New', monospace;
        font-size: 13px;
        line-height: 1.6;
        color: var(--text-primary);
    }

    .markdown-body blockquote {
        border-left: 4px solid var(--primary-color);
        padding: 12px 16px 12px 20px;
        margin: 20px 0;
        color: var(--text-secondary);
        background-color: rgba(99, 102, 241, 0.04);
        border-radius: 0 var(--radius-md) var(--radius-md) 0;
    }

    .markdown-body blockquote p {
        margin-bottom: 0;
    }

    .markdown-body a {
        color: var(--primary-color);
        text-decoration: none;
        font-weight: 500;
        transition: color var(--transition-fast);
    }

    .markdown-body a:hover {
        text-decoration: underline;
        color: var(--primary-hover);
    }

    .markdown-body table {
        width: 100%;
        border-collapse: collapse;
        margin-bottom: 20px;
        font-size: 14px;
    }

    .markdown-body th,
    .markdown-body td {
        border: 1px solid var(--border-color);
        padding: 12px 16px;
        text-align: left;
    }

    .markdown-body th {
        background-color: var(--bg-secondary);
        font-weight: 600;
        color: var(--text-primary);
    }

    .markdown-body tr:nth-child(even) {
        background-color: var(--bg-secondary);
    }

    .markdown-body img {
        max-width: 100%;
        border-radius: var(--radius-md);
        margin: 20px 0;
        box-shadow: var(--shadow-md);
    }

    .markdown-body hr {
        border: none;
        border-top: 1px solid var(--border-color);
        margin: 32px 0;
    }

    .markdown-body strong {
        font-weight: 600;
        color: var(--text-primary);
    }

    .markdown-body em {
        font-style: italic;
    }

    .markdown-body del {
        text-decoration: line-through;
        color: var(--text-muted);
    }

    .back-to-top {
        position: fixed;
        bottom: 32px;
        right: 32px;
        width: 44px;
        height: 44px;
        background-color: var(--primary-color);
        color: white;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        text-decoration: none;
        font-size: 18px;
        font-weight: bold;
        box-shadow: var(--shadow-md);
        transition: all var(--transition-normal);
        z-index: 100;
        border: none;
        cursor: pointer;
    }

    .back-to-top:hover {
        background-color: var(--primary-hover);
        transform: translateY(-2px);
        box-shadow: 0 8px 25px -5px rgb(0 0 0 / 0.2);
    }

    .page-indicator {
        position: fixed;
        top: 50%;
        right: 24px;
        transform: translateY(-50%);
        display: flex;
        flex-direction: column;
        gap: 6px;
        z-index: 40;
    }

    .page-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background-color: var(--border-color);
        transition: all var(--transition-fast);
        cursor: pointer;
    }

    .page-dot.active {
        background-color: var(--primary-color);
        transform: scale(1.25);
    }

    .page-dot:hover {
        background-color: var(--primary-color);
    }

    @media (max-width: 1024px) {
        .sidebar {
            width: 100%;
            position: relative;
            border-right: none;
            border-bottom: 1px solid var(--border-color);
            max-height: 280px;
        }

        .layout {
            flex-direction: column;
        }

        .main-wrapper {
            margin-left: 0;
        }

        .content-wrapper {
            padding: 24px 16px;
        }

        .page-section {
            padding: 24px;
        }

        .page-header h2 {
            font-size: 22px;
        }

        .back-to-top {
            bottom: 20px;
            right: 20px;
            width: 40px;
            height: 40px;
        }

        .page-indicator {
            display: none;
        }
    }

    @media print {
        .sidebar,
        .back-to-top,
        .page-indicator {
            display: none;
        }

        .main-wrapper {
            margin-left: 0;
        }

        .content-wrapper {
            padding: 0;
            max-width: none;
        }

        .page-section {
            box-shadow: none;
            border: none;
            page-break-inside: avoid;
        }
    }
"""


SCRIPT_CODE = """
    <script>
        document.addEventListener('DOMContentLoaded', function() {
            const navLinks = document.querySelectorAll('.nav-link');
            const sections = document.querySelectorAll('.page-section');
            const dotsContainer = document.querySelector('.page-indicator');
            
            navLinks.forEach(link => {
                link.addEventListener('click', function(e) {
                    e.preventDefault();
                    const targetId = this.getAttribute('href').substring(1);
                    const targetElement = document.getElementById(targetId);
                    
                    if (targetElement) {
                        targetElement.scrollIntoView({ behavior: 'smooth', block: 'start' });
                        
                        navLinks.forEach(l => l.classList.remove('active'));
                        this.classList.add('active');
                    }
                });
            });
            
            if (dotsContainer && sections.length > 0) {
                dotsContainer.innerHTML = '';
                sections.forEach((section, index) => {
                    const dot = document.createElement('div');
                    dot.className = 'page-dot' + (index === 0 ? ' active' : '');
                    dot.addEventListener('click', function() {
                        section.scrollIntoView({ behavior: 'smooth', block: 'start' });
                    });
                    dotsContainer.appendChild(dot);
                });
            }
            
            const dots = document.querySelectorAll('.page-dot');
            
            const observerOptions = {
                root: null,
                rootMargin: '-20% 0px -70% 0px',
                threshold: 0
            };
            
            let currentActiveIndex = 0;
            
            const observer = new IntersectionObserver((entries) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        const sectionId = entry.target.id;
                        const index = parseInt(sectionId.replace('page-', ''));
                        
                        if (!isNaN(index) && index !== currentActiveIndex) {
                            currentActiveIndex = index;
                            
                            navLinks.forEach((link, i) => {
                                link.classList.remove('active');
                                if (link.getAttribute('href') === '#' + sectionId) {
                                    link.classList.add('active');
                                }
                            });
                            
                            dots.forEach((dot, i) => {
                                dot.classList.remove('active');
                                if (i === index) {
                                    dot.classList.add('active');
                                }
                            });
                        }
                    }
                });
            }, observerOptions);
            
            sections.forEach(section => observer.observe(section));
        });
    </script>
"""


class EziAppCrawler:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.base_domain = urlparse(base_url).netloc
        self.visited_urls = set()
        self.url_to_path = {}
        self.all_pages = []
        self.crawler = None
        self.cleaner = ContentCleaner()

    def normalize_url(self, url: str) -> str:
        parsed = urlparse(url)
        path = parsed.path.rstrip("/")
        if not path:
            path = "/"
        normalized = urlunparse((
            parsed.scheme,
            parsed.netloc,
            path,
            parsed.params,
            parsed.query,
            ""
        ))
        return normalized

    def is_internal_url(self, url: str) -> bool:
        parsed = urlparse(url)
        if not parsed.netloc:
            return True
        return parsed.netloc == self.base_domain

    def url_to_file_path(self, url: str) -> Path:
        if url in self.url_to_path:
            return self.url_to_path[url]
        
        parsed = urlparse(url)
        path = parsed.path.rstrip("/")
        
        if not path or path == "/":
            file_name = "index.md"
            relative_path = ""
        else:
            if path.startswith("/"):
                path = path[1:]
            
            if path.endswith(".html"):
                path = path[:-5]
            
            parts = path.split("/")
            file_name = parts[-1] + ".md" if parts[-1] else "index.md"
            relative_path = "/".join(parts[:-1]) if len(parts) > 1 else ""
        
        if relative_path:
            file_path = MARKDOWN_DIR / relative_path / file_name
        else:
            file_path = MARKDOWN_DIR / file_name
        
        self.url_to_path[url] = file_path
        return file_path

    def _clean_html_content(self, html_content: str) -> str:
        soup = BeautifulSoup(html_content, "html.parser")
        
        for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
            for a_tag in heading.find_all("a"):
                a_text = a_tag.get_text(strip=True)
                if not a_text or a_text == "\u200b" or a_text == "​":
                    a_tag.decompose()
                elif heading.get_text(strip=True).replace(a_text, "").strip() == "":
                    continue
                else:
                    href = a_tag.get("href", "")
                    if href and href.startswith("#"):
                        a_tag.decompose()
        
        for a_tag in soup.find_all("a"):
            text = a_tag.get_text(strip=True)
            
            if text == "" or text == "\u200b" or text == "​":
                a_tag.decompose()
                continue
            
            if "Previous page" in text or "Next page" in text:
                parent = a_tag.parent
                a_tag.decompose()
                
                if parent:
                    parent_text = parent.get_text(strip=True)
                    if not parent_text or parent_text == "\u200b" or parent_text == "​":
                        parent.decompose()
        
        for element in soup.find_all(["p", "div", "span"]):
            text = element.get_text(strip=True)
            if not text or text == "\u200b" or text == "​":
                element.decompose()
        
        for li in soup.find_all("li"):
            li_text = li.get_text(strip=True)
            
            has_prev_next = False
            for a_tag in li.find_all("a"):
                a_text = a_tag.get_text(strip=True)
                if "Previous page" in a_text or "Next page" in a_text:
                    has_prev_next = True
                    a_tag.decompose()
            
            if has_prev_next:
                remaining_text = li.get_text(strip=True)
                if not remaining_text or remaining_text == "\u200b" or remaining_text == "​":
                    li.decompose()
        
        result = str(soup)
        
        result = re.sub(
            r'<a\s+[^>]*>\s*[​\u200b\s]*\s*</a>',
            '',
            result,
            flags=re.IGNORECASE
        )
        
        result = re.sub(
            r'<h([1-6])>([^<]*?)<a\s+[^>]*>\s*[​\u200b\s]*\s*</a>([^<]*?)</h[1-6]>',
            r'<h\1>\2\3</h\1>',
            result,
            flags=re.IGNORECASE
        )
        
        result = re.sub(
            r'\s*<p>\s*[​\u200b\s]*\s*</p>\s*',
            '\n',
            result
        )
        
        result = re.sub(r'\n{3,}', '\n\n', result)
        
        return result

    def extract_links(self, html_content: str, base_url: str) -> list:
        soup = BeautifulSoup(html_content, "html.parser")
        links = []
        
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            full_url = urljoin(base_url, href)
            normalized_url = self.normalize_url(full_url)
            
            if self.is_internal_url(normalized_url):
                parsed = urlparse(normalized_url)
                if parsed.fragment:
                    normalized_url = normalized_url.split("#")[0]
                
                if normalized_url and normalized_url not in self.visited_urls:
                    links.append(normalized_url)
        
        return list(set(links))

    def save_markdown(self, url: str, title: str, original_markdown: str, original_html: str = ""):
        file_path = self.url_to_file_path(url)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        clean_content = self.cleaner.clean_markdown_content(original_markdown, title)
        
        front_matter = f"""---
title: {title}
url: {url}
date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
---

"""
        
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(front_matter)
            f.write(clean_content)
        
        self.all_pages.append({
            "url": url,
            "title": title.replace(" | EziApp 文档", "").replace(" - EziApp 文档", ""),
            "file_path": file_path,
            "content": clean_content,
            "original_content": original_markdown
        })
        
        print(f"✅ 已保存: {file_path}")
        print(f"   标题: {title}")

    async def crawl_page(self, url: str):
        url = self.normalize_url(url)
        
        if url in self.visited_urls:
            return []
        
        print(f"\n🔍 正在爬取: {url}")
        self.visited_urls.add(url)
        
        try:
            result = await self.crawler.arun(
                url=url,
                crawler_run_config=CrawlerRunConfig(
                    cache_mode=CacheMode.ENABLED,
                    only_text=True,
                    exclude_external_links=True
                )
            )
            
            if not result.success:
                print(f"❌ 爬取失败: {url}")
                print(f"   错误: {result.error_message}")
                return []
            
            title = result.metadata.get("title", url)
            markdown_content = result.markdown
            
            if not markdown_content or len(markdown_content.strip()) < 10:
                print(f"⚠️  页面内容过少，跳过: {url}")
                return []
            
            self.save_markdown(url, title, markdown_content, result.cleaned_html)
            
            internal_links = self.extract_links(result.cleaned_html, url)
            print(f"   发现 {len(internal_links)} 个新链接")
            
            return internal_links
            
        except Exception as e:
            print(f"❌ 爬取错误: {url}")
            print(f"   异常: {str(e)}")
            return []

    async def crawl(self):
        print("=" * 60)
        print("EziApp 文档爬虫启动")
        print(f"目标网址: {self.base_url}")
        print("=" * 60)
        
        MARKDOWN_DIR.mkdir(parents=True, exist_ok=True)
        
        browser_config = BrowserConfig(
            headless=True,
            viewport_width=1920,
            viewport_height=1080
        )
        
        async with AsyncWebCrawler(config=browser_config) as crawler:
            self.crawler = crawler
            
            queue = [self.base_url]
            processed_count = 0
            
            while queue:
                current_url = queue.pop(0)
                new_links = await self.crawl_page(current_url)
                processed_count += 1
                
                for link in new_links:
                    if link not in self.visited_urls and link not in queue:
                        queue.append(link)
                
                print(f"\n📊 进度: 已处理 {processed_count} 页, 待处理 {len(queue)} 页")
            
            print("\n" + "=" * 60)
            print(f"✅ 爬取完成! 共处理 {len(self.all_pages)} 个页面")
            print("=" * 60)

    def generate_html(self):
        print("\n📝 正在生成 HTML 文件...")
        
        nav_items = []
        content_sections = []
        
        for index, page in enumerate(self.all_pages):
            page_id = f"page-{index}"
            display_title = page['title']
            
            nav_item = f"""<li class="nav-item">
                    <a href="#{page_id}" class="nav-link{' active' if index == 0 else ''}">{display_title}</a>
                </li>"""
            nav_items.append(nav_item)
            
            try:
                html_content = markdown(page['content'], extensions=['tables', 'fenced_code'])
                
                html_content = self._clean_html_content(html_content)
                
            except Exception as e:
                html_content = f"<p>转换失败: {str(e)}</p>"
                html_content += f"<pre>{page['content']}</pre>"
            
            content_section = f"""<section id="{page_id}" class="page-section">
                <div class="page-header">
                    <h2>{display_title}</h2>
                    <div class="page-meta">
                        <span>📄 原文链接:</span>
                        <a href="{page['url']}" target="_blank" rel="noopener noreferrer">{page['url']}</a>
                    </div>
                </div>
                <div class="markdown-body">
                    {html_content}
                </div>
            </section>"""
            content_sections.append(content_section)
        
        html_template = Template("""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>EziApp 官方文档 - 离线版</title>
    <meta name="description" content="EziApp 官方文档离线版本，包含完整的 API 参考、快速开始指南和最佳实践">
    <style>$css_styles</style>
</head>
<body>
    <div class="layout">
        <aside class="sidebar">
            <div class="sidebar-header">
                <h1>📚 EziApp 文档</h1>
                <p>生成时间: $generate_time</p>
            </div>
            <div class="nav-container">
                <nav>
                    <ul class="nav-list">
                        $nav_items
                    </ul>
                </nav>
            </div>
        </aside>
        
        <div class="main-wrapper">
            <div class="content-wrapper">
                $content_sections
            </div>
        </div>
    </div>
    
    <div class="page-indicator"></div>
    
    <a href="#" class="back-to-top" title="回到顶部">↑</a>
    
    $script_code
</body>
</html>""")
        
        final_html = html_template.substitute(
            css_styles=CSS_STYLES,
            generate_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            nav_items="\n                    ".join(nav_items),
            content_sections="\n            ".join(content_sections),
            script_code=SCRIPT_CODE
        )
        
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        
        with open(HTML_OUTPUT, "w", encoding="utf-8") as f:
            f.write(final_html)
        
        print(f"✅ HTML 文件已生成: {HTML_OUTPUT.absolute()}")
        print(f"📁 总页面数: {len(self.all_pages)}")


def load_existing_markdown(crawler: EziAppCrawler):
    print("📂 正在加载现有 Markdown 文件...")
    
    if not MARKDOWN_DIR.exists():
        print(f"❌ Markdown 目录不存在: {MARKDOWN_DIR}")
        return False
    
    md_files = list(MARKDOWN_DIR.rglob("*.md"))
    
    if not md_files:
        print(f"❌ 没有找到 Markdown 文件")
        return False
    
    for md_file in sorted(md_files):
        try:
            with open(md_file, "r", encoding="utf-8") as f:
                content = f.read()
            
            title = md_file.stem
            url = ""
            date = ""
            
            if content.startswith("---"):
                parts = content.split("---", 2)
                if len(parts) >= 3:
                    front_matter = parts[1]
                    markdown_content = parts[2]
                    
                    for line in front_matter.strip().split("\n"):
                        if line.startswith("title:"):
                            title = line.split(":", 1)[1].strip()
                            if title.startswith('"') and title.endswith('"'):
                                title = title[1:-1]
                        elif line.startswith("url:"):
                            url = line.split(":", 1)[1].strip()
                        elif line.startswith("date:"):
                            date = line.split(":", 1)[1].strip()
                    
                    crawler.all_pages.append({
                        'title': title,
                        'url': url,
                        'date': date,
                        'content': markdown_content.strip()
                    })
                    print(f"  ✅ 已加载: {title}")
        except Exception as e:
            print(f"  ⚠️ 读取文件失败 {md_file}: {e}")
    
    if crawler.all_pages:
        print(f"\n📊 共加载 {len(crawler.all_pages)} 个 Markdown 文件")
        return True
    else:
        print("❌ 没有加载到任何有效页面")
        return False


def main():
    import sys
    
    force_re_crawl = len(sys.argv) > 1 and sys.argv[1] == "--re-crawl"
    
    crawler = EziAppCrawler(BASE_URL)
    
    if force_re_crawl:
        print("🔄 强制重新爬取模式...")
        asyncio.run(crawler.crawl())
    else:
        if MARKDOWN_DIR.exists() and list(MARKDOWN_DIR.rglob("*.md")):
            print("📁 检测到现有 Markdown 文件")
            print("💡 使用 --re-crawl 参数强制重新爬取")
            load_existing_markdown(crawler)
        else:
            print("🔍 没有找到现有 Markdown 文件，开始爬取...")
            asyncio.run(crawler.crawl())
    
    if crawler.all_pages:
        crawler.generate_html()
        print("\n" + "=" * 60)
        print("🎉 任务完成!")
        print(f"📁 Markdown 文件位置: {MARKDOWN_DIR.absolute()}")
        print(f"🌐 HTML 文件位置: {HTML_OUTPUT.absolute()}")
        print(f"📊 共处理 {len(crawler.all_pages)} 个页面")
        print("=" * 60)
    else:
        print("\n❌ 没有处理到任何页面。")


if __name__ == "__main__":
    main()
