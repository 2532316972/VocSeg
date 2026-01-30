"""
音频处理模块

提供静音检测和音频切割功能，
支持基于能量阈值的自动分段
"""

import os
import numpy as np
import soundfile as sf
from scipy.signal import butter, filtfilt
from typing import List, Tuple, Optional, Callable
from pathlib import Path

from utils.logger import LoggerManager
from utils.config import ConfigManager
from core.output_manager import OutputManager


class AudioProcessor:
    """
    音频处理器类
    
    提供静音检测、音频切割等音频处理功能，
    基于能量阈值检测静音区域并自动分段
    """
    
    def __init__(self, 
                 progress_callback: Optional[Callable[[str, float], None]] = None,
                 silence_threshold: float = -40,
                 min_segment_duration: float = 0.5):
        """
        初始化音频处理器
        
        Args:
            progress_callback: 进度回调函数 (message, progress)
            silence_threshold: 静音检测阈值(dB)
            min_segment_duration: 最小片段时长(秒)
        """
        self.logger = LoggerManager().get_logger()
        self.config = ConfigManager()
        self.progress_callback = progress_callback
        self._silence_threshold = silence_threshold
        self._min_segment_duration = min_segment_duration
        self._output_manager = OutputManager()
    
    def _update_progress(self, message: str, progress: float = 0) -> None:
        """
        更新进度信息
        
        Args:
            message: 进度消息
            progress: 进度值 (0-100)
        """
        if self.progress_callback:
            self.progress_callback(message, progress)
        self.logger.info(message)
    
    def detect_silence(self, 
                       audio_data: np.ndarray, 
                       sample_rate: int) -> List[Tuple[float, float]]:
        """
        检测音频中的静音区域
        
        Args:
            audio_data: 音频数据
            sample_rate: 采样率
        
        Returns:
            静音区域列表 [(起始时间, 结束时间), ...]
        """
        self._update_progress("正在检测静音区域...", 10)
        
        threshold_db = self._silence_threshold
        min_silence_duration = self.config.output.silence_duration
        
        threshold_linear = 10 ** (threshold_db / 20)
        
        audio_squared = audio_data ** 2
        window_size = int(sample_rate * 0.01)
        hop_size = int(sample_rate * 0.01)
        
        energy = []
        for i in range(0, len(audio_squared) - window_size, hop_size):
            window_energy = np.mean(audio_squared[i:i + window_size])
            energy.append(window_energy)
        
        energy = np.array(energy)
        energy_db = 10 * np.log10(energy + 1e-10)
        
        is_silence = energy_db < threshold_db
        
        silence_regions = []
        silence_start = None
        
        for i, silent in enumerate(is_silence):
            if silent and silence_start is None:
                silence_start = i * hop_size / sample_rate
            elif not silent and silence_start is not None:
                silence_end = i * hop_size / sample_rate
                if silence_end - silence_start >= min_silence_duration:
                    silence_regions.append((silence_start, silence_end))
                silence_start = None
        
        if silence_start is not None:
            silence_end = len(audio_data) / sample_rate
            if silence_end - silence_start >= min_silence_duration:
                silence_regions.append((silence_start, silence_end))
        
        self._update_progress(f"检测到 {len(silence_regions)} 个静音区域", 30)
        self.logger.info(f"静音区域检测完成: {silence_regions}")
        
        return silence_regions
    
    def find_speech_segments(self, 
                             audio_data: np.ndarray, 
                             sample_rate: int,
                             silence_regions: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
        """
        根据静音区域找到语音片段
        
        Args:
            audio_data: 音频数据
            sample_rate: 采样率
            silence_regions: 静音区域列表
        
        Returns:
            语音片段列表 [(起始时间, 结束时间), ...]
        """
        self._update_progress("正在分析语音片段...", 40)
        
        audio_duration = len(audio_data) / sample_rate
        
        speech_segments = []
        
        if not silence_regions:
            speech_segments.append((0, audio_duration))
            return speech_segments
        
        min_duration = self._min_segment_duration
        
        prev_end = 0
        
        for silence_start, silence_end in silence_regions:
            speech_start = prev_end
            speech_end = silence_start
            
            if speech_end - speech_start >= min_duration:
                speech_segments.append((speech_start, speech_end))
            
            prev_end = silence_end
        
        if audio_duration - prev_end >= min_duration:
            speech_segments.append((prev_end, audio_duration))
        
        self._update_progress(f"找到 {len(speech_segments)} 个语音片段", 60)
        self.logger.info(f"语音片段分析完成: {speech_segments}")
        
        return speech_segments
    
    def cut_audio(self, 
                  audio_data: np.ndarray, 
                  sample_rate: int,
                  segments: List[Tuple[float, float]]) -> List[np.ndarray]:
        """
        按片段切割音频
        
        Args:
            audio_data: 音频数据
            sample_rate: 采样率
            segments: 片段列表 [(起始时间, 结束时间), ...]
        
        Returns:
            切割后的音频片段列表
        """
        self._update_progress("正在切割音频...", 70)
        
        cut_segments = []
        
        for i, (start_time, end_time) in enumerate(segments):
            start_sample = int(start_time * sample_rate)
            end_sample = int(end_time * sample_rate)
            
            segment = audio_data[start_sample:end_sample]
            cut_segments.append(segment)
            
            self.logger.debug(f"片段 {i+1}: {start_time:.2f}s - {end_time:.2f}s, "
                            f"长度: {len(segment)/sample_rate:.2f}s")
        
        self._update_progress(f"音频切割完成，共 {len(cut_segments)} 个片段", 90)
        
        return cut_segments
    
    def save_segments(self, 
                      segments: List[np.ndarray], 
                      output_dir: str,
                      base_name: str,
                      sample_rate: int,
                      create_subfolder: bool = True) -> List[str]:
        """
        保存音频片段到文件
        
        Args:
            segments: 音频片段列表
            output_dir: 输出目录
            base_name: 基础文件名
            sample_rate: 采样率
            create_subfolder: 是否为每个音频文件创建独立子文件夹
        
        Returns:
            保存的文件路径列表
        """
        self._update_progress("正在保存音频片段...", 95)
        
        saved_files = self._output_manager.save_audio_segments(
            segments, output_dir, base_name, sample_rate, create_subfolder
        )
        
        self._update_progress(f"片段保存完成，共 {len(saved_files)} 个文件", 100)
        
        return saved_files
    
    def merge_audio(self, 
                    segments: List[np.ndarray],
                    sample_rate: int = 48000,
                    gap_duration: float = 0.0) -> np.ndarray:
        """
        合并多个音频片段，支持在片段之间添加静音间隔
        
        Args:
            segments: 音频片段列表
            sample_rate: 采样率
            gap_duration: 片段之间的静音间隔时长(秒)，默认0表示无间隔
        
        Returns:
            合并后的音频数据
        """
        self._update_progress("正在合并音频片段...", 80)
        
        if not segments:
            return np.array([])
        
        if gap_duration <= 0:
            merged = np.concatenate(segments)
            self.logger.info(f"音频合并完成，总长度: {len(merged)} 采样点")
            return merged
        
        gap_samples = int(gap_duration * sample_rate)
        
        # 根据音频维度创建相应形状的静音数据
        if segments[0].ndim == 1:
            # 单声道
            silence = np.zeros(gap_samples, dtype=segments[0].dtype)
        else:
            # 立体声或多声道
            silence = np.zeros((gap_samples, segments[0].shape[1]), dtype=segments[0].dtype)
        
        merged_parts = []
        for i, segment in enumerate(segments):
            merged_parts.append(segment)
            if i < len(segments) - 1:
                merged_parts.append(silence)
        
        merged = np.concatenate(merged_parts)
        
        total_duration = len(merged) / sample_rate
        self.logger.info(f"音频合并完成，总长度: {len(merged)} 采样点，"
                        f"总时长: {total_duration:.2f}秒，静音间隔: {gap_duration}秒")
        
        return merged
    
    def save_merged_audio(self, 
                          audio_data: np.ndarray, 
                          output_path: str,
                          sample_rate: int,
                          stem_name: str = "vocals") -> str:
        """
        保存合并后的音频

        Args:
            audio_data: 音频数据
            output_path: 输出文件路径
            sample_rate: 采样率
            stem_name: 音轨名称，用于生成文件名

        Returns:
            保存的文件路径
        """
        self._update_progress("正在保存合并音频...", 90)

        output_dir = os.path.dirname(output_path)
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        base_name = Path(output_path).stem
        output_filename = f"{base_name}_{stem_name}.wav"
        final_output_path = os.path.join(output_dir, output_filename)

        sf.write(final_output_path, audio_data, sample_rate)

        self.logger.info(f"已保存合并音频: {final_output_path}")

        return final_output_path
    
    def process_audio(self, 
                      input_path: str,
                      output_dir: str,
                      merge_output: bool = False,
                      stem_name: str = "vocals",
                      merge_gap: float = 0.0) -> Tuple[List[str], dict]:
        """
        完整音频处理流程

        Args:
            input_path: 输入音频文件路径
            output_dir: 输出目录
            merge_output: 是否合并输出
            stem_name: 音轨名称，用于生成输出文件名
            merge_gap: 合并输出时片段之间的静音间隔(秒)

        Returns:
            Tuple[输出文件路径列表, 处理信息]
        """
        self._update_progress(f"开始处理音频: {input_path}", 0)
        
        try:
            audio_data, sample_rate = sf.read(input_path)
            
            self.logger.info(f"音频加载完成: 采样率={sample_rate}Hz, "
                           f"时长={len(audio_data)/sample_rate:.2f}s")
            
            silence_regions = self.detect_silence(audio_data, sample_rate)
            
            speech_segments = self.find_speech_segments(
                audio_data, sample_rate, silence_regions
            )
            
            cut_segments = self.cut_audio(audio_data, sample_rate, speech_segments)
            
            base_name = Path(input_path).stem
            
            if merge_output:
                merged_audio = self.merge_audio(cut_segments, sample_rate, merge_gap)
                
                if len(merged_audio) == 0:
                    raise ValueError("没有有效的音频片段可合并")
                
                output_path = os.path.join(output_dir, f"{base_name}.wav")
                saved_files = [self.save_merged_audio(
                    merged_audio, output_path, sample_rate, stem_name
                )]
            else:
                saved_files = self.save_segments(
                    cut_segments, output_dir, f"{base_name}_{stem_name}", sample_rate
                )
            
            info = {
                'input_file': input_path,
                'sample_rate': sample_rate,
                'total_duration': len(audio_data) / sample_rate,
                'segments_count': len(cut_segments),
                'silence_regions': len(silence_regions),
                'output_files': saved_files
            }
            
            self._update_progress("处理完成!", 100)
            
            return saved_files, info
            
        except Exception as e:
            self.logger.error(f"音频处理失败: {str(e)}", exc_info=True)
            raise
