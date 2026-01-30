"""
输出管理模块

管理音频处理后的输出操作，
支持分段输出和合并输出两种模式
"""

import os
import shutil
import numpy as np
from pathlib import Path
from typing import List, Optional, Union
from datetime import datetime

from utils.logger import LoggerManager
from utils.config import ConfigManager


class OutputManager:
    """
    输出管理器类
    
    负责管理音频处理后的输出操作，
    支持分段输出和合并输出两种模式
    """
    
    def __init__(self):
        """初始化输出管理器"""
        self.logger = LoggerManager().get_logger()
        self.config = ConfigManager()
    
    def prepare_output_directory(self, output_dir: Optional[str] = None) -> str:
        """
        准备输出目录
        
        Args:
            output_dir: 自定义输出目录
        
        Returns:
            输出目录路径
        """
        if output_dir is None:
            output_dir = self.config.output.output_dir
        
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            self.logger.info(f"创建输出目录: {output_dir}")
        
        return output_dir
    
    def get_output_mode(self) -> str:
        """
        获取输出模式
        
        Returns:
            输出模式 ('separate' 或 'merge')
        """
        return self.config.output.mode
    
    def set_output_mode(self, mode: str) -> None:
        """
        设置输出模式
        
        Args:
            mode: 输出模式 ('separate' 或 'merge')
        """
        if mode not in ['separate', 'merge']:
            raise ValueError(f"不支持的输出模式: {mode}")
        
        self.config.set_output_config(mode=mode)
        self.config.save_config()
        self.logger.info(f"输出模式已设置为: {mode}")
    
    def save_audio_segments(self,
                            segments: List[np.ndarray],
                            output_dir: str,
                            base_name: str,
                            sample_rate: int,
                            create_subfolder: bool = True) -> List[str]:
        """
        保存音频片段到文件

        Args:
            segments: 音频片段列表 (numpy数组)
            output_dir: 输出目录
            base_name: 基础文件名
            sample_rate: 采样率
            create_subfolder: 是否为每个音频文件创建独立子文件夹

        Returns:
            保存的文件路径列表
        """
        import soundfile as sf

        self.logger.info(f"保存音频片段: {len(segments)} 个文件")

        if create_subfolder:
            segments_folder = os.path.join(output_dir, base_name)
        else:
            segments_folder = output_dir

        if not os.path.exists(segments_folder):
            os.makedirs(segments_folder)
            self.logger.info(f"创建分段输出文件夹: {segments_folder}")

        saved_files = []

        for i, segment in enumerate(segments):
            if len(segment) == 0:
                continue

            filename = f"segment_{i+1}.wav"
            filepath = os.path.join(segments_folder, filename)

            sf.write(filepath, segment, sample_rate)
            saved_files.append(filepath)
            self.logger.debug(f"已保存: {filepath}")

        self.logger.info(f"音频片段保存完成: {len(saved_files)} 个文件")

        return saved_files
    
    def save_merged_audio(self,
                          audio_data: np.ndarray,
                          output_dir: str,
                          base_name: str) -> str:
        """
        保存合并后的音频文件

        Args:
            audio_data: 音频数据 (numpy数组)
            output_dir: 输出目录
            base_name: 基础文件名

        Returns:
            保存的文件路径
        """
        import soundfile as sf

        output_filename = f"{base_name}_merged.wav"
        output_path = os.path.join(output_dir, output_filename)

        sample_rate = self.config.audio.sample_rate

        sf.write(output_path, audio_data, sample_rate)

        self.logger.info(f"合并输出已保存: {output_path}")

        return output_path
    
    def get_output_summary(self, 
                           info: dict, 
                           output_files: List[str]) -> dict:
        """
        生成输出摘要信息
        
        Args:
            info: 处理信息字典
            output_files: 输出文件列表
        
        Returns:
            摘要信息字典
        """
        summary = {
            '处理时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            '输入文件': info.get('input_file', 'Unknown'),
            '采样率': f"{info.get('sample_rate', 0)} Hz",
            '总时长': f"{info.get('total_duration', 0):.2f} 秒",
            '片段数量': info.get('segments_count', 0),
            '静音区域': info.get('silence_regions', 0),
            '输出模式': self.get_output_mode(),
            '输出文件数': len(output_files),
            '输出文件': output_files
        }
        
        return summary
    
    def format_summary_text(self, summary: dict) -> str:
        """
        格式化摘要文本
        
        Args:
            summary: 摘要信息字典
        
        Returns:
            格式化的摘要文本
        """
        lines = [
            "=" * 50,
            "处理完成 - 输出摘要",
            "=" * 50,
            f"处理时间: {summary['处理时间']}",
            f"输入文件: {summary['输入文件']}",
            f"采样率: {summary['采样率']}",
            f"总时长: {summary['总时长']}",
            f"片段数量: {summary['片段数量']}",
            f"静音区域: {summary['静音区域']}",
            f"输出模式: {summary['输出模式']}",
            f"输出文件数: {summary['输出文件数']}",
            "-" * 50,
            "输出文件:"
        ]
        
        for file_path in summary['输出文件']:
            lines.append(f"  - {file_path}")
        
        lines.append("=" * 50)
        
        return "\n".join(lines)
    
    def cleanup_temp_files(self, 
                           temp_dir: str = None) -> None:
        """
        清理临时文件
        
        Args:
            temp_dir: 临时文件目录
        """
        if temp_dir is None:
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            temp_dir = os.path.join(project_root, 'temp')
        
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
            self.logger.info(f"已清理临时目录: {temp_dir}")
