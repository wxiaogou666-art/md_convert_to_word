#配置文件，存放路径、模板名等常量

"""
配置管理模块 - 管理程序配置和样式
"""
import yaml
import json
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, field, asdict


@dataclass
class FontConfig:
    """字体配置"""
    name: str = "宋体"
    size: int = 11
    color: str = "#000000"
    bold: bool = False
    italic: bool = False


@dataclass
class StyleConfig:
    """样式配置"""
    name: str
    title_font: FontConfig
    heading_fonts: Dict[int, FontConfig]
    body_font: FontConfig
    code_font: FontConfig
    margins: Dict[str, float]  # top, bottom, left, right in inches
    line_spacing: float = 1.5


class Config:
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path
        self.default_config = self._get_default_config()
        self.user_config = {}
        self.current_style = None

        if config_path and Path(config_path).exists():
            self.load_config(config_path)

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'styles': {
                'academic': {
                    'title_font': {'name': 'Times New Roman', 'size': 16, 'bold': True},
                    'heading1': {'name': 'Times New Roman', 'size': 14, 'bold': True},
                    'heading2': {'name': 'Times New Roman', 'size': 13, 'bold': True},
                    'body': {'name': 'Times New Roman', 'size': 12},
                    'code': {'name': 'Consolas', 'size': 10},
                    'margins': {'top': 1.0, 'bottom': 1.0, 'left': 1.25, 'right': 1.25},
                    'line_spacing': 1.5
                },
                'business': {
                    'title_font': {'name': 'Calibri', 'size': 18, 'bold': True},
                    'heading1': {'name': 'Calibri', 'size': 16, 'bold': True, 'color': '#2E74B5'},
                    'body': {'name': 'Calibri', 'size': 11},
                    'margins': {'top': 0.75, 'bottom': 0.75, 'left': 1.0, 'right': 1.0},
                    'line_spacing': 1.15
                },
                'simple': {
                    'title_font': {'name': '微软雅黑', 'size': 16, 'bold': True},
                    'body': {'name': '微软雅黑', 'size': 10.5},
                    'margins': {'top': 1.0, 'bottom': 1.0, 'left': 1.0, 'right': 1.0},
                    'line_spacing': 1.25
                }
            },
            'conversion': {
                'auto_number_headings': True,
                'preserve_toc': True,
                'convert_images': True,
                'image_max_width': 6.0,  # inches
                'download_network_images': True,  # 是否下载网络图片
                'table_style': 'Light Grid'
            },
            'paths': {
                'template_dir': 'templates',
                'output_dir': 'output',
                'temp_dir': 'temp',
                'images_dir': 'images'  # 图片存储目录
            }
        }

    def load_config(self, config_path: str):
        """加载配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                if config_path.endswith('.yaml') or config_path.endswith('.yml'):
                    self.user_config = yaml.safe_load(f)
                elif config_path.endswith('.json'):
                    self.user_config = json.load(f)
        except Exception as e:
            print(f"加载配置文件失败: {e}")

    def set_style(self, style_name: str):
        """设置当前样式"""
        if style_name in self.default_config['styles']:
            self.current_style = style_name

    def get(self, key: str, default=None):
        """获取配置值，支持点分隔符"""
        keys = key.split('.')
        value = self.user_config

        # 先在用户配置中查找
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                # 回退到默认配置
                value = self.default_config
                for k in keys:
                    if isinstance(value, dict) and k in value:
                        value = value[k]
                    else:
                        return default
                break

        return value

    def get_style_config(self, style_name: Optional[str] = None) -> Dict[str, Any]:
        """获取样式配置"""
        style = style_name or self.current_style or 'simple'
        return self.default_config['styles'].get(style, {})

    def save_config(self, output_path: str):
        """保存配置到文件"""
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                if output_path.endswith('.yaml') or output_path.endswith('.yml'):
                    yaml.dump(self.user_config, f, allow_unicode=True)
                elif output_path.endswith('.json'):
                    json.dump(self.user_config, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"保存配置失败: {e}")
            return False