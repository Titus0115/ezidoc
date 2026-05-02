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


CSS_STYLES = """
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        :root {
            --primary-color: #6366f1;
            --primary-dark: #4f46e5;
            --text-color: #1f2937;
            --text-light: #6b7280;
            --bg-color: #f9fafb;
            --sidebar-bg: #ffffff;
            --content-bg: #ffffff;
            --border-color: #e5e7eb;
            --code-bg: #f3f4f6;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif;
            color: var(--text-color);
            background-color: var(--bg-color);
            line-height: 1.6;
        }
        
        .container {
            display: flex;
            min-height: 100vh;
        }
        
        .sidebar {
            width: 320px;
            background-color: var(--sidebar-bg);
            border-right: 1px solid var(--border-color);
            position: fixed;
            top: 0;
            bottom: 0;
            overflow-y: auto;
            padding: 24px 0;
        }
        
        .sidebar-header {
            padding: 0 24px 24px;
            border-bottom: 1px solid var(--border-color);
            margin-bottom: 24px;
        }
        
        .sidebar-header h1 {
            font-size: 24px;
            font-weight: 700;
            color: var(--primary-color);
            margin-bottom: 8px;
        }
        
        .sidebar-header p {
            font-size: 14px;
            color: var(--text-light);
        }
        
        .nav-list {
            list-style: none;
            padding: 0 12px;
        }
        
        .nav-item {
            margin-bottom: 4px;
        }
        
        .nav-link {
            display: block;
            padding: 10px 12px;
            color: var(--text-color);
            text-decoration: none;
            border-radius: 8px;
            font-size: 14px;
            transition: all 0.2s ease;
        }
        
        .nav-link:hover {
            background-color: var(--bg-color);
            color: var(--primary-color);
        }
        
        .nav-link.active {
            background-color: rgba(99, 102, 241, 0.1);
            color: var(--primary-color);
            font-weight: 600;
        }
        
        .content {
            flex: 1;
            margin-left: 320px;
            padding: 48px 64px;
            background-color: var(--content-bg);
        }
        
        .page-section {
            margin-bottom: 80px;
            padding-bottom: 80px;
            border-bottom: 1px solid var(--border-color);
        }
        
        .page-section:last-child {
            border-bottom: none;
            margin-bottom: 0;
            padding-bottom: 0;
        }
        
        .page-header {
            margin-bottom: 32px;
        }
        
        .page-header h2 {
            font-size: 32px;
            font-weight: 700;
            color: var(--text-color);
            margin-bottom: 8px;
        }
        
        .page-meta {
            font-size: 14px;
            color: var(--text-light);
        }
        
        .page-meta a {
            color: var(--primary-color);
            text-decoration: none;
        }
        
        .page-meta a:hover {
            text-decoration: underline;
        }
        
        .markdown-body {
            font-size: 16px;
            line-height: 1.8;
        }
        
        .markdown-body h1, .markdown-body h2, .markdown-body h3, 
        .markdown-body h4, .markdown-body h5, .markdown-body h6 {
            margin-top: 32px;
            margin-bottom: 16px;
            font-weight: 600;
            line-height: 1.4;
        }
        
        .markdown-body h1 { font-size: 28px; }
        .markdown-body h2 { font-size: 24px; }
        .markdown-body h3 { font-size: 20px; }
        .markdown-body h4 { font-size: 18px; }
        
        .markdown-body p {
            margin-bottom: 16px;
        }
        
        .markdown-body ul, .markdown-body ol {
            margin-bottom: 16px;
            padding-left: 24px;
        }
        
        .markdown-body li {
            margin-bottom: 8px;
        }
        
        .markdown-body code {
            background-color: var(--code-bg);
            padding: 2px 6px;
            border-radius: 4px;
            font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace;
            font-size: 14px;
        }
        
        .markdown-body pre {
            background-color: var(--code-bg);
            padding: 16px;
            border-radius: 8px;
            overflow-x: auto;
            margin-bottom: 16px;
        }
        
        .markdown-body pre code {
            background: none;
            padding: 0;
        }
        
        .markdown-body blockquote {
            border-left: 4px solid var(--primary-color);
            padding-left: 16px;
            margin: 16px 0;
            color: var(--text-light);
            background-color: rgba(99, 102, 241, 0.05);
            padding: 12px 16px;
            border-radius: 0 8px 8px 0;
        }
        
        .markdown-body a {
            color: var(--primary-color);
            text-decoration: none;
        }
        
        .markdown-body a:hover {
            text-decoration: underline;
        }
        
        .markdown-body table {
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 16px;
        }
        
        .markdown-body th, .markdown-body td {
            border: 1px solid var(--border-color);
            padding: 12px;
            text-align: left;
        }
        
        .markdown-body th {
            background-color: var(--bg-color);
            font-weight: 600;
        }
        
        .markdown-body img {
            max-width: 100%;
            border-radius: 8px;
            margin: 16px 0;
        }
        
        .markdown-body hr {
            border: none;
            border-top: 1px solid var(--border-color);
            margin: 32px 0;
        }
        
        .back-to-top {
            position: fixed;
            bottom: 32px;
            right: 32px;
            width: 48px;
            height: 48px;
            background-color: var(--primary-color);
            color: white;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            text-decoration: none;
            font-size: 20px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
            transition: all 0.2s ease;
        }
        
        .back-to-top:hover {
            background-color: var(--primary-dark);
            transform: translateY(-2px);
        }
        
        @media (max-width: 1024px) {
            .sidebar {
                width: 100%;
                position: relative;
                border-right: none;
                border-bottom: 1px solid var(--border-color);
                max-height: 300px;
            }
            
            .container {
                flex-direction: column;
            }
            
            .content {
                margin-left: 0;
                padding: 24px;
            }
        }
"""


