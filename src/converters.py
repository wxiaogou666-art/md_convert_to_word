"""
核心转换模块 - 包含图片、代码块样式和强化的数学公式处理 (修复版)
"""
import re
import os
import io
import tempfile
import requests
from typing import List, Dict, Optional
from urllib.parse import urlparse
from pathlib import Path

from docx import Document
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# --- 动态导入依赖 ---
try:
    import latex2mathml.converter

    HAS_LATEX2MATHML = True
except ImportError:
    HAS_LATEX2MATHML = False

try:
    import mathml2omml
    from lxml import etree

    HAS_MATHML2OMML = True
except ImportError:
    HAS_MATHML2OMML = False

try:
    import matplotlib.pyplot as plt

    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


class MarkdownToDocxConverter:
    def __init__(self, config):
        self.config = config
        self.doc = None
        self.downloaded_images = {}
        self.in_table = False
        self.current_table_rows = []

        # Markdown解析正则
        self.patterns = {
            'heading': re.compile(r'^(#{1,6})\s+(.+)$'),
            'bold': re.compile(r'\*\*(.+?)\*\*'),
            'italic': re.compile(r'\*(.+?)\*'),
            'inline_code': re.compile(r'`([^`]+?)`'),
            'link': re.compile(r'\[([^\]]+?)\]\(([^)]+?)\)'),
            'image': re.compile(r'!\[([^\]]*?)\]\(([^)]+?)\)'),
            'unordered_list': re.compile(r'^[\-\*\+]\s+(.+)$'),
            'ordered_list': re.compile(r'^(\d+)\.\s+(.+)$'),
            'blockquote': re.compile(r'^>\s*(.+)$'),
            'horizontal_rule': re.compile(r'^---+\s*$'),
            'table_row': re.compile(r'^\|(.+)\|$'),
            'table_separator': re.compile(r'^\|[\s:\-|]+\|$'),
            'code_block_placeholder': re.compile(r'^\[CODE_BLOCK_(\d+)\]$'),
            'math_block_placeholder': re.compile(r'^\[MATH_BLOCK_(\d+)\]$'),
            # 隐式公式检测：匹配 \ 开头的命令，或包含 =, >, <, ^, _, { } 等
            'looks_like_math': re.compile(r'(\\)|([=><]|\^|_|\{)')
        }

    def init_document(self):
        self.doc = Document()
        self._setup_styles()
        self._setup_page()
        return True

    def _setup_styles(self):
        style_config = self.config.get_style_config()
        for i in range(1, 7):
            style_name = f'Heading {i}'
            if style_name in self.doc.styles:
                style = self.doc.styles[style_name]
                font_config = style_config.get(f'heading{i}', {})
                self._apply_font_style(style.font, font_config)

        if 'Code' not in self.doc.styles:
            code_style = self.doc.styles.add_style('Code', WD_STYLE_TYPE.PARAGRAPH)
            code_font = code_style.font
            code_font.name = style_config.get('code', {}).get('name', 'Consolas')
            code_font.size = Pt(style_config.get('code', {}).get('size', 10))

    def _setup_page(self):
        style_config = self.config.get_style_config()
        margins = style_config.get('margins', {})
        sections = self.doc.sections
        for section in sections:
            section.top_margin = Inches(margins.get('top', 1.0))
            section.bottom_margin = Inches(margins.get('bottom', 1.0))
            section.left_margin = Inches(margins.get('left', 1.25))
            section.right_margin = Inches(margins.get('right', 1.25))

    def _apply_font_style(self, font, config: Dict):
        if 'name' in config: font.name = config['name']
        if 'size' in config: font.size = Pt(config['size'])
        if 'color' in config and config['color'].startswith('#'):
            try:
                font.color.rgb = RGBColor.from_string(config['color'][1:])
            except:
                pass
        if 'bold' in config: font.bold = config['bold']
        if 'italic' in config: font.italic = config['italic']

    def parse_markdown_line(self, line: str):
        line = line.rstrip()
        if not line.strip(): return {'type': 'empty'}

        code_match = self.patterns['code_block_placeholder'].match(line)
        if code_match: return {'type': 'code_block', 'index': int(code_match.group(1))}

        math_match = self.patterns['math_block_placeholder'].match(line)
        if math_match: return {'type': 'math_block', 'index': int(math_match.group(1))}

        full_img_match = self.patterns['image'].match(line)
        if full_img_match: return {'type': 'image', 'alt': full_img_match.group(1), 'url': full_img_match.group(2)}

        if self.patterns['table_row'].match(line):
            if self.patterns['table_separator'].match(line): return {'type': 'table_separator'}
            return {'type': 'table_row', 'row': line}

        if self.patterns['horizontal_rule'].match(line): return {'type': 'horizontal_rule'}

        heading_match = self.patterns['heading'].match(line)
        if heading_match: return {'type': 'heading', 'level': len(heading_match.group(1)),
                                  'text': heading_match.group(2)}

        ul_match = self.patterns['unordered_list'].match(line)
        if ul_match: return {'type': 'list', 'ordered': False, 'text': ul_match.group(1)}
        ol_match = self.patterns['ordered_list'].match(line)
        if ol_match: return {'type': 'list', 'ordered': True, 'number': int(ol_match.group(1)),
                             'text': ol_match.group(2)}

        blockquote_match = self.patterns['blockquote'].match(line)
        if blockquote_match: return {'type': 'blockquote', 'text': blockquote_match.group(1)}

        return {'type': 'paragraph', 'text': line}

    def add_element(self, element: Dict, code_blocks: List[Dict] = None):
        etype = element['type']
        if etype == 'heading':
            self._add_heading(element['level'], element['text'])
        elif etype == 'paragraph':
            self._add_paragraph(element['text'], code_blocks)
        elif etype == 'list':
            self._add_list_item(element['text'], element.get('ordered', False), element.get('number', 1))
        elif etype == 'blockquote':
            self._add_blockquote(element['text'])
        elif etype == 'horizontal_rule':
            self._add_horizontal_rule()
        elif etype == 'code_block':
            self._add_code_block_by_index(element['index'], code_blocks)
        elif etype == 'math_block':
            self._add_math_block_by_index(element['index'], code_blocks)
        elif etype == 'image':
            self._add_image(element['alt'], element['url'])
        elif etype == 'table_row':
            self._add_table_row(element['row'])
        elif etype == 'empty':
            if self.in_table: self._create_table()
            self._add_empty_line()

    # === 元素添加逻辑 ===

    def _add_heading(self, level: int, text: str):
        heading = self.doc.add_heading("", level - 1)
        self._process_inline_formatting(heading, text)

    def _add_paragraph(self, text: str, code_blocks: List[Dict] = None):
        if self.in_table: self._create_table()
        if not text.strip(): return

        paragraph = self.doc.add_paragraph()

        # --- 隐式公式检测 (优化版) ---
        is_math_candidate = False
        # 仅当文本中包含数学符号，且不包含 $ 时，才进行猜测
        if '$' not in text:
            # 1. 检测 HTML 标签 (防止 <abbr> 被当做 < )
            if re.search(r'<\/?[a-z][^>]*>', text, re.IGNORECASE):
                is_math_candidate = False
            # 2. 检测 Markdown 分割线 (防止 ----- 被当做 - )
            elif re.match(r'^[-=_*]{3,}$', text.strip()):
                is_math_candidate = False
            # 3. 正向检测：是否包含 LaTeX 命令或数学运算符
            elif '\\' in text:  # 包含反斜杠命令
                is_math_candidate = True
            elif re.search(r'[=><]', text) and self.patterns['looks_like_math'].search(text):
                # 排除普通中文句子 (如果包含大量中文，大概率不是纯公式)
                if not re.search(r'[\u4e00-\u9fa5]{2,}', text):
                    is_math_candidate = True

        if is_math_candidate:
            # 尝试作为纯公式处理
            if self._try_add_as_pure_math_paragraph(paragraph, text):
                return

        self._process_inline_formatting(paragraph, text)

    def _clean_latex(self, latex_code: str) -> str:
        """强化清洗LaTeX代码"""
        cleaned = latex_code
        # 1. 移除换行符
        cleaned = cleaned.replace('\n', ' ').replace('\r', '')
        # 2. 移除包裹符号
        cleaned = cleaned.replace(r'\(', '').replace(r'\)', '')
        cleaned = cleaned.replace(r'\[', '').replace(r'\]', '')
        cleaned = cleaned.replace('$', '')
        # 3. 移除样式命令
        cleaned = cleaned.replace(r'\displaystyle', '')
        # 4. 替换 latex2mathml 不支持的命令
        cleaned = re.sub(r'\\(Big|big)[lr]?', '', cleaned)
        cleaned = re.sub(r'\\frac(\d)(\d)', r'\\frac{\1}{\2}', cleaned)

        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        return cleaned

    def _fix_omml_namespace(self, omml_str: str) -> str:
        """核心修复：为OMML注入命名空间，防止 lxml 解析报错"""
        # 如果没有 xmlns:m 定义，手动注入到根节点
        if 'xmlns:m=' not in omml_str:
            # 尝试在第一个 m:oMath 或 m:oMathPara 处注入
            omml_str = omml_str.replace('<m:oMathPara',
                                        '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"',
                                        1)
            omml_str = omml_str.replace('<m:oMath',
                                        '<m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"',
                                        1)
        return omml_str

    def _try_add_as_pure_math_paragraph(self, paragraph, text) -> bool:
        """尝试将段落作为纯公式处理"""
        cleaned_text = self._clean_latex(text)

        if HAS_LATEX2MATHML and HAS_MATHML2OMML:
            try:
                mathml = latex2mathml.converter.convert(cleaned_text)
                omml = mathml2omml.convert(mathml)
                # 修复命名空间
                omml = self._fix_omml_namespace(omml)

                tree = etree.fromstring(omml)
                paragraph._element.append(tree)
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                return True
            except Exception as e:
                # 转换失败是正常的（比如不是公式），不一定要打印Error，除非是明确的数学块
                pass

        if HAS_MATPLOTLIB:
            try:
                # 隐式检测下，只有确定可以生成的才生成图片
                # 避免把普通文本生成图片
                return self._add_math_image(paragraph, cleaned_text, is_block=True)
            except:
                pass

        return False

    def _add_math_image(self, paragraph, latex_code, is_block=True):
        """生成公式图片"""
        try:
            buf = io.BytesIO()
            fig = plt.figure(figsize=(0.01, 0.01))
            fig.text(0, 0, f"${latex_code}$", fontsize=14)

            try:
                bbox = fig.get_window_extent().transformed(fig.dpi_scale_trans.inverted())
                w, h = bbox.width, bbox.height
            except:
                w, h = 1, 0.2

            fig.set_size_inches(w + 0.2, h + 0.2)
            plt.savefig(buf, format='png', dpi=300, bbox_inches='tight', pad_inches=0.1)
            buf.seek(0)

            paragraph.add_run().add_picture(buf, height=Cm(1.2) if not is_block else None)
            if is_block:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            plt.close(fig)
            return True
        except:
            return False

    def _add_code_block_by_index(self, index: int, code_blocks: List[Dict]):
        if code_blocks and index < len(code_blocks):
            self._add_code_block(code_blocks[index])

    def _add_math_block_by_index(self, index: int, code_blocks: List[Dict]):
        if code_blocks and index < len(code_blocks):
            block = code_blocks[index]
            self._add_math_paragraph(block['code'], is_block=True)

    def _add_code_block(self, block: Dict):
        p = self.doc.add_paragraph()
        self._set_paragraph_shading(p, "F5F5F5")
        self._set_paragraph_border(p)

        lang = block.get('language', 'text')
        if lang and lang != 'text':
            run = p.add_run(f"{lang}\n")
            run.font.size = Pt(8)
            run.font.color.rgb = RGBColor(0x80, 0x80, 0x80)

        run = p.add_run(block['code'])
        run.font.name = 'Consolas'
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(0x24, 0x29, 0x2E)
        p.paragraph_format.left_indent = Pt(10)

    def _add_math_paragraph(self, latex: str, is_block: bool = True):
        p = self.doc.add_paragraph()
        if is_block: p.alignment = WD_ALIGN_PARAGRAPH.CENTER

        cleaned_latex = self._clean_latex(latex)

        success = False
        if HAS_LATEX2MATHML and HAS_MATHML2OMML:
            try:
                mathml = latex2mathml.converter.convert(cleaned_latex)
                omml = mathml2omml.convert(mathml)
                # 修复命名空间
                omml = self._fix_omml_namespace(omml)

                tree = etree.fromstring(omml)
                p._element.append(tree)
                success = True
            except Exception as e:
                print(f"[Math Error] OMML失败: {e}")

        if not success and HAS_MATPLOTLIB:
            try:
                success = self._add_math_image(p, cleaned_latex, is_block)
            except Exception as e:
                print(f"[Math Error] 图片生成失败: {e}")

        if not success:
            run = p.add_run(cleaned_latex)
            run.italic = True
            run.font.name = "Cambria Math"

    def _add_list_item(self, text: str, ordered: bool = False, number: int = 1):
        if self.in_table: self._create_table()
        p = self.doc.add_paragraph(f"{number}. " if ordered else "• ")
        self._process_inline_formatting(p, text)
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.25)

    def _add_blockquote(self, text: str):
        if self.in_table: self._create_table()
        p = self.doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.5)
        p.add_run("❝ ").font.color.rgb = RGBColor(0x80, 0x80, 0x80)
        self._process_inline_formatting(p, text)
        for run in p.runs[1:]: run.italic = True

    def _add_horizontal_rule(self):
        if self.in_table: self._create_table()
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.add_run('─' * 50).font.color.rgb = RGBColor(0xC0, 0xC0, 0xC0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def _add_image(self, alt: str, url: str):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        path = self._download_image(url, alt)
        if path:
            try:
                p.add_run().add_picture(path, width=Inches(5.0))
            except:
                p.add_run(f"[图片格式错误]")
        else:
            p.add_run(f"[图片无法加载: {alt}]")
        if alt: p.add_run(f"\n{alt}").italic = True

    def _add_table_row(self, row_text: str):
        if not self.in_table:
            self.in_table = True
            self.current_table_rows = []
        self.current_table_rows.append([x.strip() for x in row_text.strip('|').split('|')])

    def _create_table(self):
        if not self.current_table_rows: return
        rows = len(self.current_table_rows)
        cols = max(len(r) for r in self.current_table_rows)
        table = self.doc.add_table(rows=rows, cols=cols)
        table.style = 'Table Grid'
        for i, row_data in enumerate(self.current_table_rows):
            for j, val in enumerate(row_data):
                if j < len(table.rows[i].cells):
                    table.rows[i].cells[j].text = val
                    if i == 0: table.rows[i].cells[j].paragraphs[0].runs[0].bold = True
        self.in_table = False
        self.current_table_rows = []

    def _add_empty_line(self):
        self.doc.add_paragraph()

    # === 内联格式处理 ===

    def _process_inline_formatting(self, paragraph, text: str):
        parts = re.split(r'(`[^`]+`)', text)
        for part in parts:
            if part.startswith('`') and part.endswith('`'):
                run = paragraph.add_run(part[1:-1])
                run.font.name = 'Consolas'
                self._set_run_background(run, "F0F0F0")
            else:
                self._process_math_inline(paragraph, part)

    def _process_math_inline(self, paragraph, text):
        parts = re.split(r'(\$[^\$]+\$)', text)
        for part in parts:
            if part.startswith('$') and part.endswith('$') and len(part) > 2:
                latex = part[1:-1]
                self._insert_inline_math(paragraph, latex, part)
            else:
                self._process_basic_formatting(paragraph, part)

    def _insert_inline_math(self, paragraph, latex, fallback_text):
        cleaned = self._clean_latex(latex)
        success = False
        if HAS_LATEX2MATHML and HAS_MATHML2OMML:
            try:
                mathml = latex2mathml.converter.convert(cleaned)
                omml = mathml2omml.convert(mathml)
                # 修复命名空间
                omml = self._fix_omml_namespace(omml)

                tree = etree.fromstring(omml)
                paragraph._element.append(tree)
                success = True
            except:
                pass

        if not success:
            is_ascii = all(ord(c) < 128 for c in cleaned)
            run = paragraph.add_run(cleaned if is_ascii else fallback_text)
            if is_ascii:
                run.italic = True
                run.font.name = "Cambria Math"
                run.font.color.rgb = RGBColor(0x20, 0x20, 0x20)

    def _process_basic_formatting(self, paragraph, text):
        parts = re.split(r'(!\[[^\]]*?\]\([^)]+?\))', text)
        for part in parts:
            if part.startswith('![') and part.endswith(')'):
                match = self.patterns['image'].match(part)
                if match:
                    path = self._download_image(match.group(2), match.group(1))
                    if path: paragraph.add_run().add_picture(path, width=Inches(1.5))
            else:
                sub_parts = re.split(r'(\[[^\]]+?\]\([^)]+?\))', part)
                for sub in sub_parts:
                    if sub.startswith('[') and sub.endswith(')') and '](http' in sub:
                        match = self.patterns['link'].match(sub)
                        if match:
                            run = paragraph.add_run(match.group(1))
                            run.font.color.rgb = RGBColor(0x05, 0x63, 0xC1)
                            run.font.underline = True
                        else:
                            paragraph.add_run(sub)
                    else:
                        bold_parts = re.split(r'(\*\*.+?\*\*)', sub)
                        for b in bold_parts:
                            if b.startswith('**') and b.endswith('**'):
                                paragraph.add_run(b[2:-2]).bold = True
                            else:
                                paragraph.add_run(b)

    def _download_image(self, url: str, alt: str) -> Optional[str]:
        if url in self.downloaded_images: return self.downloaded_images[url]
        try:
            if url.startswith('http'):
                ext = os.path.splitext(urlparse(url).path)[1] or '.jpg'
                with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as f:
                    f.write(requests.get(url, timeout=10).content)
                    self.downloaded_images[url] = f.name
                    return f.name
            elif os.path.exists(url):
                return url
        except:
            pass
        return None

    def _cleanup_temp_images(self):
        for p in self.downloaded_images.values():
            try:
                os.unlink(p)
            except:
                pass

    # === XML底层 ===
    def _set_paragraph_shading(self, p, color):
        shd = OxmlElement('w:shd')
        shd.set(qn('w:val'), 'clear')
        shd.set(qn('w:color'), 'auto')
        shd.set(qn('w:fill'), color)
        p.paragraph_format.element.get_or_add_pPr().append(shd)

    def _set_paragraph_border(self, p):
        pPr = p.paragraph_format.element.get_or_add_pPr()
        pbdr = OxmlElement('w:pBdr')
        for s in ['top', 'left', 'bottom', 'right']:
            b = OxmlElement(f'w:{s}')
            b.set(qn('w:val'), 'single')
            b.set(qn('w:sz'), '4')
            b.set(qn('w:space'), '1')
            b.set(qn('w:color'), 'D0D0D0')
            pbdr.append(b)
        pPr.append(pbdr)

    def _set_run_background(self, run, color):
        rPr = run._element.get_or_add_rPr()
        shd = OxmlElement('w:shd')
        shd.set(qn('w:val'), 'clear')
        shd.set(qn('w:fill'), color)
        rPr.append(shd)

    def convert(self, markdown_text: str, output_path: str, code_blocks: List[Dict] = None) -> bool:
        try:
            if not self.init_document(): return False
            lines = markdown_text.split('\n')
            for line in lines:
                element = self.parse_markdown_line(line)
                if element['type'] not in ['table_row', 'table_separator'] and self.in_table:
                    self._create_table()
                self.add_element(element, code_blocks)
            if self.in_table: self._create_table()
            self.doc.save(output_path)
            self._cleanup_temp_images()
            return True
        except Exception as e:
            print(f"转换失败: {e}")
            import traceback
            traceback.print_exc()
            return False