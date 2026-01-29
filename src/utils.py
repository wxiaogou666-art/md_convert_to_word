"""
通用工具模块 - 各种工具函数和辅助类
"""
import logging
import sys
import time
from datetime import datetime
from typing import Optional, Any, Dict, List
from pathlib import Path
import hashlib
import re

# 全局日志记录器
_logger: Optional[logging.Logger] = None


def setup_logger(verbose: bool = False, log_file: Optional[str] = None):
    """设置日志记录器"""
    global _logger

    if _logger is not None:
        return _logger

    _logger = logging.getLogger('md_to_docx')
    _logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    # 清除现有处理器
    _logger.handlers.clear()

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_level = logging.DEBUG if verbose else logging.INFO
    console_handler.setLevel(console_level)

    # 文件处理器（如果指定了日志文件）
    if log_file:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)
        _logger.addHandler(file_handler)

    # 控制台格式
    console_formatter = logging.Formatter(
        '%(levelname)s: %(message)s' if verbose else '%(message)s'
    )
    console_handler.setFormatter(console_formatter)
    _logger.addHandler(console_handler)

    return _logger


def get_logger():
    """获取日志记录器"""
    global _logger
    if _logger is None:
        setup_logger()
    return _logger


class Timer:
    """计时器类"""

    def __init__(self):
        self.start_time = time.time()
        self.checkpoints = []

    def elapsed(self) -> float:
        """获取经过的时间（秒）"""
        return time.time() - self.start_time

    def checkpoint(self, name: str = ""):
        """记录检查点"""
        elapsed = self.elapsed()
        self.checkpoints.append({
            'name': name,
            'time': elapsed,
            'timestamp': datetime.now().isoformat()
        })
        return elapsed

    def get_report(self) -> str:
        """生成时间报告"""
        report = [f"总耗时: {self.elapsed():.2f}s"]
        if self.checkpoints:
            report.append("检查点:")
            for i, cp in enumerate(self.checkpoints):
                report.append(f"  {i + 1}. {cp['name']}: {cp['time']:.2f}s")
        return '\n'.join(report)


def sanitize_filename(filename: str, max_length: int = 255) -> str:
    """清理文件名，移除非法字符"""
    # 移除非法字符
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # 移除控制字符
    filename = ''.join(char for char in filename if ord(char) >= 32)
    # 限制长度
    if len(filename) > max_length:
        name, ext = os.path.splitext(filename)
        filename = name[:max_length - len(ext)] + ext
    return filename


def calculate_md5(file_path: str) -> Optional[str]:
    """计算文件的MD5哈希值"""
    try:
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception:
        return None


def human_readable_size(size_bytes: int) -> str:
    """将字节数转换为易读的格式"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f} PB"


def validate_email(email: str) -> bool:
    """验证邮箱格式"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def validate_url(url: str) -> bool:
    """验证URL格式"""
    pattern = r'^https?://[^\s/$.?#].[^\s]*$'
    return re.match(pattern, url) is not None


class ProgressBar:
    """进度条类"""

    def __init__(self, total: int, width: int = 50):
        self.total = total
        self.width = width
        self.current = 0
        self.start_time = time.time()

    def update(self, increment: int = 1):
        """更新进度"""
        self.current += increment
        self.current = min(self.current, self.total)

    def show(self):
        """显示进度条"""
        percent = self.current / self.total
        filled = int(self.width * percent)
        bar = '█' * filled + '░' * (self.width - filled)

        elapsed = time.time() - self.start_time
        if self.current > 0:
            speed = self.current / elapsed
            eta = (self.total - self.current) / speed if speed > 0 else 0
            eta_str = f"ETA: {eta:.1f}s"
        else:
            eta_str = "ETA: --"

        sys.stdout.write(f'\r[{bar}] {percent:.1%} ({self.current}/{self.total}) {eta_str}')
        sys.stdout.flush()

    def finish(self):
        """完成进度条"""
        self.current = self.total
        self.show()
        sys.stdout.write('\n')


def chunk_list(lst: List[Any], chunk_size: int) -> List[List[Any]]:
    """将列表分块"""
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]


def flatten_list(nested_list: List[List[Any]]) -> List[Any]:
    """展平嵌套列表"""
    return [item for sublist in nested_list for item in sublist]


def retry(max_attempts: int = 3, delay: float = 1.0, exceptions: tuple = (Exception,)):
    """重试装饰器"""

    def decorator(func):
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        time.sleep(delay * (attempt + 1))
                    else:
                        raise last_exception
            return func(*args, **kwargs)

        return wrapper

    return decorator


def singleton(cls):
    """单例装饰器"""
    instances = {}

    def wrapper(*args, **kwargs):
        if cls not in instances:
            instances[cls] = cls(*args, **kwargs)
        return instances[cls]

    return wrapper