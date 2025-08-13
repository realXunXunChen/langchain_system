import logging
import os
from logging.handlers import RotatingFileHandler
import json
from datetime import datetime
from typing import Any, Dict

# 日志配置常量
LOG_DIR = "logs"
LOG_LEVEL = logging.INFO
MAX_LOG_SIZE = 10 * 1024 * 1024  # 10MB
BACKUP_COUNT = 5

def setup_logger(service_name: str, log_level: int = None) -> logging.Logger:
    """
    设置并返回一个配置好的日志记录器
    
    Args:
        service_name: 服务名称，用于日志文件命名
        log_level: 日志级别，默认使用全局配置
    
    Returns:
        配置好的日志记录器
    """
    # 确保日志目录存在
    os.makedirs(LOG_DIR, exist_ok=True)
    
    # 创建日志记录器
    logger = logging.getLogger(service_name)
    logger.setLevel(log_level or LOG_LEVEL)
    
    # 避免重复添加处理器
    if logger.handlers:
        return logger
    
    # 创建格式化器
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 创建文件处理器（带轮转）
    log_file = os.path.join(LOG_DIR, f"{service_name}.log")
    file_handler = RotatingFileHandler(
        log_file, 
        maxBytes=MAX_LOG_SIZE, 
        backupCount=BACKUP_COUNT
    )
    file_handler.setLevel(log_level or LOG_LEVEL)
    file_handler.setFormatter(formatter)
    
    # 创建控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level or LOG_LEVEL)
    console_handler.setFormatter(formatter)
    
    # 添加处理器到日志记录器
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger

def log_request_response(logger: logging.Logger, request: Dict[str, Any], response: Dict[str, Any], duration: float):
    """
    记录请求和响应信息
    
    Args:
        logger: 日志记录器
        request: 请求数据
        response: 响应数据
        duration: 请求处理时间（秒）
    """
    log_data = {
        "event": "request_response",
        "timestamp": datetime.now().isoformat(),
        "request": request,
        "response": response,
        "duration_ms": round(duration * 1000, 2)
    }
    logger.info(json.dumps(log_data, ensure_ascii=False))

def log_error(logger: logging.Logger, error: Exception, context: Dict[str, Any] = None):
    """
    记录错误信息
    
    Args:
        logger: 日志记录器
        error: 异常对象
        context: 错误上下文信息
    """
    log_data = {
        "event": "error",
        "timestamp": datetime.now().isoformat(),
        "error_type": type(error).__name__,
        "error_message": str(error),
        "context": context or {}
    }
    logger.error(json.dumps(log_data, ensure_ascii=False))