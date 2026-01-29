#Pandoc版本检查等工具函数

"""
Pandoc集成模块 - 使用pandoc进行转换（如果可用）
"""
import subprocess
import tempfile
import os
import shutil
from pathlib import Path
from typing import Optional, Tuple, List
import json


class PandocConverter:
    def __init__(self, config):
        self.config = config
        self.pandoc_path = self._find_pandoc()

    def _find_pandoc(self) -> Optional[str]:
        """查找pandoc可执行文件"""
        # 检查环境变量
        for path in os.environ.get('PATH', '').split(os.pathsep):
            pandoc_path = Path(path) / 'pandoc'
            if pandoc_path.exists():
                return str(pandoc_path)

        # 检查常见位置
        common_paths = [
            '/usr/local/bin/pandoc',
            '/usr/bin/pandoc',
            '/opt/homebrew/bin/pandoc',
            'C:\\Program Files\\Pandoc\\pandoc.exe',
        ]

        for path in common_paths:
            if Path(path).exists():
                return path

        return None

    def is_available(self) -> bool:
        """检查pandoc是否可用"""
        if not self.pandoc_path:
            return False

        try:
            result = subprocess.run(
                [self.pandoc_path, '--version'],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.returncode == 0
        except Exception:
            return False

    def get_version(self) -> Optional[str]:
        """获取pandoc版本"""
        try:
            result = subprocess.run(
                [self.pandoc_path, '--version'],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                if lines:
                    return lines[0].strip()
        except Exception:
            pass
        return None

    def convert_text(self, markdown_text: str, output_path: str,
                     extra_args: List[str] = None) -> Tuple[bool, str]:
        """转换Markdown文本"""
        if not self.is_available():
            return False, "Pandoc不可用"

        try:
            # 创建临时文件
            with tempfile.NamedTemporaryFile(mode='w', suffix='.md',
                                             delete=False, encoding='utf-8') as f:
                f.write(markdown_text)
                temp_md = f.name

            # 构建命令
            cmd = [
                self.pandoc_path,
                temp_md,
                '-o', output_path,
                '--from', 'markdown',
                '--to', 'docx',
            ]

            # 添加额外参数
            if extra_args:
                cmd.extend(extra_args)

            # 添加样式参数
            style_config = self.config.get_style_config()
            if 'reference_docx' in style_config:
                cmd.extend(['--reference-doc', style_config['reference_docx']])

            # 执行转换
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )

            # 清理临时文件
            os.unlink(temp_md)

            if result.returncode == 0:
                return True, "转换成功"
            else:
                return False, f"Pandoc错误: {result.stderr}"

        except subprocess.TimeoutExpired:
            return False, "转换超时"
        except Exception as e:
            return False, f"转换失败: {e}"

    def convert_file(self, input_path: str, output_path: str,
                     extra_args: List[str] = None) -> bool:
        """转换文件"""
        if not self.is_available():
            print("Pandoc不可用，请安装pandoc或使用Python转换器")
            return False

        try:
            # 构建基本命令
            cmd = [
                self.pandoc_path,
                input_path,
                '-o', output_path,
                '--from', 'markdown',
                '--to', 'docx',
            ]

            # 添加额外参数
            if extra_args:
                cmd.extend(extra_args)

            # 添加自定义参数
            cmd.extend([
                '--highlight-style', 'pygments',
                '--toc',  # 生成目录
                '--toc-depth', '3',
            ])

            # 执行转换
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60
            )

            if result.returncode == 0:
                print(f"使用pandoc转换成功: {output_path}")
                return True
            else:
                print(f"Pandoc转换失败: {result.stderr}")
                return False

        except Exception as e:
            print(f"转换失败: {e}")
            return False

    def get_supported_formats(self) -> Dict[str, List[str]]:
        """获取支持的输入输出格式"""
        if not self.is_available():
            return {}

        try:
            result = subprocess.run(
                [self.pandoc_path, '--list-input-formats'],
                capture_output=True,
                text=True,
                timeout=5
            )

            input_formats = []
            if result.returncode == 0:
                input_formats = [f.strip() for f in result.stdout.strip().split('\n')
                                 if f.strip() and not f.startswith('-')]

            result = subprocess.run(
                [self.pandoc_path, '--list-output-formats'],
                capture_output=True,
                text=True,
                timeout=5
            )

            output_formats = []
            if result.returncode == 0:
                output_formats = [f.strip() for f in result.stdout.strip().split('\n')
                                  if f.strip() and not f.startswith('-')]

            return {
                'input': input_formats,
                'output': output_formats
            }
        except Exception:
            return {}