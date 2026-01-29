"""
代码块处理模块 - 负责提取代码块、数学公式块和图片
"""
import re
from typing import Dict, List, Tuple


class CodeBlockProcessor:
    def __init__(self, config):
        self.config = config

    def extract_code_blocks(self, markdown_text: str) -> List[Dict]:
        """
        提取所有代码块和显式数学公式块
        """
        blocks = []
        lines = markdown_text.split('\n')
        i = 0

        while i < len(lines):
            line = lines[i]
            stripped = line.strip()

            # --- 1. 检测显式数学公式块 ($$) ---
            if stripped.startswith('$$'):
                # 情况A: $$公式$$ (单行)
                if stripped.endswith('$$') and len(stripped) > 2:
                    content = stripped[2:-2].strip()
                    blocks.append({
                        'type': 'math_block',
                        'code': content,
                        'language': 'latex',
                        'line_number': len(blocks)
                    })
                    i += 1
                    continue

                # 情况B: $$ (多行开始)
                math_lines = []
                # 如果第一行 $$后面有内容
                if len(stripped) > 2:
                    math_lines.append(stripped[2:].strip())

                i += 1
                found_end = False
                while i < len(lines):
                    curr_line = lines[i].strip()
                    if curr_line.endswith('$$'):
                        # 找到结尾
                        if len(curr_line) > 2:
                            math_lines.append(curr_line[:-2].strip())
                        found_end = True
                        i += 1
                        break
                    math_lines.append(lines[i])
                    i += 1

                if found_end:
                    blocks.append({
                        'type': 'math_block',
                        'code': '\n'.join(math_lines),
                        'language': 'latex',
                        'line_number': len(blocks)
                    })
                    continue

            # --- 2. 检测 Fenced Code Block (```) ---
            match = re.match(r'^```(\w*)\s*$', line)
            if match:
                language = match.group(1).strip() or 'text'
                code_lines = []
                i += 1

                while i < len(lines) and not re.match(r'^```\s*$', lines[i]):
                    code_lines.append(lines[i])
                    i += 1

                if i < len(lines):
                    i += 1
                    code_text = '\n'.join(code_lines)
                    # 区分 math/latex 代码块
                    btype = 'math_block' if language.lower() in ['math', 'latex', 'katex'] else 'code_block'

                    blocks.append({
                        'type': btype,
                        'code': code_text,
                        'language': language,
                        'line_number': len(blocks)
                    })
                    continue

            # --- 3. 缩进代码块 ---
            # 仅当上一行为空行时才处理
            if (line.startswith('    ') or line.startswith('\t')) and line.strip():
                if i == 0 or (i > 0 and not lines[i - 1].strip()):
                    code_lines = []
                    while i < len(lines) and (lines[i].startswith('    ') or lines[i].startswith('\t')):
                        clean = re.sub(r'^(?:    |\t)', '', lines[i], count=1)
                        code_lines.append(clean)
                        i += 1

                    if code_lines:
                        blocks.append({
                            'type': 'code_block',
                            'code': '\n'.join(code_lines),
                            'language': 'text',
                            'line_number': len(blocks)
                        })
                    continue

            i += 1

        return blocks

    def extract_images(self, markdown_text: str) -> List[Dict]:
        """提取所有图片"""
        images = []
        pattern = r'!\[([^\]]*)\]\(([^)]+)\)'
        for match in re.finditer(pattern, markdown_text):
            images.append({
                'alt': match.group(1),
                'url': match.group(2),
                'start': match.start(),
                'end': match.end(),
                'original': match.group(0)
            })
        return images

    def process(self, markdown_text: str) -> Tuple[str, List[Dict]]:
        """
        处理Markdown，将代码块和公式替换为占位符
        """
        blocks = self.extract_code_blocks(markdown_text)

        processed_lines = []
        lines = markdown_text.split('\n')
        i = 0
        block_idx = 0

        while i < len(lines):
            line = lines[i]
            stripped = line.strip()

            # 检查是否匹配当前的 block
            if block_idx < len(blocks):
                current_block = blocks[block_idx]
                is_match = False

                # 特征1: $$
                if stripped.startswith('$$') and current_block['type'] == 'math_block':
                    is_match = True
                # 特征2: ```
                elif line.startswith('```') and current_block['type'] in ['code_block', 'math_block']:
                    is_match = True
                # 特征3: 缩进
                elif (line.startswith('    ') or line.startswith('\t')) and current_block['language'] == 'text':
                    if i == 0 or not lines[i - 1].strip():
                        is_match = True

                if is_match:
                    # 写入占位符
                    placeholder = f"[{current_block['type'].upper()}_{block_idx}]"
                    processed_lines.append(placeholder)

                    # 跳过原始内容行
                    if stripped.startswith('$$'):
                        if stripped.endswith('$$') and len(stripped) > 2:
                            i += 1
                        else:
                            i += 1
                            while i < len(lines):
                                if lines[i].strip().endswith('$$'):
                                    i += 1
                                    break
                                i += 1
                    elif line.startswith('```'):
                        i += 1
                        while i < len(lines):
                            if lines[i].strip().startswith('```'):
                                i += 1
                                break
                            i += 1
                    else:
                        while i < len(lines) and (lines[i].startswith('    ') or lines[i].startswith('\t')):
                            i += 1

                    block_idx += 1
                    continue

            processed_lines.append(line)
            i += 1

        return '\n'.join(processed_lines), blocks