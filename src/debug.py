# debug_imports.py
import sys
import traceback

# 模拟 main.py 的导入过程
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

src_path = current_dir / 'src'
if src_path.exists():
    sys.path.insert(0, str(src_path))

print("尝试导入模块...")

# 逐一导入每个模块，找出问题所在
modules_to_import = [
    'src.config',
    'src.file_ops',
    'src.converters',
    'src.format_fixer',
    'src.utils',
    'src.code_block',
    'src.pandoc_utils',
    'src.image_processor'
]

for module_name in modules_to_import:
    try:
        print(f"\n尝试导入 {module_name}...")
        __import__(module_name)
        print(f"✓ {module_name} 导入成功")
    except ImportError as e:
        print(f"✗ {module_name} 导入失败: {e}")
        print("详细错误:")
        traceback.print_exc()