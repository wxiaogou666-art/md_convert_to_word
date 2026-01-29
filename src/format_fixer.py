#数学公式、表格等格式修复函数

"""
格式修复模块 - 修复转换后的Word文档格式
"""
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.style import WD_STYLE_TYPE
from typing import List, Dict, Optional
import re


class DocumentFormatter:
    def __init__(self, config):
        self.config = config

    def fix_format(self, docx_path: str) -> bool:
        """修复文档格式"""
        try:
            doc = Document(docx_path)

            # 应用修复步骤
            self._fix_headings(doc)
            self._fix_paragraph_spacing(doc)
            self._fix_list_formatting(doc)
            self._fix_tables(doc)
            self._fix_images(doc)
            self._fix_hyperlinks(doc)
            self._apply_style_template(doc)

            doc.save(docx_path)
            return True
        except Exception as e:
            print(f"格式修复失败: {e}")
            return False

    def _fix_headings(self, doc: Document):
        """修复标题格式"""
        style_config = self.config.get_style_config()

        # 修复各级标题
        for i in range(1, 7):
            style_name = f"Heading {i}"
            if style_name in doc.styles:
                style = doc.styles[style_name]
                font_config = style_config.get(f'heading{i}', {})

                if font_config:
                    font = style.font
                    if 'name' in font_config:
                        font.name = font_config['name']
                    if 'size' in font_config:
                        font.size = Pt(font_config['size'])
                    if 'bold' in font_config:
                        font.bold = font_config['bold']
                    if 'color' in font_config and font_config['color'].startswith('#'):
                        try:
                            font.color.rgb = RGBColor.from_string(font_config['color'][1:])
                        except:
                            pass

        # 确保标题有适当的间距
        for paragraph in doc.paragraphs:
            if paragraph.style.name.startswith('Heading'):
                paragraph.paragraph_format.space_before = Pt(12)
                paragraph.paragraph_format.space_after = Pt(6)

    def _fix_paragraph_spacing(self, doc: Document):
        """修复段落间距"""
        style_config = self.config.get_style_config()
        line_spacing = style_config.get('line_spacing', 1.25)

        for paragraph in doc.paragraphs:
            # 跳过标题
            if paragraph.style.name.startswith('Heading'):
                continue

            # 设置行间距
            paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
            paragraph.paragraph_format.line_spacing = line_spacing

            # 设置段前段后间距
            if paragraph.style.name == 'Normal':
                paragraph.paragraph_format.space_after = Pt(6)

    def _fix_list_formatting(self, doc: Document):
        """修复列表格式"""
        list_level = 0
        in_list = False

        for paragraph in doc.paragraphs:
            # 检测列表项（简单检测）
            text = paragraph.text.strip()
            if text.startswith(('•', '-', '*', '◦')) or re.match(r'^\d+\.', text):
                if not in_list:
                    list_level += 1
                    in_list = True

                # 调整缩进
                paragraph.paragraph_format.left_indent = Inches(0.25 * list_level)
                paragraph.paragraph_format.first_line_indent = Inches(-0.25)
            else:
                in_list = False
                list_level = 0

    def _fix_tables(self, doc: Document):
        """修复表格格式"""
        table_style = self.config.get('conversion.table_style', 'Table Grid')

        for table in doc.tables:
            # 应用表格样式
            try:
                table.style = table_style
            except:
                # 如果样式不存在，使用默认样式
                pass

            # 确保表格宽度适合页面
            table.autofit = False
            table.allow_autofit = False

            # 设置表格属性
            for row in table.rows:
                row.height_rule = 1  # 至少一行高度

    def _fix_images(self, doc: Document):
        """修复图片格式"""
        max_width = self.config.get('conversion.image_max_width', 6.0)

        for shape in doc.inline_shapes:
            if shape.type == 3:  # 图片类型
                # 调整图片大小
                original_width = shape.width
                original_height = shape.height

                # 如果宽度超过最大值，等比例缩放
                if shape.width.inches > max_width:
                    ratio = max_width / shape.width.inches
                    new_width = Inches(max_width)
                    new_height = Inches(shape.height.inches * ratio)

                    shape.width = new_width
                    shape.height = new_height

                # 居中图片
                paragraph = shape.anchor.paragraph
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def _fix_hyperlinks(self, doc: Document):
        """修复超链接格式（安全的版本）"""
        try:
            for paragraph in doc.paragraphs:
                for run in paragraph.runs:
                    # 检查文本中是否包含超链接特征
                    if 'http://' in run.text or 'https://' in run.text:
                        # 设置超链接样式
                        run.font.color.rgb = RGBColor(0x00, 0x00, 0xFF)  # 蓝色
                        run.font.underline = True
        except Exception as e:
            # 静默处理错误，不影响主要功能
            print(f"修复超链接时出错（可忽略）: {e}")

    def _apply_style_template(self, doc: Document):
        """应用样式模板"""
        style_config = self.config.get_style_config()

        # 创建或更新正文样式
        if 'Normal' in doc.styles:
            normal_style = doc.styles['Normal']
            if 'body' in style_config:
                body_config = style_config['body']
                font = normal_style.font

                if 'name' in body_config:
                    font.name = body_config['name']
                if 'size' in body_config:
                    font.size = Pt(body_config['size'])

        # 创建代码样式
        if 'Code' not in doc.styles:
            code_style = doc.styles.add_style('Code', WD_STYLE_TYPE.PARAGRAPH)
            code_font = code_style.font
            if 'code' in style_config:
                code_config = style_config['code']
                if 'name' in code_config:
                    code_font.name = code_config['name']
                if 'size' in code_config:
                    code_font.size = Pt(code_config['size'])
            else:
                code_font.name = 'Consolas'
                code_font.size = Pt(10)

            # 代码背景色
            code_style.paragraph_format.shading.background.fill_color = RGBColor(0xF5, 0xF5, 0xF5)