<img src="North.png" width="100" alt="North">

# North

A local Chinese–English writing and translation assistant for Apple Silicon Macs, built with AppKit, MLX and Qwen3 8B.

North 是一款在 Mac 本机运行的中英双语写作助手。输入中文，选择表达场景，查看自然英文和独立中文回译。也可直接输入英文译为中文。翻译无需 API 密钥。

![North 2.4 在老师邮件场景下展示中文原文、自然英文和中文回译](North-demo.png)
 
## 使用方式

- **中译英** 支持自动、朋友聊天、老师邮件、技术沟通四种场景。按 ⌘ Return 翻译。回译使用同一个模型，重要信息请核对数字、否定和范围。
- **身份一致性检查** 默认检查自述是否明确违背在阿拉斯加读书的学生设定。可在设置中修改提示词。检查仅针对文本，无法确认真实身份。
- **英译中** 可直接输入或粘贴英文，无需身份检查或辅助功能权限。
- **会话阅读** 可手动选择本地 JSONL 文件或目录。目录匹配会参考最近复制的英文和近期会话，无法唯一匹配时需手动选择。已用模拟文件测试，真实 Claude Code 会话兼容性仍待验证。

## 从源码运行

开发环境为 Apple Silicon、macOS 27.3.1、Python 3.12。需要可用的 Metal 环境和足够的统一内存。仓库不含模型权重、解释器和打包好的应用。

```sh
git clone https://github.com/shannonchen37/North.git
cd North
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

将 [mlx-community/Qwen3-8B-4bit 指定版本](https://huggingface.co/mlx-community/Qwen3-8B-4bit/tree/545dc4251c05440727734bcd94334791f6ab0192) 的完整文件放入项目根目录下的 `model/`，确保 `model/model.safetensors` 和 `model/config.json` 可用。程序启动时检查权重大小，不会自动下载模型。

```sh
python main.py
```

## 窗口与隐私

- 翻译在本机完成，不调用 Claude 接口。复制操作只写入系统剪贴板，请自行决定是否粘贴发送。
- 默认启用自动贴靠。切到 Claude 桌面应用后，North 尝试作为浮动侧栏显示。关闭贴靠可恢复 North 的独立窗口。全屏或空间不足时可能无法贴靠。
- 调整 Claude 窗口大小需要 macOS 辅助功能权限。授权可跳过。直接通过 Python 运行时请先确认系统显示的授权对象和权限范围。
- 只在选择文件或目录后读取会话。目录模式检查所选目录和下一层目录的近期 JSONL 文件，可能读取多个会话中的用户和助手文本。建议仅选择需要翻译的项目目录。
- 自定义提示词保存在本机用户偏好设置中。请勿在提示词中填写密钥。

## 开发与测试

```sh
python -m unittest tests companion_tests placement_tests
```

单元测试不加载模型。运行 `python icon.py` 可从 SVG 生成图标。`North` 和 `Info.plist` 用于本机应用包，打包需另行准备 Python 运行环境和依赖。

本项目与 Anthropic 无隶属关系。当前未指定源码许可证。第三方依赖与模型各自适用其许可条款。
