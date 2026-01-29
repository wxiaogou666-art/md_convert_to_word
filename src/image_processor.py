"""
图片处理模块
"""
import os
import re
import requests
import tempfile
from pathlib import Path
from urllib.parse import urlparse
from typing import Optional, Dict, List


class ImageProcessor:
    def __init__(self, config):
        self.config = config
        self.downloaded_images = {}
        self.image_cache_dir = None
        self._setup_cache_dir()

    def _setup_cache_dir(self):
        """设置图片缓存目录"""
        cache_dir = self.config.get('paths.images_dir', 'images')
        self.image_cache_dir = Path(cache_dir)
        self.image_cache_dir.mkdir(exist_ok=True)

    def extract_image_urls(self, markdown_text: str) -> List[Dict]:
        """从Markdown文本中提取图片URL"""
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

    def process_image_url(self, url: str, alt_text: str = "") -> Optional[str]:
        """处理图片URL，返回本地路径"""
        # 检查缓存
        if url in self.downloaded_images:
            return self.downloaded_images[url]

        parsed = urlparse(url)

        # 本地文件
        if not parsed.scheme or parsed.scheme == 'file':
            local_path = Path(parsed.path if parsed.path else url)
            if local_path.exists():
                self.downloaded_images[url] = str(local_path)
                return str(local_path)
            return None

        # 数据URL（base64编码）
        elif parsed.scheme == 'data':
            # 处理data:image/png;base64,...格式
            try:
                import base64
                from io import BytesIO

                # 提取base64数据
                match = re.match(r'data:image/(\w+);base64,(.+)', url)
                if match:
                    ext = match.group(1)
                    data = match.group(2)

                    # 解码并保存
                    image_data = base64.b64decode(data)
                    with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{ext}') as f:
                        f.write(image_data)
                        temp_path = f.name

                    self.downloaded_images[url] = temp_path
                    return temp_path
            except Exception as e:
                print(f"处理data URL失败: {e}")
            return None

        # 网络图片
        elif parsed.scheme in ['http', 'https']:
            if not self.config.get('conversion.download_network_images', True):
                print(f"跳过网络图片下载: {url}")
                return None

            try:
                # 生成缓存文件名
                filename = self._generate_cache_filename(url, alt_text)
                cache_path = self.image_cache_dir / filename

                # 如果缓存存在，直接使用
                if cache_path.exists():
                    self.downloaded_images[url] = str(cache_path)
                    return str(cache_path)

                # 下载图片
                print(f"下载图片: {url}")
                response = requests.get(url, timeout=10, stream=True)
                if response.status_code == 200:
                    # 保存到缓存
                    with open(cache_path, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)

                    self.downloaded_images[url] = str(cache_path)
                    return str(cache_path)
                else:
                    print(f"下载失败，状态码: {response.status_code}")
            except Exception as e:
                print(f"下载图片失败: {e}")
            return None

        return None

    def _generate_cache_filename(self, url: str, alt_text: str) -> str:
        """生成缓存文件名"""
        import hashlib

        # 使用URL和alt_text生成哈希
        content = f"{url}{alt_text}".encode('utf-8')
        hash_obj = hashlib.md5(content)
        hash_str = hash_obj.hexdigest()[:8]

        # 从URL提取扩展名
        parsed = urlparse(url)
        path = parsed.path
        ext = os.path.splitext(path)[1]

        if not ext or ext not in ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp']:
            ext = '.jpg'  # 默认扩展名

        return f"img_{hash_str}{ext}"

    def cleanup_temp_files(self):
        """清理临时文件"""
        import tempfile
        for url, path in self.downloaded_images.items():
            try:
                if os.path.exists(path) and tempfile.gettempdir() in path:
                    os.unlink(path)
            except:
                pass