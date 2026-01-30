"""
主窗口模块

提供基于PyQt5的图形用户界面，
包含文件选择、参数设置、进度显示和日志输出等功能
"""

import os
import sys
from typing import Callable, Optional
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QRadioButton, QButtonGroup,
    QProgressBar, QTextEdit, QGroupBox, QMessageBox, QFrame,
    QComboBox, QSlider, QDoubleSpinBox, QGridLayout, QToolButton,
    QDialog, QScrollArea, QListView
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt5.QtGui import QFont, QIcon, QColor, QPalette

import torch
from utils.logger import LoggerManager
from utils.config import ConfigManager
from core.vocal_separator import VocalSeparator
from core.audio_processor import AudioProcessor
from core.output_manager import OutputManager


class ProcessingThread(QThread):
    """
    处理线程类
    
    在后台线程中执行音频处理任务，
    避免阻塞主界面
    """
    
    progress_signal = pyqtSignal(str, float)
    finished_signal = pyqtSignal(dict)
    error_signal = pyqtSignal(str)
    
    def __init__(self, 
                 input_file: str,
                 output_dir: str,
                 merge_output: bool,
                 stem_index: int = 0,
                 model: str = "htdemucs",
                 device: str = "cpu",
                 silence_threshold: float = -40,
                 min_segment_duration: float = 0.5,
                 merge_gap: float = 0.0):
        """
        初始化处理线程
        
        Args:
            input_file: 输入音频文件路径
            output_dir: 输出目录
            merge_output: 是否合并输出
            stem_index: 输出轨道索引 (0=vocals, 1=drums, 2=bass, 3=other)
            model: 分离模型名称
            device: 计算设备 (cpu/cuda)
            silence_threshold: 静音检测阈值(dB)
            min_segment_duration: 最小片段时长(秒)
            merge_gap: 合并输出时片段之间的静音间隔(秒)
        """
        super().__init__()
        self.input_file = input_file
        self.output_dir = output_dir
        self.merge_output = merge_output
        self.stem_index = stem_index
        self.stem_names = ['other', 'drums', 'bass', 'vocals']
        self.stem_name = self.stem_names[stem_index] if 0 <= stem_index < len(self.stem_names) else 'other'
        self.model = model
        self.device = device
        self.silence_threshold = silence_threshold
        self.min_segment_duration = min_segment_duration
        self.merge_gap = merge_gap
        
        self.logger = LoggerManager().get_logger()
        self.vocal_separator = VocalSeparator(
            progress_callback=self.progress_callback,
            model=model,
            device=device
        )
        self.audio_processor = AudioProcessor(
            progress_callback=self.progress_callback,
            silence_threshold=silence_threshold,
            min_segment_duration=min_segment_duration
        )
        self.output_manager = OutputManager()
    
    def progress_callback(self, message: str, progress: float) -> None:
        """进度回调函数"""
        self.progress_signal.emit(message, progress)
    
    def run(self) -> None:
        """执行处理任务"""
        try:
            info = {}
            output_files = []
            
            # 记录实际使用的参数
            self.logger.info(f"处理线程启动 - 模型: {self.model}, 设备: {self.device}, "
                           f"轨道索引: {self.stem_index}, 静音阈值: {self.silence_threshold}dB, "
                           f"最小时长: {self.min_segment_duration}s, 合并输出: {self.merge_output}, "
                           f"合并静音间隔: {self.merge_gap}s")
            
            self.progress_signal.emit("开始分离人声...", 0)
            
            vocal_files, sep_info = self.vocal_separator.separate_vocals(
                self.input_file, self.stem_index
            )
            
            for vocal_file in vocal_files:
                files, proc_info = self.audio_processor.process_audio(
                    vocal_file, self.output_dir, self.merge_output, self.stem_name, self.merge_gap
                )
                output_files.extend(files)
                info.update(proc_info)
            
            self.output_manager.cleanup_temp_files()
            
            summary = self.output_manager.get_output_summary(info, output_files)
            self.finished_signal.emit(summary)
            
        except Exception as e:
            error_msg = f"处理失败: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            self.error_signal.emit(error_msg)


