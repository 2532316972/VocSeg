# VocSeg - 长音频杂静音切除工具

一个用AI辅助开发的实用工具，专门用于自动快速切除长音频中的静音与杂音部分，保留有效人声。主要服务需要获取人声音频素材等工作。

## 为什么会写这个？

**一切源于一次惨痛的经历：**

> 三个小时的音频，切了一个半小时，最终只挑出10分钟的有效音频...

长音频的人工切割太费人了，网上找了一圈也没发现相关的自动化工具。既然"我"+AI=无所不能，那干脆自己搓一个

于是VocSeg诞生了 —— 一个专门用来提取长音频人声的的工具。

## 主要功能

- **静音切除**：自动检测并切除音频中的静音区域和杂音
- **人声提取**：使用Demucs AI模型分离人声轨道
- **GPU加速**：支持CUDA加速，处理速度提升数倍
- **参数可调**：静音阈值、最短片段时长等参数可自由配置
- **配置记忆**：自动保存上次使用的参数设置
- **图形界面**：简洁直观，小白也能轻松上手

## 适用场景

- 🎵 **RVC训练素材准备**：从长音频中提取干净的人声片段
- 🎙️ **录音后期处理**：去除录音中的空白和杂音
- 🎧 **语音数据集制作**：批量处理语音素材

## 快速开始

### 环境要求

- Windows 10/11
- Python 3.8+
- NVIDIA显卡（可选，GPU加速用）
- 4GB+ 内存
- 2GB+ 硬盘空间

### 安装

```bash
# 使用清华镜像源加速安装依赖
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 安装CUDA版PyTorch（如需GPU加速）
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu118

# 启动程序
start.bat
```

## 使用方法

1. 点击「选择音频文件」导入你的长音频
2. 设置静音阈值（默认-40dB，嘈杂环境可调至-20dB）
3. 设置最短片段时长（默认0.5秒）
4. 点击「开始处理」
5. 前往 `output/` 目录查看处理结果

### 参数建议

| 参数 | 推荐值 | 说明 |
|------|--------|------|
| 静音阈值 | -40dB | 标准设置，可根据音频质量调整 |
| 最短片段时长 | 0.5秒 | 过滤过短的无意义片段 |
| 输出模式 | 合并输出 | 推荐，方便后续使用 |

## 技术栈

- **PyQt5** - 图形界面
- **PyTorch** - 深度学习框架
- **Demucs 4.x** - Meta开源的AI音频分离模型
- **soundfile / scipy** - 音频信号处理

## 项目结构

```
VocSeg/
├── src/
│   ├── main.py              # 程序入口
│   ├── core/
│   │   ├── vocal_separator.py   # 人声分离
│   │   ├── audio_processor.py   # 静音检测与切割
│   │   └── output_manager.py    # 输出管理
│   ├── gui/
│   │   └── main_window.py   # 图形界面
│   └── utils/
│       ├── config.py        # 配置管理
│       └── logger.py        # 日志管理
├── models/                  # 模型缓存
├── temp/                    # 临时文件
├── output/                  # 输出目录
├── logs/                    # 日志文件
├── config.json              # 配置文件
├── requirements.txt         # 依赖列表
└── start.bat                # 启动脚本
```

## 常见问题

**Q: 处理速度很慢？**
A: 确保已安装CUDA版PyTorch并在设置中选择「CUDA GPU」设备。

**Q: 静音没切干净？**
A: 调高静音阈值（如-30dB），或者降低最小时长。

**Q: 有效片段被误删？**
A: 调低静音阈值（如-50dB），或增加最小时长。

**Q: 支持批量处理吗？**
A: 当前版本暂不支持批量处理，用得上的话后续考虑添加。

## 致谢

- [Meta AI](https://ai.facebook.com/) - Demucs模型
- [PyQt](https://www.riverbankcomputing.com/software/pyqt/) - GUI框架
- [PyTorch](https://pytorch.org/) - 深度学习框架
