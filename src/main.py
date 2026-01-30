"""
音频切割 - 程序入口

主程序入口文件，负责初始化应用程序并显示主窗口
"""

import sys
import os

# 添加项目根目录到 Python 路径
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from gui.main_window import run_app
from utils.logger import LoggerManager


def check_environment():
    """
    检查运行环境，记录Python和PyTorch信息
    
    Returns:
        dict: 环境信息字典
    """
    import platform
    import torch
    
    env_info = {
        'python_version': platform.python_version(),
        'python_executable': sys.executable,
        'torch_version': torch.__version__,
        'cuda_available': torch.cuda.is_available(),
        'cuda_version': None,
        'gpu_name': None,
        'is_cuda_build': '+cu' in torch.__version__
    }
    
    if env_info['cuda_available']:
        env_info['cuda_version'] = torch.version.cuda
        env_info['gpu_name'] = torch.cuda.get_device_name(0)
    
    return env_info


def log_environment(logger, env_info):
    """
    记录环境信息到日志
    
    Args:
        logger: 日志记录器
        env_info: 环境信息字典
    """
    logger.info("=" * 60)
    logger.info("音频切割启动")
    logger.info("=" * 60)
    logger.info(f"Python版本: {env_info['python_version']}")
    logger.info(f"Python路径: {env_info['python_executable']}")
    logger.info(f"PyTorch版本: {env_info['torch_version']}")
    logger.info(f"CUDA编译版本: {'是' if env_info['is_cuda_build'] else '否'}")
    logger.info(f"CUDA可用: {env_info['cuda_available']}")
    
    if env_info['cuda_available']:
        logger.info(f"CUDA版本: {env_info['cuda_version']}")
        logger.info(f"GPU设备: {env_info['gpu_name']}")
    elif env_info['is_cuda_build']:
        logger.warning("PyTorch是CUDA版本但GPU不可用，请检查显卡驱动")
    else:
        logger.warning("当前使用CPU版PyTorch，GPU加速不可用")
    
    logger.info("=" * 60)


def main():
    """
    主函数
    
    初始化日志系统、检查环境并启动应用程序
    """
    logger = LoggerManager().get_logger()
    
    try:
        # 检查并记录环境信息
        env_info = check_environment()
        log_environment(logger, env_info)
        
        # 创建模型目录
        if not os.path.exists('models'):
            os.makedirs('models')
            logger.info("创建模型目录: models/")
        
        # 启动应用程序
        run_app()
        
    except KeyboardInterrupt:
        logger.info("用户中断程序")
        sys.exit(0)
    except Exception as e:
        logger.error(f"程序发生异常: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
