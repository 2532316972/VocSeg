"""
配置管理模块

提供配置文件的读写功能，支持config.json配置文件，
包含音频参数、分离参数、输出参数等配置项
"""

import os
import json
from typing import Any, Dict, Optional
from dataclasses import dataclass, asdict


@dataclass
class AudioConfig:
    """音频配置数据类"""
    sample_rate: int = 48000
    bitrate: int = 127
    channels: int = 1


@dataclass
class SeparationConfig:
    """分离配置数据类"""
    model: str = "htdemucs"
    device: str = "cpu"
    shifts: int = 1
    overlap: float = 0.25


@dataclass
class OutputConfig:
    """输出配置数据类"""
    mode: str = "separate"
    output_dir: str = "output"
    min_segment_duration: float = 0.5
    silence_threshold: float = -40
    silence_duration: float = 0.3
    stem_index: int = 0
    merge_gap: float = 0.0


@dataclass
class UIDataConfig:
    """UI界面数据配置类"""
    last_folder: str = ""  # 上次选择的文件夹路径


class ConfigManager:
    """
    配置管理器类
    
    负责加载、保存和访问应用程序配置，
    配置文件自动保存在config.json文件中
    """
    
    _instance = None
    _initialized = False
    _config_file = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 
        'config.json'
    )
    
    def __new__(cls):
        """单例模式，确保全局只有一个配置管理器"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化配置管理器"""
        if ConfigManager._initialized:
            return

        self._audio_config: Optional[AudioConfig] = None
        self._separation_config: Optional[SeparationConfig] = None
        self._output_config: Optional[OutputConfig] = None
        self._ui_data_config: Optional[UIDataConfig] = None

        self._load_config()
        ConfigManager._initialized = True
    
    def _load_config(self) -> None:
        """从配置文件加载配置"""
        if os.path.exists(self._config_file):
            try:
                with open(self._config_file, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                    self._parse_config(config_data)
                return
            except Exception as e:
                print(f"配置加载失败，使用默认配置: {e}")
        
        self._create_default_config()
    
    def _parse_config(self, config_data: Dict[str, Any]) -> None:
        """
        解析配置文件数据

        Args:
            config_data: 配置数据字典
        """
        audio_data = config_data.get('audio', {})
        separation_data = config_data.get('separation', {})
        output_data = config_data.get('output', {})
        ui_data = config_data.get('ui_data', {})

        self._audio_config = AudioConfig(
            sample_rate=audio_data.get('sample_rate', 48000),
            bitrate=audio_data.get('bitrate', 127),
            channels=audio_data.get('channels', 1)
        )

        self._separation_config = SeparationConfig(
            model=separation_data.get('model', 'htdemucs'),
            device=separation_data.get('device', 'cpu'),
            shifts=separation_data.get('shifts', 1),
            overlap=separation_data.get('overlap', 0.25)
        )

        self._output_config = OutputConfig(
            mode=output_data.get('mode', 'separate'),
            output_dir=output_data.get('output_dir', 'output'),
            min_segment_duration=output_data.get('min_segment_duration', 0.5),
            silence_threshold=output_data.get('silence_threshold', -40),
            silence_duration=output_data.get('silence_duration', 0.3),
            stem_index=output_data.get('stem_index', 0),
            merge_gap=output_data.get('merge_gap', 0.0)
        )

        self._ui_data_config = UIDataConfig(
            last_folder=ui_data.get('last_folder', '')
        )
    
    def _create_default_config(self) -> None:
        """创建默认配置"""
        self._audio_config = AudioConfig()
        self._separation_config = SeparationConfig()
        self._output_config = OutputConfig()
        self._ui_data_config = UIDataConfig()
        self.save_config()
    
    def save_config(self) -> bool:
        """
        保存当前配置到文件

        Returns:
            是否保存成功
        """
        try:
            config_data = {
                'audio': asdict(self._audio_config),
                'separation': asdict(self._separation_config),
                'output': asdict(self._output_config),
                'ui_data': asdict(self._ui_data_config)
            }

            with open(self._config_file, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=4, ensure_ascii=False)

            return True
        except Exception as e:
            print(f"配置保存失败: {e}")
            return False
    
    @property
    def audio(self) -> AudioConfig:
        """获取音频配置"""
        return self._audio_config
    
    @property
    def separation(self) -> SeparationConfig:
        """获取分离配置"""
        return self._separation_config
    
    @property
    def output(self) -> OutputConfig:
        """获取输出配置"""
        return self._output_config

    @property
    def ui_data(self) -> UIDataConfig:
        """获取UI数据配置"""
        return self._ui_data_config

    def set_ui_data_config(self, last_folder: Optional[str] = None) -> None:
        """
        设置UI数据配置

        Args:
            last_folder: 上次选择的文件夹路径
        """
        if last_folder is not None:
            self._ui_data_config.last_folder = last_folder

    def set_audio_config(self, 
                         sample_rate: Optional[int] = None,
                         bitrate: Optional[int] = None,
                         channels: Optional[int] = None) -> None:
        """
        设置音频配置
        
        Args:
            sample_rate: 采样率
            bitrate: 比特率
            channels: 声道数
        """
        if sample_rate is not None:
            self._audio_config.sample_rate = sample_rate
        if bitrate is not None:
            self._audio_config.bitrate = bitrate
        if channels is not None:
            self._audio_config.channels = channels
    
    def set_separation_config(self,
                              model: Optional[str] = None,
                              device: Optional[str] = None,
                              shifts: Optional[int] = None,
                              overlap: Optional[float] = None) -> None:
        """
        设置分离配置
        
        Args:
            model: 模型名称
            device: 计算设备
            shifts: 随机移位次数
            overlap: 片段重叠比例
        """
        if model is not None:
            self._separation_config.model = model
        if device is not None:
            self._separation_config.device = device
        if shifts is not None:
            self._separation_config.shifts = shifts
        if overlap is not None:
            self._separation_config.overlap = overlap
    
    def set_output_config(self,
                          mode: Optional[str] = None,
                          output_dir: Optional[str] = None,
                          min_segment_duration: Optional[float] = None,
                          silence_threshold: Optional[float] = None,
                          silence_duration: Optional[float] = None,
                          stem_index: Optional[int] = None,
                          merge_gap: Optional[float] = None) -> None:
        """
        设置输出配置
        
        Args:
            mode: 输出模式 (separate/merge)
            output_dir: 输出目录
            min_segment_duration: 最小程序段时长
            silence_threshold: 静音检测阈值(dB)
            silence_duration: 视为分割点的静音时长
            stem_index: 输出轨道索引
            merge_gap: 合并输出时片段之间的静音间隔(秒)
        """
        if mode is not None:
            self._output_config.mode = mode
        if output_dir is not None:
            self._output_config.output_dir = output_dir
        if min_segment_duration is not None:
            self._output_config.min_segment_duration = min_segment_duration
        if silence_threshold is not None:
            self._output_config.silence_threshold = silence_threshold
        if silence_duration is not None:
            self._output_config.silence_duration = silence_duration
        if stem_index is not None:
            self._output_config.stem_index = stem_index
        if merge_gap is not None:
            self._output_config.merge_gap = merge_gap
    
    def get_config_dict(self) -> Dict[str, Any]:
        """
        获取完整配置字典

        Returns:
            配置数据字典
        """
        return {
            'audio': asdict(self._audio_config),
            'separation': asdict(self._separation_config),
            'output': asdict(self._output_config),
            'ui_data': asdict(self._ui_data_config)
        }
