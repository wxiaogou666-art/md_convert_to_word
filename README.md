# Markdown 转 Word 转换器 (Markdown to Docx Converter)

这是一个功能强大的 Python 工具，旨在将 Markdown 文件智能转换为格式精美的 Microsoft Word (`.docx`) 文档。

本项目采用模块化设计，不仅支持基础的 Markdown 语法，还针对 **数学公式（LaTeX）**、**代码块高亮**、**网络图片** 以及 **学术文档排版** 进行了深度优化。

## ✨ 功能特性

### 🚀 核心功能
* **双引擎支持**：
    * **原生 Python 引擎（默认）**：基于 `python-docx`，无需安装 Pandoc 即可运行，支持深度样式定制。
    * **Pandoc 引擎（可选）**：集成了 Pandoc 接口，为需要极高兼容性的场景提供支持。
* **强大的数学公式支持**：
    * 完美支持 LaTeX 语法（`$E=mc^2$` 或 `$$...$$`）。
    * **原生 Word 公式**：利用 `mathml2omml` 将 LaTeX 转换为 Word 原生可编辑公式 (OMML)。
    * **智能兜底机制**：如果公式转换失败（如语法过于复杂），自动调用 `Matplotlib` 生成高清图片插入文档，确保内容不丢失。
    * **隐式公式识别**：智能识别不带 `$` 符号的数学表达式（例如直接书写的 `x > y` 或 `\frac{1}{2}`）。
* **代码块美化**：
    * 自动识别代码块语言。
    * 为代码块添加灰色背景 (`#F5F5F5`) 和边框。
    * 使用等宽字体（如 Consolas）进行排版。
* **智能图片处理**：
    * 支持本地图片路径。
    * **自动下载网络图片**：自动抓取文档中的 HTTP/HTTPS 图片并嵌入 Word 文档。
    * 支持 Base64 编码图片。
* **表格与排版**：
    * 自动解析 Markdown 表格并应用 Word 表格样式。
    * 支持多级列表（有序/无序）、引用块、水平分割线。

### 🎨 高级排版特性
* **多样式模板**：内置三种预设风格，满足不同场景需求：
    * `simple` (简约风格，默认)：适合日常笔记。
    * `academic` (学术风格)：使用 Times New Roman / 宋体，1.5倍行距，适合论文。
    * `business` (商务风格)：使用 Calibri / 微软雅黑，配色更专业，适合报告。
* **自动化格式修复**：转换完成后会自动运行 `DocumentFormatter`，统一修复行间距、段落间距、图片大小（防止溢出）和表格宽度。
* **完全可配置**：所有字体、字号、颜色、边距均可通过 `config.yaml` 灵活配置。

## 📦 安装说明

### 环境要求
* Python 3.8+

### 安装依赖
请在项目根目录下运行以下命令安装所需库：

```bash
pip install -r requirements.txt
```

## 🚀 使用指南
### 交互模式（最简单）
直接运行主程序，根据提示输入文件路径：
```
python main.py
```
### 命令行模式
#### 1.默认转换（使用原生Python引擎） 最常用的方式，消耗Pandoc：
```
python main.py input.md -o output.docx
```
#### 2. 设计风格
```
python main.py input.md -s academic  # 使用学术论文样式
```
#### 3.使用Pandoc引擎（需已安装Pandoc）
```
python main.py input.md --use-pandoc
```
### ⚙️配置文件
项目包含config.yaml文件，您可以在其中修改默认字体和排版版本设置。例如：
```
styles:
  academic:
    title_font:
      name: "Times New Roman"
      size: 16
      bold: true
    body:
      name: "Songti SC" # 或 "宋体"
      size: 12
```
### 📂 项目结构
```
main.py：程序入口与调度中心。

src/converters.py:核心转换逻辑(原生Python引擎)。

src/pandoc_utils.py: Pandoc 接口(可选引擎的封装)。

src/code_block.py: 代码块与公式的构建。

src/format_fixer.py：生成后的Word文档格式自动修复工具。
```

注：本项目中的数学公式处理模块会自动检测环境，如果缺少需要库，将智能降级为图片显示，保证文档内容的完整性。