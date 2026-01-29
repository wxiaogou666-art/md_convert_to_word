"""
Markdown to Word Converter Package
保持精简，避免在此处全量导入导致依赖地狱。
"""

__version__ = "1.0.0"

# 仅导入最基础、无外部依赖的组件
from .utils import setup_logger, get_logger

# 其他重依赖组件（如 Converter, ImageProcessor）不要在这里导入
# 让 main.py 或使用者根据需要显式导入