class HelpDialog(QDialog):
    """
    帮助对话框
    
    显示参数设置的详细帮助信息
    """
    
    HELP_CONTENT = {
        "output": {
            "title": "输出设置说明",
            "content": """
            <h3>输出模式</h3>
            <p><b>合并输出</b>：将检测到的所有非人声片段（如静音、背景音等）合并成一个完整的WAV文件。</p>
            <p style="color: #666; margin-left: 20px;">适用场景：需要连续背景音、制作伴奏、提取背景音乐</p>
            
            <p><b>分段输出</b>：将音频中检测到的每个非人声片段单独保存为独立的WAV文件。</p>
            <p style="color: #666; margin-left: 20px;">适用场景：需要精确控制每个片段、后期编辑、片段筛选</p>
            
            <h3>合并静音间隔</h3>
            <p>设置合并输出模式下，片段之间的静音间隔时长（单位：秒）。</p>
            <p><b>技术原理：</b></p>
            <p>在合并音频片段时，在每个片段之间插入指定时长的静音数据，使输出音频在片段过渡处有明显的间隔。</p>
            
            <p><b>建议设置：</b></p>
            <ul>
                <li><b>0.0秒</b>：无间隔，片段直接相连（默认）</li>
                <li><b>0.1~0.3秒</b>：短间隔，适合需要自然过渡但又不希望完全连贯的场景</li>
                <li><b>0.5~1.0秒</b>：明显间隔，适合需要清晰区分片段的场景</li>
                <li><b>1.0秒以上</b>：长间隔，适合需要明显停顿的场景</li>
            </ul>
            
            <h3>选择输出轨道</h3>
            <p>Demucs模型将音频分离为4个轨道：</p>
            <ul>
                <li><b>人声 (vocals)</b>：主唱和伴唱</li>
                <li><b>鼓点 (drums)</b>：所有鼓类乐器（底鼓、军鼓、镲片等）</li>
                <li><b>贝斯 (bass)</b>：低频乐器（贝斯吉他、合成器贝斯）</li>
                <li><b>其他 (other)</b>：除人声、鼓点、贝斯外的所有声音（吉他、键盘、弦乐等）</li>
            </ul>
            """
        },
        "model": {
            "title": "分离模型说明",
            "content": """
            <h3>Demucs分离模型</h3>
            <p>Demucs是Meta(Facebook)开发的AI音频分离工具，基于Hybrid Transformer架构，在MUSDB测试集上达到9.20dB的SDR（信号失真比）。不同模型在分离质量和处理速度之间有不同的权衡：</p>
            
            <table border="1" cellpadding="5" cellspacing="0" style="border-collapse: collapse;">
                <tr style="background-color: #f0f0f0;">
                    <th>模型</th>
                    <th>特点</th>
                    <th>推荐用途</th>
                </tr>
                <tr>
                    <td><b>htdemucs</b></td>
                    <td>基础Hybrid Transformer模型，速度较快</td>
                    <td>快速预览、批量处理</td>
                </tr>
                <tr>
                    <td><b>htdemucs_ft</b></td>
                    <td>精细调优版，在人声分离任务中表现最佳</td>
                    <td>需要高质量人声分离</td>
                </tr>
                <tr>
                    <td><b>mdx</b></td>
                    <td>针对音乐分离优化的模型</td>
                    <td>一般音乐分离任务</td>
                </tr>
                <tr>
                    <td><b>mdx_extra</b></td>
                    <td>MDX的增强版，针对复杂音乐场景优化</td>
                    <td>复杂音乐、专业用途</td>
                </tr>
            </table>
            
            <p style="color: #666; margin-top: 10px;"><b>参考信息：</b>htdemucs_ft在精细分离任务中表现最佳，mdx_extra适合复杂音乐场景。速度方面：htdemucs > mdx > htdemucs_ft > mdx_extra</p>
            
            <h3>计算设备</h3>
            <p><b>CPU</b>：使用中央处理器计算，兼容性好但速度较慢，最低仅需3GB内存</p>
            <p><b>CUDA GPU</b>：使用NVIDIA显卡加速，速度提升3-10倍（需安装CUDA版PyTorch）</p>
            <p style="color: #2196F3;">提示：首次使用GPU时需要下载模型，请确保网络连接正常</p>
            """
        },
        "processing": {
            "title": "音频处理参数说明",
            "content": """
            <h3>静音阈值 (Silence Threshold)</h3>
            <p>设置音频片段被判为静音的能量阈值（单位：分贝dB）。这是语音活性检测(VAD)的核心参数。</p>
            
            <p><b>技术原理：</b></p>
            <p>系统通过计算音频的短时能量（Short-time Energy）来判断是否为静音。当能量低于设定阈值时，该片段被判为静音。分贝值采用对数刻度：</p>
            <ul>
                <li><b>-60dB</b>：非常严格的阈值，只有接近完全无声的片段才会被检测为静音</li>
                <li><b>-40dB</b>：平衡阈值，适合大多数音乐（推荐值）</li>
                <li><b>-20dB</b>：宽松阈值，较大的背景音也会被判定为静音</li>
            </ul>
            
            <p><b>建议设置：</b></p>
            <ul>
                <li><b>-60dB ~ -50dB</b>：适用于高质量录音室音频，保留所有细微声音细节</li>
                <li><b>-45dB ~ -35dB</b>：适用于一般音乐文件，平衡效果与噪声过滤（推荐-40dB）</li>
                <li><b>-30dB ~ -20dB</b>：适用于嘈杂环境录音，强力过滤背景噪声和杂音</li>
            </ul>
            
            <h3>最小片段时长 (Minimum Segment Duration)</h3>
            <p>设置保留音频片段的最短时长（单位：秒）。这是音频分割的后处理参数。</p>
            
            <p><b>技术原理：</b></p>
            <p>在检测到语音/非语音边界后，系统会过滤掉短于此时长的片段。这基于语音信号处理的"最小有效语音单元"概念，用于消除过短的噪声脉冲和无效片段。</p>
            
            <p><b>作用：</b></p>
            <ul>
                <li>过滤短促的噪声（如点击声、爆破音）</li>
                <li>避免产生过多零碎的无意义片段</li>
                <li>合并过短的间隙，保持音频连贯性</li>
            </ul>
            
            <p><b>建议设置：</b></p>
            <ul>
                <li><b>0.1s ~ 0.3s</b>：保留更多细节，适合需要精确切分的场景（可能包含短促噪音）</li>
                <li><b>0.4s ~ 0.6s</b>：平衡设置，过滤大部分随机噪声（推荐0.5s）</li>
                <li><b>0.7s ~ 2.0s</b>：强力过滤，只保留较长的有效语音/音乐片段</li>
            </ul>
            
            <p style="color: #666; margin-top: 10px;"><b>参考信息：</b>这些参数基于语音活性检测(Voice Activity Detection, VAD)和音频能量分析技术，广泛应用于语音识别、音乐信息检索和音频编辑软件中。</p>
            """
        }
    }
    
    def __init__(self, help_key: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("帮助")
        self.setMinimumSize(500, 400)
        self.setMaximumSize(600, 500)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        
        help_data = self.HELP_CONTENT.get(help_key, {})
        title = help_data.get("title", "帮助")
        content = help_data.get("content", "暂无帮助信息")
        
        title_label = QLabel(title)
        title_label.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
        title_label.setStyleSheet("color: #2196F3; margin-bottom: 10px;")
        layout.addWidget(title_label)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(5, 5, 5, 5)
        
        content_label = QLabel(content)
        content_label.setFont(QFont("Microsoft YaHei", 9))
        content_label.setWordWrap(True)
        content_label.setTextFormat(Qt.RichText)
        content_label.setStyleSheet("""
            QLabel {
                line-height: 1.6;
            }
            h3 {
                color: #333;
                margin-top: 15px;
                margin-bottom: 8px;
            }
            p {
                margin: 5px 0;
            }
            ul {
                margin: 5px 0;
                padding-left: 20px;
            }
            li {
                margin: 3px 0;
            }
        """)
        content_layout.addWidget(content_label)
        content_layout.addStretch()
        
        scroll.setWidget(content_widget)
        layout.addWidget(scroll)
        
        close_btn = QPushButton("关闭")
        close_btn.setFont(QFont("Microsoft YaHei", 9))
        close_btn.setMinimumHeight(30)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 20px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        close_btn.clicked.connect(self.accept)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)


