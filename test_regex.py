import re

line1 = "# EziApp 是什么？ EziApp 是一个轻量级的跨平台桌面应用框架，目标是把现代前端（尤其是 Vite 工程）与原生桌面能力无缝结合。"
line2 = "# 为应用程序配置包名 EziApp 通过包名来识别不同的应用程序。"
line3 = "## 最佳实践 * **唯一性** ：确保包名在全局范围内唯一，避免与其他应用冲突。"

print("=" * 60)
print("测试正则表达式")
print("=" * 60)

print("\n测试 1: 修复 H1 标题 + 英文句子（标题以中文问号结尾）")
print(f"原始行: {line1}")
pattern1 = r'^(# [^\n]*？) ([A-Z][a-zA-Z]+ )'
match1 = re.match(pattern1, line1)
print(f"匹配结果: {match1 is not None}")
if match1:
    print(f"  组 1: {match1.group(1)}")
    print(f"  组 2: {match1.group(2)}")
    result1 = re.sub(pattern1, r'\1\n\2', line1)
    print(f"  修复后: {result1}")

print("\n测试 2: 修复 H1 标题 + 英文句子（标题以中文字符结尾，然后是 '通过'）")
print(f"原始行: {line2}")
pattern2 = r'^(# [\u4e00-\u9fff]+) ([A-Z][a-zA-Z]+ 通过)'
match2 = re.match(pattern2, line2)
print(f"匹配结果: {match2 is not None}")
if match2:
    print(f"  组 1: {match2.group(1)}")
    print(f"  组 2: {match2.group(2)}")
    result2 = re.sub(pattern2, r'\1\n\2', line2)
    print(f"  修复后: {result2}")

print("\n测试 3: 修复 H2 标题 + 列表项")
print(f"原始行: {line3}")
pattern3 = r'^(## [^*\n]+) \* \*\*'
match3 = re.match(pattern3, line3)
print(f"匹配结果: {match3 is not None}")
if match3:
    print(f"  组 1: {match3.group(1)}")
    result3 = re.sub(pattern3, r'\1\n* **', line3)
    print(f"  修复后: {result3}")

print("\n" + "=" * 60)
print("测试完整的 _fix_heading_patterns_in_content 方法")
print("=" * 60)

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

test_content = "\n".join([line1, line2, line3])
print(f"\n原始内容:\n{test_content}")

result = _fix_heading_patterns_in_content(test_content)
print(f"\n修复后:\n{result}")
