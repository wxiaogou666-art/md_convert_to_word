#文件操作相关函数（如路径检查）

"""
文件操作模块 - 处理文件读写和路径管理
"""
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional, List, Tuple, Any
import mimetypes


class FileHandler:
    def __init__(self):
        self.supported_extensions = {'.md', '.markdown', '.txt'}
        self.output_extensions = {'.docx', '.doc'}

    def read_file(self, file_path: str, encoding: str = 'utf-8') -> Optional[str]:
        """读取文件内容"""
        try:
            path = Path(file_path)
            if not path.exists():
                print(f"文件不存在: {file_path}")
                return None

            with open(file_path, 'r', encoding=encoding) as f:
                return f.read()
        except UnicodeDecodeError:
            # 尝试其他编码
            try:
                with open(file_path, 'r', encoding='gbk') as f:
                    return f.read()
            except Exception as e:
                print(f"无法解码文件 {file_path}: {e}")
                return None
        except Exception as e:
            print(f"读取文件失败: {e}")
            return None

    def write_file(self, content: str, file_path: str, encoding: str = 'utf-8') -> bool:
        """写入文件"""
        try:
            # 确保目录存在
            path = Path(file_path)
            path.parent.mkdir(parents=True, exist_ok=True)

            with open(file_path, 'w', encoding=encoding) as f:
                f.write(content)
            return True
        except Exception as e:
            print(f"写入文件失败: {e}")
            return False

    def validate_input_file(self, file_path: str) -> Tuple[bool, str]:
        """验证输入文件"""
        path = Path(file_path)

        if not path.exists():
            return False, f"文件不存在: {file_path}"

        if not path.is_file():
            return False, f"不是文件: {file_path}"

        suffix = path.suffix.lower()
        if suffix not in self.supported_extensions:
            return False, f"不支持的文件格式: {suffix}"

        # 检查文件大小（限制为10MB）
        if path.stat().st_size > 10 * 1024 * 1024:
            return False, f"文件过大（超过10MB）"

        return True, "文件验证通过"

    def validate_output_path(self, file_path: str, overwrite: bool = False) -> Tuple[bool, str]:
        """验证输出路径"""
        path = Path(file_path)

        # 检查目录是否可写
        parent = path.parent
        if parent and not parent.exists():
            try:
                parent.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                return False, f"无法创建目录: {e}"

        # 检查文件是否已存在
        if path.exists() and not overwrite:
            return False, f"文件已存在: {file_path}"

        # 检查扩展名
        suffix = path.suffix.lower()
        if suffix not in self.output_extensions:
            print(f"警告: 输出文件扩展名{suffix}不是推荐的.docx或.doc")

        return True, "输出路径验证通过"

    def create_temp_file(self, suffix: str = '.md') -> str:
        """创建临时文件"""
        temp_file = tempfile.NamedTemporaryFile(
            suffix=suffix,
            delete=False,
            encoding='utf-8'
        )
        temp_file.close()
        return temp_file.name

    def cleanup_temp_files(self, file_paths: List[str]):
        """清理临时文件"""
        for file_path in file_paths:
            try:
                if Path(file_path).exists():
                    Path(file_path).unlink()
            except Exception:
                pass

    def copy_images(self, source_dir: str, target_dir: str,
                    image_paths: List[str]) -> List[str]:
        """复制图片文件到目标目录"""
        copied_paths = []

        target_path = Path(target_dir)
        target_path.mkdir(exist_ok=True)

        for img_path in image_paths:
            try:
                source_path = Path(source_dir) / img_path
                if source_path.exists():
                    # 保持相对路径结构
                    target_img_path = target_path / img_path
                    target_img_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source_path, target_img_path)
                    copied_paths.append(str(target_img_path))
            except Exception as e:
                print(f"复制图片失败 {img_path}: {e}")

        return copied_paths

    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """获取文件信息"""
        path = Path(file_path)
        if not path.exists():
            return {}

        stat = path.stat()
        mime_type, _ = mimetypes.guess_type(file_path)

        return {
            'path': str(path.absolute()),
            'name': path.name,
            'size': stat.st_size,
            'size_human': self._format_size(stat.st_size),
            'modified': stat.st_mtime,
            'created': stat.st_ctime,
            'type': mime_type or 'unknown'
        }

    def _format_size(self, size_bytes: int) -> str:
        """格式化文件大小"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} TB"