class MainWindow(QMainWindow):
    """
    主窗口类
    
    提供图形用户界面，包含以下功能：
    - 选择音频文件
    - 设置输出模式
    - 显示处理进度
    - 输出处理日志
    """
    
    def __init__(self):
        """初始化主窗口"""
        super().__init__()
        
        self.logger = LoggerManager().get_logger()
        self.config = ConfigManager()
        
        self.processing_thread: Optional[ProcessingThread] = None
        
        self.init_ui()
        self.setup_connections()
        self.load_config_to_ui()
        
        self.logger.info("主窗口初始化完成")
    
    def init_ui(self) -> None:
        """
        初始化用户界面
        
        设置窗口标题、大小、布局和各控件
        """
        self.setWindowTitle("音频切割 v1.0.0")
        self.setMinimumSize(800, 600)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        self.add_header(main_layout)
        self.add_file_selection(main_layout)
        self.add_output_settings(main_layout)
        self.add_progress_section(main_layout)
        self.add_log_section(main_layout)
        self.add_button_section(main_layout)
    
    def add_header(self, parent_layout: QVBoxLayout) -> None:
        """
        添加标题区域
        
        Args:
            parent_layout: 父布局
        """
        header_label = QLabel("音频切割")
        header_label.setFont(QFont("Microsoft YaHei", 18, QFont.Bold))
        header_label.setAlignment(Qt.AlignCenter)
        header_label.setStyleSheet("""
            QLabel {
                color: #2196F3;
                padding: 10px;
            }
        """)
        parent_layout.addWidget(header_label)
        
        separator = QFrame()
        separator.setFrameShape(QFrame.HLine)
        separator.setFrameShadow(QFrame.Sunken)
        separator.setStyleSheet("color: #B0BEC5;")
        parent_layout.addWidget(separator)
    
    def add_file_selection(self, parent_layout: QVBoxLayout) -> None:
        """
        添加文件选择区域
        
        Args:
            parent_layout: 父布局
        """
        file_group = QGroupBox("文件选择")
        file_layout = QHBoxLayout()
        
        self.file_path_label = QLabel("未选择文件")
        self.file_path_label.setFont(QFont("Microsoft YaHei", 10))
        self.file_path_label.setStyleSheet("""
            QLabel {
                background-color: #FAFAFA;
                border: 1px solid #E0E0E0;
                border-radius: 4px;
                padding: 8px;
                color: #616161;
            }
        """)
        self.file_path_label.setMinimumHeight(35)
        self.file_path_label.setWordWrap(True)
        
        select_button = QPushButton("选择音频文件")
        select_button.setFont(QFont("Microsoft YaHei", 10))
        select_button.setMinimumSize(120, 35)
        select_button.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
            QPushButton:pressed {
                background-color: #1565C0;
            }
            QPushButton:disabled {
                background-color: #BDBDBD;
            }
        """)
        
        file_layout.addWidget(self.file_path_label, 1)
        file_layout.addWidget(select_button)
        file_layout.addSpacing(10)
        
        file_group.setLayout(file_layout)
        parent_layout.addWidget(file_group)
        
        self.select_button = select_button
    
    def create_help_button(self, help_key: str) -> QToolButton:
        """
        创建帮助按钮
        
        Args:
            help_key: 帮助内容的键值
            
        Returns:
            帮助按钮
        """
        help_btn = QToolButton()
        help_btn.setText("?")
        help_btn.setFont(QFont("Microsoft YaHei", 8, QFont.Bold))
        help_btn.setFixedSize(18, 18)
        help_btn.setToolTip("点击查看帮助")
        help_btn.setStyleSheet("""
            QToolButton {
                background-color: #E3F2FD;
                color: #1976D2;
                border: 1px solid #90CAF9;
                border-radius: 9px;
                font-weight: bold;
            }
            QToolButton:hover {
                background-color: #1976D2;
                color: white;
                border-color: #1976D2;
            }
            QToolButton:pressed {
                background-color: #1565C0;
            }
        """)
        help_btn.clicked.connect(lambda: self.show_help(help_key))
        return help_btn
    
    def show_help(self, help_key: str) -> None:
        """
        显示帮助对话框
        
        Args:
            help_key: 帮助内容的键值
        """
        dialog = HelpDialog(help_key, self)
        dialog.exec_()
    
    def create_section_header(self, title: str, help_key: str = None) -> QHBoxLayout:
        """
        创建带问号帮助按钮的标题栏
        
        Args:
            title: 标题文本
            help_key: 帮助内容的键值
            
        Returns:
            标题布局
        """
        header_layout = QHBoxLayout()
        header_layout.setSpacing(5)
        
        title_label = QLabel(title)
        title_label.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        header_layout.addWidget(title_label)
        
        if help_key:
            help_btn = self.create_help_button(help_key)
            header_layout.addWidget(help_btn)
        
        header_layout.addStretch()
        return header_layout
    
    def add_output_settings(self, parent_layout: QVBoxLayout) -> None:
        """
        添加输出设置区域
        
        Args:
            parent_layout: 父布局
        """
        settings_group = QGroupBox("参数设置")
        settings_layout = QHBoxLayout()
        settings_layout.setSpacing(15)
        settings_layout.setContentsMargins(10, 15, 10, 10)
        
        # 左侧面板 - 输出设置
        output_frame = QFrame()
        output_frame.setFrameShape(QFrame.StyledPanel)
        output_frame.setStyleSheet("QFrame { background-color: #FAFAFA; border-radius: 6px; }")
        output_layout = QVBoxLayout(output_frame)
        output_layout.setSpacing(10)
        output_layout.setContentsMargins(12, 12, 12, 12)
        
        # 标题行
        title_layout = QHBoxLayout()
        title_label = QLabel("输出设置")
        title_label.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        title_layout.addWidget(title_label)
        help_btn = self.create_help_button("output")
        title_layout.addWidget(help_btn)
        title_layout.addStretch()
        output_layout.addLayout(title_layout)
        
        # 输出模式
        mode_label = QLabel("输出模式:")
        mode_label.setFont(QFont("Microsoft YaHei", 9))
        output_layout.addWidget(mode_label)
        
        self.mode_button_group = QButtonGroup()
        merge_radio = QRadioButton("合并输出")
        separate_radio = QRadioButton("分段输出")
        merge_radio.setFont(QFont("Microsoft YaHei", 9))
        separate_radio.setFont(QFont("Microsoft YaHei", 9))
        merge_radio.setChecked(True)
        self.mode_button_group.addButton(separate_radio, 1)
        self.mode_button_group.addButton(merge_radio, 2)
        output_layout.addWidget(merge_radio)
        output_layout.addWidget(separate_radio)
        
        # 轨道选择
        output_layout.addSpacing(8)
        stem_label = QLabel("输出轨道:")
        stem_label.setFont(QFont("Microsoft YaHei", 9))
        output_layout.addWidget(stem_label)
        
        self.stem_combo = QComboBox()
        self.stem_combo.setFont(QFont("Microsoft YaHei", 9))
        self.stem_combo.addItems(["人声 (vocals)", "鼓点 (drums)", "贝斯 (bass)", "其他 (other)", "全部轨道"])
        self.stem_combo.setCurrentIndex(0)
        self.stem_combo.setFixedHeight(28)
        stem_view = QListView()
        stem_view.setStyleSheet("""
            QListView {
                background-color: white;
                color: #333333;
                border: 1px solid #D0D0D0;
                outline: none;
                padding: 2px;
            }
            QListView::item {
                padding: 4px 8px;
                min-height: 24px;
                color: #333333;
                background-color: white;
                border: none;
            }
            QListView::item:hover {
                background-color: #2196F3;
                color: white;
            }
            QListView::item:selected {
                background-color: #1976D2;
                color: white;
            }
            QListView::item:selected:hover {
                background-color: #1976D2;
                color: white;
            }
        """)
        self.stem_combo.setView(stem_view)
        self.stem_combo.setStyleSheet("""
            QComboBox {
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                padding: 4px 8px;
                background-color: white;
            }
            QComboBox:hover { border-color: #2196F3; }
            QComboBox::drop-down { width: 24px; }
        """)
        output_layout.addWidget(self.stem_combo)
        
        # 合并静音间隔行
        output_layout.addSpacing(8)
        merge_gap_row = QHBoxLayout()
        merge_gap_row.setSpacing(8)
        merge_gap_label = QLabel("合并静音间隔:")
        merge_gap_label.setFont(QFont("Microsoft YaHei", 9))
        merge_gap_label.setFixedWidth(80)
        
        self.merge_gap_spin = QDoubleSpinBox()
        self.merge_gap_spin.setFont(QFont("Microsoft YaHei", 9))
        self.merge_gap_spin.setRange(0.0, 5.0)
        self.merge_gap_spin.setValue(0.0)
        self.merge_gap_spin.setSingleStep(0.1)
        self.merge_gap_spin.setDecimals(1)
        self.merge_gap_spin.setFixedHeight(26)
        self.merge_gap_spin.setFixedWidth(70)
        self.merge_gap_spin.setStyleSheet("""
            QDoubleSpinBox {
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                padding: 4px;
                background-color: white;
            }
            QDoubleSpinBox:hover { border-color: #2196F3; }
        """)
        
        merge_gap_unit = QLabel("秒")
        merge_gap_unit.setFont(QFont("Microsoft YaHei", 9))
        
        merge_gap_row.addWidget(merge_gap_label)
        merge_gap_row.addWidget(self.merge_gap_spin)
        merge_gap_row.addWidget(merge_gap_unit)
        merge_gap_row.addStretch()
        output_layout.addLayout(merge_gap_row)
        
        output_layout.addStretch()
        
        # 右侧面板容器
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setSpacing(10)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        # 分离模型区域
        model_frame = QFrame()
        model_frame.setFrameShape(QFrame.StyledPanel)
        model_frame.setStyleSheet("QFrame { background-color: #FAFAFA; border-radius: 6px; }")
        model_layout = QVBoxLayout(model_frame)
        model_layout.setSpacing(8)
        model_layout.setContentsMargins(12, 12, 12, 12)
        
        # 标题行
        model_title_layout = QHBoxLayout()
        model_title = QLabel("分离模型")
        model_title.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        model_title_layout.addWidget(model_title)
        model_help_btn = self.create_help_button("model")
        model_title_layout.addWidget(model_help_btn)
        model_title_layout.addStretch()
        model_layout.addLayout(model_title_layout)
        
        # 模型选择行
        model_row = QHBoxLayout()
        model_label = QLabel("模型:")
        model_label.setFont(QFont("Microsoft YaHei", 9))
        model_label.setFixedWidth(40)
        self.model_combo = QComboBox()
        self.model_combo.setFont(QFont("Microsoft YaHei", 9))
        self.model_combo.addItems(["htdemucs", "htdemucs_ft", "mdx", "mdx_extra"])
        self.model_combo.setCurrentIndex(0)
        self.model_combo.setFixedHeight(26)
        model_view = QListView()
        model_view.setStyleSheet("""
            QListView {
                background-color: white;
                color: #333333;
                border: 1px solid #D0D0D0;
                outline: none;
                padding: 2px;
            }
            QListView::item {
                padding: 4px 8px;
                min-height: 24px;
                color: #333333;
                background-color: white;
                border: none;
            }
            QListView::item:hover {
                background-color: #2196F3;
                color: white;
            }
            QListView::item:selected {
                background-color: #1976D2;
                color: white;
            }
            QListView::item:selected:hover {
                background-color: #1976D2;
                color: white;
            }
        """)
        self.model_combo.setView(model_view)
        self.model_combo.setStyleSheet("""
            QComboBox {
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                padding: 4px 8px;
                background-color: white;
                min-width: 100px;
            }
            QComboBox:hover { border-color: #2196F3; }
        """)
        model_row.addWidget(model_label)
        model_row.addWidget(self.model_combo, 1)
        model_layout.addLayout(model_row)
        
        # 设备选择行
        device_row = QHBoxLayout()
        device_label = QLabel("设备:")
        device_label.setFont(QFont("Microsoft YaHei", 9))
        device_label.setFixedWidth(40)
        self.device_combo = QComboBox()
        self.device_combo.setFont(QFont("Microsoft YaHei", 9))
        self.device_combo.addItems(["CPU", "CUDA GPU"])
        self.device_combo.setCurrentIndex(0)
        self.device_combo.setFixedHeight(26)
        device_view = QListView()
        device_view.setStyleSheet("""
            QListView {
                background-color: white;
                color: #333333;
                border: 1px solid #D0D0D0;
                outline: none;
                padding: 2px;
            }
            QListView::item {
                padding: 4px 8px;
                min-height: 24px;
                color: #333333;
                background-color: white;
                border: none;
            }
            QListView::item:hover {
                background-color: #2196F3;
                color: white;
            }
            QListView::item:selected {
                background-color: #1976D2;
                color: white;
            }
            QListView::item:selected:hover {
                background-color: #1976D2;
                color: white;
            }
        """)
        self.device_combo.setView(device_view)
        self.device_combo.setStyleSheet("""
            QComboBox {
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                padding: 4px 8px;
                background-color: white;
            }
            QComboBox:hover { border-color: #2196F3; }
        """)
        device_row.addWidget(device_label)
        device_row.addWidget(self.device_combo, 1)
        model_layout.addLayout(device_row)
        
        right_layout.addWidget(model_frame)
        
        # 音频处理参数区域
        proc_frame = QFrame()
        proc_frame.setFrameShape(QFrame.StyledPanel)
        proc_frame.setStyleSheet("QFrame { background-color: #FAFAFA; border-radius: 6px; }")
        proc_layout = QVBoxLayout(proc_frame)
        proc_layout.setSpacing(8)
        proc_layout.setContentsMargins(12, 12, 12, 12)
        
        # 标题行
        proc_title_layout = QHBoxLayout()
        proc_title = QLabel("音频处理参数")
        proc_title.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        proc_title_layout.addWidget(proc_title)
        proc_help_btn = self.create_help_button("processing")
        proc_title_layout.addWidget(proc_help_btn)
        proc_title_layout.addStretch()
        proc_layout.addLayout(proc_title_layout)
        
        # 静音阈值行
        silence_row = QHBoxLayout()
        silence_row.setSpacing(8)
        silence_label = QLabel("静音阈值:")
        silence_label.setFont(QFont("Microsoft YaHei", 9))
        silence_label.setFixedWidth(60)
        
        self.silence_slider = QSlider(Qt.Horizontal)
        self.silence_slider.setRange(-60, -20)
        self.silence_slider.setValue(-40)
        self.silence_slider.setFixedHeight(20)
        
        self.silence_value_label = QLabel("-40 dB")
        self.silence_value_label.setFont(QFont("Microsoft YaHei", 9))
        self.silence_value_label.setFixedWidth(50)
        self.silence_value_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.silence_slider.valueChanged.connect(
            lambda v: self.silence_value_label.setText(f"{v} dB")
        )
        
        silence_row.addWidget(silence_label)
        silence_row.addWidget(self.silence_slider, 1)
        silence_row.addWidget(self.silence_value_label)
        proc_layout.addLayout(silence_row)
        
        # 最小时长行
        duration_row = QHBoxLayout()
        duration_row.setSpacing(8)
        duration_label = QLabel("最小时长:")
        duration_label.setFont(QFont("Microsoft YaHei", 9))
        duration_label.setFixedWidth(60)
        
        self.min_duration_spin = QDoubleSpinBox()
        self.min_duration_spin.setFont(QFont("Microsoft YaHei", 9))
        self.min_duration_spin.setRange(0.1, 2.0)
        self.min_duration_spin.setValue(0.5)
        self.min_duration_spin.setSingleStep(0.1)
        self.min_duration_spin.setDecimals(1)
        self.min_duration_spin.setFixedHeight(26)
        self.min_duration_spin.setFixedWidth(70)
        self.min_duration_spin.setStyleSheet("""
            QDoubleSpinBox {
                border: 1px solid #D0D0D0;
                border-radius: 4px;
                padding: 4px;
                background-color: white;
            }
            QDoubleSpinBox:hover { border-color: #2196F3; }
        """)
        
        duration_unit = QLabel("秒")
        duration_unit.setFont(QFont("Microsoft YaHei", 9))
        
        duration_row.addWidget(duration_label)
        duration_row.addWidget(self.min_duration_spin)
        duration_row.addWidget(duration_unit)
        duration_row.addStretch()
        proc_layout.addLayout(duration_row)
        
        right_layout.addWidget(proc_frame)
        right_layout.addStretch()
        
        # 添加到主布局
        settings_layout.addWidget(output_frame, 1)
        settings_layout.addWidget(right_container, 2)
        
        settings_group.setLayout(settings_layout)
        parent_layout.addWidget(settings_group)
        
        self.separate_radio = separate_radio
        self.merge_radio = merge_radio
    
    def add_progress_section(self, parent_layout: QVBoxLayout) -> None:
        """
        添加进度显示区域
        
        Args:
            parent_layout: 父布局
        """
        progress_group = QGroupBox("处理进度")
        progress_layout = QVBoxLayout()
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #E0E0E0;
                border-radius: 4px;
                text-align: center;
                height: 25px;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
                border-radius: 3px;
            }
        """)
        
        self.status_label = QLabel("准备就绪")
        self.status_label.setFont(QFont("Microsoft YaHei", 10))
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("color: #757575;")
        
        progress_layout.addWidget(self.progress_bar)
        progress_layout.addWidget(self.status_label)
        
        progress_group.setLayout(progress_layout)
        parent_layout.addWidget(progress_group)
    
    def add_log_section(self, parent_layout: QVBoxLayout) -> None:
        """
        添加日志显示区域
        
        Args:
            parent_layout: 父布局
        """
        log_group = QGroupBox("处理日志")
        log_layout = QVBoxLayout()
        
        self.log_text = QTextEdit()
        self.log_text.setFont(QFont("Consolas", 9))
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("""
            QTextEdit {
                background-color: #263238;
                color: #ECEFF1;
                border: 1px solid #455A64;
                border-radius: 4px;
                padding: 5px;
            }
        """)
        
        log_layout.addWidget(self.log_text)
        log_group.setLayout(log_layout)
        parent_layout.addWidget(log_group, 1)
    
    def add_button_section(self, parent_layout: QVBoxLayout) -> None:
        """
        添加按钮区域
        
        Args:
            parent_layout: 父布局
        """
        button_layout = QHBoxLayout()
        button_layout.addStretch(1)
        
        self.start_button = QPushButton("开始处理")
        self.start_button.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
        self.start_button.setMinimumSize(120, 40)
        self.start_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 10px 20px;
            }
            QPushButton:hover {
                background-color: #43A047;
            }
            QPushButton:pressed {
                background-color: #388E3C;
            }
            QPushButton:disabled {
                background-color: #BDBDBD;
            }
        """)
        
        self.cancel_button = QPushButton("取消")
        self.cancel_button.setFont(QFont("Microsoft YaHei", 11))
        self.cancel_button.setMinimumSize(100, 40)
        self.cancel_button.setEnabled(False)
        self.cancel_button.setStyleSheet("""
            QPushButton {
                background-color: #F44336;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 10px 20px;
            }
            QPushButton:hover {
                background-color: #E53935;
            }
            QPushButton:pressed {
                background-color: #C62828;
            }
            QPushButton:disabled {
                background-color: #BDBDBD;
            }
        """)
        
        button_layout.addWidget(self.start_button)
        button_layout.addSpacing(20)
        button_layout.addWidget(self.cancel_button)
        button_layout.addStretch(1)
        
        parent_layout.addLayout(button_layout)
    
    def setup_connections(self) -> None:
        """设置信号连接"""
        self.select_button.clicked.connect(self.select_file)
        self.start_button.clicked.connect(self.start_processing)
        self.cancel_button.clicked.connect(self.cancel_processing)
    
    def load_config_to_ui(self) -> None:
        """从配置文件加载参数到GUI控件"""
        try:
            output_config = self.config.output
            separation_config = self.config.separation
            
            merge_mode = output_config.mode == 'merge'
            if merge_mode:
                self.merge_radio.setChecked(True)
            else:
                self.separate_radio.setChecked(True)
            
            stem_index = output_config.stem_index
            if 0 <= stem_index < self.stem_combo.count():
                self.stem_combo.setCurrentIndex(stem_index)
            
            model = separation_config.model
            model_index = self.model_combo.findText(model)
            if model_index >= 0:
                self.model_combo.setCurrentIndex(model_index)
            
            device = separation_config.device
            if device == 'cuda':
                self.device_combo.setCurrentIndex(1)
            else:
                self.device_combo.setCurrentIndex(0)
            
            silence_threshold = int(output_config.silence_threshold)
            self.silence_slider.setValue(silence_threshold)
            
            min_duration = output_config.min_segment_duration
            self.min_duration_spin.setValue(min_duration)
            
            merge_gap = output_config.merge_gap
            self.merge_gap_spin.setValue(merge_gap)
            
            self.logger.info("已从配置文件加载用户参数")
        except Exception as e:
            self.logger.warning(f"加载配置文件失败，使用默认参数: {e}")
    
    def select_file(self) -> None:
        """选择音频文件"""
        # 获取上次选择的文件夹路径
        last_folder = self.config.ui_data.last_folder
        # 如果路径不存在或为空，使用默认路径
        if not last_folder or not os.path.exists(last_folder):
            last_folder = ""

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择音频文件",
            last_folder,
            "音频文件 (*.wav *.mp3 *.flac *.m4a *.ogg);;WAV文件 (*.wav);;所有文件 (*.*)"
        )

        if file_path:
            self.file_path_label.setText(file_path)
            self.file_path_label.setStyleSheet("""
                QLabel {
                    background-color: #E8F5E9;
                    border: 1px solid #4CAF50;
                    border-radius: 4px;
                    padding: 8px;
                    color: #2E7D32;
                }
            """)
            self.log_message(f"已选择文件: {file_path}")

            # 保存文件所在文件夹路径到配置
            folder_path = os.path.dirname(file_path)
            self.config.set_ui_data_config(last_folder=folder_path)
            self.config.save_config()
            self.logger.debug(f"已保存上次选择的文件夹: {folder_path}")
    
    def log_message(self, message: str) -> None:
        """
        输出日志消息
        
        Args:
            message: 消息内容
        """
        self.log_text.append(message)
        self.log_text.verticalScrollBar().setValue(
            self.log_text.verticalScrollBar().maximum()
        )
    
    def start_processing(self) -> None:
        """开始处理音频"""
        file_path = self.file_path_label.text()
        
        if not file_path or file_path == "未选择文件":
            QMessageBox.warning(self, "警告", "请先选择音频文件！")
            return
        
        if not os.path.exists(file_path):
            QMessageBox.critical(self, "错误", "选择的文件不存在！")
            return
        
        merge_output = self.merge_radio.isChecked()
        output_mode = "合并输出" if merge_output else "分段输出"
        
        model = self.model_combo.currentText()
        device = "cuda" if self.device_combo.currentText() == "CUDA GPU" else "cpu"
        silence_threshold = self.silence_slider.value()
        min_segment_duration = self.min_duration_spin.value()
        merge_gap = self.merge_gap_spin.value()
        
        # 检查CUDA可用性
        cuda_available = torch.cuda.is_available()
        if device == "cuda" and not cuda_available:
            self.log_message("警告: CUDA不可用，将使用CPU进行计算")
            QMessageBox.warning(self, "警告", "CUDA GPU不可用，将使用CPU进行计算。\n\n可能原因:\n1. 未安装CUDA版PyTorch\n2. 未安装NVIDIA显卡驱动\n3. 显卡不支持CUDA")
        elif device == "cuda" and cuda_available:
            gpu_name = torch.cuda.get_device_name(0)
            self.log_message(f"CUDA可用: {gpu_name}")
        
        self.log_message("=" * 50)
        self.log_message(f"开始处理 - 输出模式: {output_mode}")
        self.log_message(f"输入文件: {file_path}")
        self.log_message(f"分离模型: {model}")
        self.log_message(f"计算设备: {device} (CUDA可用: {cuda_available})")
        self.log_message(f"静音阈值: {silence_threshold} dB")
        self.log_message(f"最小片段时长: {min_segment_duration} 秒")
        self.log_message(f"合并静音间隔: {merge_gap} 秒")
        self.log_message("=" * 50)
        
        self.start_button.setEnabled(False)
        self.select_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        
        output_dir = "output"
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        stem_index = self.stem_combo.currentIndex()
        stem_names = ["vocals", "drums", "bass", "other", "all"]
        stem_mapping = [3, 1, 2, 0, -1]
        backend_index = stem_mapping[stem_index] if stem_index < len(stem_mapping) else 0
        self.log_message(f"选择轨道: {stem_names[stem_index]} (后端索引: {backend_index})")
        
        self.config.set_output_config(
            mode='merge' if merge_output else 'separate',
            silence_threshold=silence_threshold,
            min_segment_duration=min_segment_duration,
            stem_index=stem_index,
            merge_gap=merge_gap
        )
        self.config.set_separation_config(model=model, device=device)
        self.config.save_config()
        
        self.processing_thread = ProcessingThread(
            file_path, output_dir, merge_output, backend_index,
            model, device, silence_threshold, min_segment_duration, merge_gap
        )
        self.processing_thread.progress_signal.connect(self.on_progress_update)
        self.processing_thread.finished_signal.connect(self.on_processing_finished)
        self.processing_thread.error_signal.connect(self.on_processing_error)
        
        self.processing_thread.start()
    
    def on_progress_update(self, message: str, progress: float) -> None:
        """
        进度更新处理
        
        Args:
            message: 进度消息
            progress: 进度值 (0-100)
        """
        self.status_label.setText(message)
        self.progress_bar.setValue(int(progress))
        self.log_message(f"[{progress:.1f}%] {message}")
    
    def on_processing_finished(self, summary: dict) -> None:
        """
        处理完成处理

        Args:
            summary: 处理摘要信息
        """
        self.log_message("")
        self.log_message(summary['处理时间'])
        
        reply = QMessageBox.question(
            self,
            "处理完成",
            "处理完成！\n\n是否打开输出文件夹？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes
        )
        
        if reply == QMessageBox.Yes:
            output_dir = os.path.abspath("output")
            if os.path.exists(output_dir):
                self.log_message(f"打开输出文件夹: {output_dir}")
                os.startfile(output_dir)
            else:
                QMessageBox.warning(self, "警告", f"输出文件夹不存在:\n{output_dir}")
        
        self.log_message("\n" + "=" * 50)
        self.log_message("处理摘要:")
        self.log_message(f"  输入文件: {summary['输入文件']}")
        self.log_message(f"  采样率: {summary['采样率']}")
        self.log_message(f"  总时长: {summary['总时长']}")
        self.log_message(f"  片段数量: {summary['片段数量']}")
        self.log_message(f"  输出文件数: {summary['输出文件数']}")
        self.log_message("  输出文件:")
        for file_path in summary['输出文件']:
            self.log_message(f"    - {file_path}")
        self.log_message("=" * 50)
        
        self.reset_ui_state()
        self.status_label.setText("处理完成")
        self.progress_bar.setValue(100)
    
    def on_processing_error(self, error_message: str) -> None:
        """
        处理错误处理
        
        Args:
            error_message: 错误消息
        """
        self.log_message(f"\n错误: {error_message}")
        
        QMessageBox.critical(self, "错误", error_message)
        
        self.reset_ui_state()
        self.status_label.setText("处理失败")
        self.progress_bar.setValue(0)
    
    def cancel_processing(self) -> None:
        """取消处理"""
        if self.processing_thread and self.processing_thread.isRunning():
            self.processing_thread.terminate()
            self.processing_thread.wait()
            self.log_message("\n处理已取消")
        
        self.reset_ui_state()
        self.status_label.setText("已取消")
        self.progress_bar.setValue(0)
    
    def reset_ui_state(self) -> None:
        """重置界面状态"""
        self.start_button.setEnabled(True)
        self.select_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
    
    def closeEvent(self, event) -> None:
        """
        窗口关闭事件处理
        
        Args:
            event: 关闭事件
        """
        if self.processing_thread and self.processing_thread.isRunning():
            reply = QMessageBox.question(
                self,
                "确认",
                "正在处理中，确定要退出吗？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            
            if reply == QMessageBox.No:
                event.ignore()
                return
            
            self.processing_thread.terminate()
            self.processing_thread.wait()
        
        self.logger.info("应用程序退出")
        event.accept()


def run_app() -> None:
    """
    运行应用程序
    
    创建并显示主窗口
    """
    app = QApplication(sys.argv)
    
    app.setStyle('Fusion')
    
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(0xF5, 0xF5, 0xF5))
    palette.setColor(QPalette.WindowText, QColor(0x21, 0x21, 0x21))
    palette.setColor(QPalette.Base, QColor(0xFF, 0xFF, 0xFF))
    palette.setColor(QPalette.AlternateBase, QColor(0xF5, 0xF5, 0xF5))
    palette.setColor(QPalette.ToolTipBase, QColor(0xFF, 0xFF, 0xFF))
    palette.setColor(QPalette.ToolTipText, QColor(0x21, 0x21, 0x21))
    palette.setColor(QPalette.Text, QColor(0x21, 0x21, 0x21))
    palette.setColor(QPalette.Button, QColor(0xE0, 0xE0, 0xE0))
    palette.setColor(QPalette.ButtonText, QColor(0x21, 0x21, 0x21))
    palette.setColor(QPalette.BrightText, QColor(0xFF, 0xFF, 0xFF))
    palette.setColor(QPalette.Link, QColor(0x21, 0x21, 0x21))
    palette.setColor(QPalette.Highlight, QColor(0x21, 0x21, 0x21))
    palette.setColor(QPalette.HighlightedText, QColor(0xFF, 0xFF, 0xFF))
    app.setPalette(palette)
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    run_app()
