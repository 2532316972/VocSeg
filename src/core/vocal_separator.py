"""
人声分离模块

使用Demucs模型从音频中分离人声部分，
支持多种模型选择和CPU/CUDA加速
"""

import os
import torch
import numpy as np
import soundfile as sf
from demucs import pretrained
from demucs.apply import apply_model
from typing import Optional, Tuple, Callable
from pathlib import Path

from utils.logger import LoggerManager
from utils.config import ConfigManager

# 设置模型缓存目录到项目目录，避免占用系统盘空间
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_MODELS_DIR = os.path.join(_PROJECT_ROOT, 'models')
os.makedirs(_MODELS_DIR, exist_ok=True)
os.environ['TORCH_HOME'] = _MODELS_DIR
os.environ['HUGGINGFACE_HUB_CACHE'] = _MODELS_DIR
torch.hub.set_dir(_MODELS_DIR)


class VocalSeparator:
    """
    人声分离器类
    
    使用Demucs AI模型从音频中提取人声部分，
    支持多种预训练模型和计算设备选择
    """
    
    def __init__(self, 
                 progress_callback: Optional[Callable[[str, float], None]] = None,
                 model: str = "htdemucs",
                 device: str = "cpu"):
        """
        初始化人声分离器
        
        Args:
            progress_callback: 进度回调函数 (message, progress)
            model: 分离模型名称
            device: 计算设备 (cpu/cuda)
        """
        self.logger = LoggerManager().get_logger()
        self.config = ConfigManager()
        self.progress_callback = progress_callback
        self._model = None
        self._model_name = model
        
        # 检查CUDA是否可用
        cuda_available = torch.cuda.is_available()
        if device == "cuda" and not cuda_available:
            self.logger.warning(f"CUDA不可用，回退到CPU模式")
            self._device = "cpu"
        else:
            self._device = device
        
        self.logger.info(f"初始化人声分离器，模型: {self._model_name}, 请求设备: {device}, 实际设备: {self._device}, CUDA可用: {cuda_available}")
    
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
    
    def _load_model(self) -> None:
        """加载Demucs模型"""
        if self._model is not None:
            return
        
        self._update_progress("正在加载Demucs模型...", 5)
        
        try:
            model_name = self._model_name
            
            self.logger.info(f"加载模型: {model_name}, 设备: {self._device}")
            
            self._model = pretrained.get_model(model_name)
            
            if self._device == "cuda":
                self._model.to(self._device)
            
            self._update_progress("模型加载完成", 15)
            self.logger.info("模型加载成功")
            
        except Exception as e:
            error_msg = f"模型加载失败: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            raise RuntimeError(error_msg) from e
    
    def separate_vocals(self, audio_path: str, stem_index: int = 0) -> Tuple[str, list]:
        """
        从音频文件中分离指定轨道
        
        Args:
            audio_path: 音频文件路径
            stem_index: 轨道索引 (0=vocals, 1=drums, 2=bass, 3=other)
        
        Returns:
            Tuple[分离的音频临时文件路径列表, 处理信息]
        """
        stem_names = ['other', 'drums', 'bass', 'vocals']
        stem_name = stem_names[stem_index] if stem_index < len(stem_names) else 'other'
        
        self._update_progress(f"开始处理音频: {audio_path}", 0)
        
        audio_file = Path(audio_path)
        if not audio_file.exists():
            error_msg = f"音频文件不存在: {audio_path}"
            self.logger.error(error_msg)
            raise FileNotFoundError(error_msg)
        
        try:
            self._load_model()
            
            self._update_progress("正在分离人声...", 20)
            self.logger.info(f"分离人声: {audio_file.name}")
            
            audio_data, sr = sf.read(str(audio_file))
            
            self.logger.info(f"原始音频形状: {audio_data.shape}")
            
            audio_tensor = torch.from_numpy(audio_data.copy()).float()
            
            if audio_data.ndim == 1:
                audio_tensor = audio_tensor.unsqueeze(0).unsqueeze(0)
            elif audio_data.ndim == 2:
                if audio_data.shape[1] == 1:
                    audio_tensor = audio_tensor.permute(1, 0).unsqueeze(0)
                else:
                    audio_tensor = audio_tensor.permute(1, 0).unsqueeze(0)
            else:
                audio_tensor = audio_tensor.unsqueeze(0)
            
            if audio_tensor.shape[1] == 1:
                audio_tensor = audio_tensor.repeat(1, 2, 1)
            
            self.logger.info(f"处理后音频形状: {audio_tensor.shape}")
            
            self._update_progress("正在应用模型...", 40)
            
            stems = apply_model(
                self._model, 
                audio_tensor, 
                device=self._device,
                progress=False
            )
            
            self._update_progress(f"正在保存 {stem_name} 轨道...", 80)
            
            if not os.path.exists('temp'):
                os.makedirs('temp')
            
            vocal_files = []
            
            self.logger.info(f"输出轨道: {stem_name} (索引: {stem_index})")
            
            if stems.shape[1] > stem_index:
                stem_data = stems[0, stem_index].cpu().numpy()
                stem_path = f"temp/{audio_file.stem}_{stem_name}.wav"
                
                if len(stem_data.shape) == 1:
                    stem_data = stem_data.reshape(1, -1)
                
                sf.write(stem_path, stem_data.T, sr)
                vocal_files.append(stem_path)
                self.logger.info(f"{stem_name} 轨道已保存: {stem_path}")
            else:
                self.logger.warning(f"未找到 {stem_name} 轨道，可用轨道数: {stems.shape[1]}")
                raise ValueError(f"未找到 {stem_name} 轨道，可用轨道数: {stems.shape[1]}")
            
            self._update_progress("轨道分离完成", 100)
            
            return vocal_files, {
                'sample_rate': sr,
                'separated_stems': ['vocals', 'drums', 'bass', 'other']
            }
            
        except Exception as e:
            error_msg = f"人声分离失败: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            raise RuntimeError(error_msg) from e
    
    def get_available_models(self) -> list:
        """
        获取可用的Demucs模型列表
        
        Returns:
            可用模型名称列表
        """
        return ['htdemucs', 'htdemucs_ft', 'mdx', 'mdx_extra', 'mjx_extra']
    
    def cleanup(self) -> None:
        """清理资源"""
        if self._model is not None:
            del self._model
            self._model = None
            self.logger.info("分离器资源已清理")
