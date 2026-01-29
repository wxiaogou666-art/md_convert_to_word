"""
主程序入口 - 命令行界面和程序调度
"""
import sys
import argparse
from pathlib import Path
import traceback

# 添加当前目录到Python路径
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

# 添加src目录到Python路径
src_path = current_dir / 'src'
if src_path.exists():
    sys.path.insert(0, str(src_path))

# --- 核心修复 1: 完善基础依赖检查 ---
try:
    # 这里的导入会触发 src/__init__.py。
    # 如果 src/__init__.py 还是全量导入，这里依然可能因为缺少 requests 报错。
    # 所以我们在下面的 except 中明确提示了 requests。
    from src.utils import setup_logger, get_logger, Timer
except ImportError as e:
    print(f"启动失败: {e}")
    print("\n--- 环境检查 ---")
    print("检测到缺少必要依赖，请在终端执行以下命令安装：")
    print("pip install python-docx PyYAML requests")  # 添加了 requests
    print("\n如果需要使用 Pandoc 功能，还需要安装：")
    print("pip install pypandoc")
    sys.exit(1)

# 设置日志以便后续使用
setup_logger()
logger = get_logger()


def import_module_safe(module_name, class_name=None):
    """安全导入模块，处理可能的依赖缺失"""
    try:
        module = __import__(module_name, fromlist=[class_name] if class_name else [])
        if class_name:
            return getattr(module, class_name)
        return module
    except ImportError as e:
        logger.warning(f"无法导入模块 {module_name}: {e}")
        return None


# 尝试导入配置模块
Config = import_module_safe('src.config', 'Config')
if not Config:
    try:
        import config

        Config = config.Config
    except ImportError:
        logger.error("无法导入 Config 模块，请检查 src/config.py 是否存在")
        sys.exit(1)

# 动态加载核心模块
modules_to_load = [
    ('src.file_ops', 'FileHandler'),
    ('src.converters', 'MarkdownToDocxConverter'),
    ('src.format_fixer', 'DocumentFormatter'),
    ('src.code_block', 'CodeBlockProcessor'),
]

loaded_modules = {}
for module_name, class_name in modules_to_load:
    cls = import_module_safe(module_name, class_name)
    if cls:
        loaded_modules[class_name] = cls
    else:
        logger.error(f"核心模块缺失: {class_name} ({module_name})")
        sys.exit(1)

# 可选功能模块
PandocConverter = import_module_safe('src.pandoc_utils', 'PandocConverter')
HAS_PANDOC = PandocConverter is not None


def parse_arguments():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description='Markdown转Word文档转换器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例：
  python main.py input.md
  python main.py input.md -o output.docx
  python main.py input.md --style academic
        """
    )

    # --- 核心修复 2: 修复 argparse 冲突 ---
    # 将位置参数 'output' 改名为 'output_path'，避免与 '-o' 逻辑混淆
    parser.add_argument('input', nargs='?', help='输入的Markdown文件路径')
    # 移除第二个位置参数，统一强制使用 -o 指定输出，或者默认同名
    # 如果想保留位置参数作为输出，不要和 -o 混用，或者在逻辑里手动处理

    parser.add_argument('-o', '--output', dest='output_file', help='指定输出的Word文档路径')
    parser.add_argument('-c', '--config', default='config.yaml', help='配置文件路径')
    parser.add_argument('-s', '--style', choices=['academic', 'business', 'simple'],
                        default='simple', help='文档样式模板')

    if HAS_PANDOC:
        parser.add_argument('--use-pandoc', action='store_true', help='使用pandoc引擎')

    parser.add_argument('--no-format-fix', action='store_true', help='跳过格式修复')
    parser.add_argument('-v', '--verbose', action='store_true', help='详细输出')
    parser.add_argument('--dry-run', action='store_true', help='试运行，不生成文件')

    return parser.parse_args()


def \
        main():
    """主函数"""
    args = parse_arguments()

    # 处理 Pandoc 选项检查
    if hasattr(args, 'use_pandoc') and args.use_pandoc and not HAS_PANDOC:
        logger.error("尝试使用 --use-pandoc，但未检测到 pypandoc 模块或 pandoc 软件。")
        return 1

    # === 交互模式 ===
    if not args.input:
        print("=== Markdown转Word转换器 ===")
        user_input = input("请输入Markdown文件路径 (例如: examples/test.md): ").strip()
        if not user_input:
            logger.error("未提供输入文件。")
            return 1
        args.input = user_input

        # 交互模式下询问输出
        if not args.output_file:
            default_out = Path(args.input).with_suffix('.docx')
            out_input = input(f"请输入输出路径 (默认: {default_out}): ").strip()
            if out_input:
                args.output_file = out_input

    # === 路径处理 ===
    input_path = Path(args.input)
    if not input_path.exists():
        logger.error(f"输入文件不存在: {input_path}")
        return 1

    if args.output_file:
        output_path = Path(args.output_file)
    else:
        output_path = input_path.with_suffix('.docx')

    # 设置日志级别
    setup_logger(verbose=args.verbose)

    # 开始转换
    timer = Timer()
    try:
        # 加载配置
        config = Config(args.config)
        config.set_style(args.style)

        logger.info(f"转换任务: {input_path.name} -> {output_path.name}")

        # 读取文件
        file_handler = loaded_modules['FileHandler']()
        content = file_handler.read_file(str(input_path))
        if not content:
            logger.error("文件内容为空或读取失败")
            return 1

        result = False
        # 分支：Pandoc 模式
        if hasattr(args, 'use_pandoc') and args.use_pandoc and HAS_PANDOC:
            logger.info("使用引擎: Pandoc")
            converter = PandocConverter(config)
            result = converter.convert_file(str(input_path), str(output_path))

        # 分支：原生 Python 模式
        else:
            logger.info("使用引擎: Python-Docx (原生)")
            converter = loaded_modules['MarkdownToDocxConverter'](config)
            code_processor = loaded_modules['CodeBlockProcessor'](config)

            # 预处理
            processed_content, code_blocks = code_processor.process(content)
            # 转换
            result = converter.convert(processed_content, output_path, code_blocks)
            # 修复格式
            if result and not args.no_format_fix:
                formatter = loaded_modules['DocumentFormatter'](config)
                formatter.fix_format(output_path)

        if result:
            logger.info(f"✅ 转换成功! 耗时: {timer.elapsed():.2f}s")
            return 0
        else:
            logger.error("❌ 转换失败")
            return 1

    except KeyboardInterrupt:
        print("\n用户取消操作")
        return 130
    except Exception as e:
        logger.error(f"发生未预期的错误: {e}")
        if args.verbose:
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())