SCRIPT_CODE = """
    <script>
        document.querySelectorAll('.nav-link').forEach(link => {
            link.addEventListener('click', function(e) {
                e.preventDefault();
                const targetId = this.getAttribute('href').substring(1);
                const targetElement = document.getElementById(targetId);
                if (targetElement) {
                    targetElement.scrollIntoView({ behavior: 'smooth' });
                    
                    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
                    this.classList.add('active');
                }
            });
        });
        
        let currentActiveSection = null;
        const sections = document.querySelectorAll('.page-section');
        const navLinks = document.querySelectorAll('.nav-link');
        
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    const sectionId = entry.target.id;
                    if (currentActiveSection !== sectionId) {
                        currentActiveSection = sectionId;
                        navLinks.forEach(link => {
                            link.classList.remove('active');
                            if (link.getAttribute('href') === '#' + sectionId) {
                                link.classList.add('active');
                            }
                        });
                    }
                }
            });
        }, { threshold: 0.2 });
        
        sections.forEach(section => observer.observe(section));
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

    def clean_markdown(self, content: str) -> str:
        lines = content.split("\n")
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            if line:
                cleaned_lines.append(line)
        
        return "\n\n".join(cleaned_lines)

    def save_markdown(self, url: str, title: str, markdown_content: str):
        file_path = self.url_to_file_path(url)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        clean_content = self.clean_markdown(markdown_content)
        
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
            "title": title,
            "file_path": file_path,
            "content": clean_content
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
            
            self.save_markdown(url, title, markdown_content)
            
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
            
            nav_item = f"""<li class="nav-item">
                    <a href="#{page_id}" class="nav-link{' active' if index == 0 else ''}">{page['title']}</a>
                </li>"""
            nav_items.append(nav_item)
            
            try:
                html_content = markdown(page['content'], extensions=['tables', 'fenced_code'])
            except Exception as e:
                html_content = f"<p>转换失败: {str(e)}</p>"
                html_content += f"<pre>{page['content']}</pre>"
            
            content_section = f"""<section id="{page_id}" class="page-section">
                <div class="page-header">
                    <h2>{page['title']}</h2>
                    <div class="page-meta">
                        原文地址: <a href="{page['url']}" target="_blank">{page['url']}</a>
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
    <title>EziApp 官方文档</title>
    <style>$css_styles</style>
</head>
<body>
    <div class="container">
        <aside class="sidebar">
            <div class="sidebar-header">
                <h1>EziApp 文档</h1>
                <p>生成时间: $generate_time</p>
            </div>
            <nav>
                <ul class="nav-list">
                    $nav_items
                </ul>
            </nav>
        </aside>
        
        <main class="content">
            $content_sections
        </main>
    </div>
    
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


def main():
    crawler = EziAppCrawler(BASE_URL)
    
    asyncio.run(crawler.crawl())
    
    if crawler.all_pages:
        crawler.generate_html()
        print("\n" + "=" * 60)
        print("🎉 任务完成!")
        print(f"📁 Markdown 文件位置: {MARKDOWN_DIR.absolute()}")
        print(f"🌐 HTML 文件位置: {HTML_OUTPUT.absolute()}")
        print(f"📊 共爬取 {len(crawler.all_pages)} 个页面")
        print("=" * 60)
    else:
        print("\n❌ 没有爬取到任何页面，请检查网络连接或网址是否正确。")


if __name__ == "__main__":
    main()
