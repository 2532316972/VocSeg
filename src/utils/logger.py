"""
日志管理模块

提供统一的日志记录功能，支持控制台和文件输出，
分级记录：debug/info/warning/error/critical
"""

import os
import logging
from datetime import datetime
from typing import Optional
from colorlog import ColoredFormatter


class LoggerManager:
    """
    日志管理器类
    
    提供完整的日志记录功能，支持多级别日志输出，
    自动创建日志文件，按日期分割日志
    """
    
    _instance = None
    _logger: Optional[logging.Logger] = None
    
    def __new__(cls):
        """单例模式，确保全局只有一个日志管理器"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """初始化日志管理器"""
        if self._logger is None:
            self._setup_logger()
    
    def _setup_logger(self) -> None:
        """
        设置日志记录器
        
        配置控制台输出和文件输出，使用彩色格式
        """
        self._logger = logging.getLogger('AudioVocalCutter')
        self._logger.setLevel(logging.DEBUG)
        
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        logs_dir = os.path.join(project_root, 'logs')
        
        if not os.path.exists(logs_dir):
            os.makedirs(logs_dir)
        
        current_date = datetime.now().strftime('%Y%m%d')
        log_file = os.path.join(logs_dir, f'AudioVocalCutter_{current_date}.log')
        
        console_handler = self._create_console_handler()
        file_handler = self._create_file_handler(log_file)
        
        self._logger.addHandler(console_handler)
        self._logger.addHandler(file_handler)
    
    def _create_console_handler(self) -> logging.Handler:
        """
        创建控制台日志处理器
        
        Returns:
            配置好的控制台处理器
        """
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        formatter = ColoredFormatter(
            '%(log_color)s[%(asctime)s] [%(levelname)s] %(message)s',
            datefmt='%H:%M:%S',
            log_colors={
                'DEBUG': 'cyan',
                'INFO': 'green',
                'WARNING': 'yellow',
                'ERROR': 'red',
                'CRITICAL': 'bold_red'
            }
        )
        console_handler.setFormatter(formatter)
        
        return console_handler
    
    def _create_file_handler(self, log_file: str) -> logging.Handler:
        """
        创建文件日志处理器
        
        Args:
            log_file: 日志文件路径
        
        Returns:
            配置好的文件处理器
        """
        file_handler = logging.FileHandler(
            log_file, 
            encoding='utf-8',
            mode='a'
        )
        file_handler.setLevel(logging.DEBUG)
        
        file_formatter = logging.Formatter(
            '[%(asctime)s] [%(levelname)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)
        
        return file_handler
    
    def get_logger(self) -> logging.Logger:
        """
        获取日志记录器实例
        
        Returns:
            配置好的日志记录器
        """
        return self._logger
    
    def debug(self, message: str) -> None:
        """记录调试级别日志"""
        self._logger.debug(message)
    
    def info(self, message: str) -> None:
        """记录信息级别日志"""
        self._logger.info(message)
    
    def warning(self, message: str) -> None:
        """记录警告级别日志"""
        self._logger.warning(message)
    
    def error(self, message: str, exc_info: bool = True) -> None:
        """
        记录错误级别日志
        
        Args:
            message: 日志消息
            exc_info: 是否包含异常信息
        """
        self._logger.error(message, exc_info=exc_info)
    
    def critical(self, message: str, exc_info: bool = True) -> None:
        """
        记录严重错误级别日志
        
        Args:
            message: 日志消息
            exc_info: 是否包含异常信息
        """
        self._logger.critical(message, exc_info=exc_info)
    
    def log_exception(self, message: str, exception: Exception) -> None:
        """
        记录异常堆栈信息
        
        Args:
            message: 日志消息
            exception: 异常对象
        """
        self.error(f"{message}: {str(exception)}", exc_info=True)
