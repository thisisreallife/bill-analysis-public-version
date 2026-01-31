"""
工具函数模块
"""
import logging
import os
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple
import yaml


def setup_logging(log_level: str = "INFO") -> logging.Logger:
    """
    设置日志系统
    
    Args:
        log_level: 日志级别
        
    Returns:
        Logger对象
    """
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    return logging.getLogger(__name__)


def load_config(config_path: str = None) -> dict:
    """
    加载配置文件
    若未传入路径，则使用相对于本包所在目录的 config/config.yaml（与运行时的当前工作目录无关）。

    Args:
        config_path: 配置文件路径，默认 None 表示使用 stage2_builder/config/config.yaml

    Returns:
        配置字典
    """
    if config_path is None:
        # PyInstaller 单文件 exe：config 在 datas 的 stage2_builder/config/ 下
        if getattr(sys, "frozen", False):
            config_path = Path(sys._MEIPASS) / "stage2_builder" / "config" / "config.yaml"
        else:
            # 相对于 stage2_builder 目录：src/utils.py -> 上级 -> config/config.yaml
            _root = Path(__file__).resolve().parent.parent
            config_path = _root / "config" / "config.yaml"
    else:
        config_path = Path(config_path)
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except FileNotFoundError:
        raise FileNotFoundError(f"配置文件未找到: {config_path}")
    except yaml.YAMLError as e:
        raise ValueError(f"配置文件格式错误: {e}")


def get_data_path(base_path: str, relative_path: str = "") -> Path:
    """
    获取数据路径
    
    Args:
        base_path: 基础路径
        relative_path: 相对路径
        
    Returns:
        Path对象
    """
    if relative_path:
        return Path(base_path) / relative_path
    return Path(base_path)


def classify_files(
    file_list: List[str],
    alipay_pattern: str = r'alipay_record|支付宝交易明细',
    wechat_pattern: str = r'微信支付账单|微信支付账单流水文件'
) -> Tuple[List[str], List[str]]:
    """
    根据文件名模式分类文件
    
    支持的文件名模式：
    - 支付宝：alipay_record、支付宝交易明细
    - 微信：微信支付账单、微信支付账单流水文件
    
    Args:
        file_list: 文件列表
        alipay_pattern: 支付宝文件匹配模式（支持多个模式，用|分隔）
        wechat_pattern: 微信文件匹配模式（支持多个模式，用|分隔）
        
    Returns:
        (支付宝文件列表, 微信文件列表)
    """
    alipay_regex = re.compile(alipay_pattern, re.IGNORECASE)
    wechat_regex = re.compile(wechat_pattern, re.IGNORECASE)
    
    alipay_files = [f for f in file_list if alipay_regex.search(f)]
    wechat_files = [f for f in file_list if wechat_regex.search(f)]
    
    return alipay_files, wechat_files


def validate_dataframe(df, required_columns: List[str]) -> bool:
    """
    验证DataFrame是否包含必需的列
    
    Args:
        df: 要验证的DataFrame
        required_columns: 必需的列名列表
        
    Returns:
        是否通过验证
    """
    missing_columns = set(required_columns) - set(df.columns)
    if missing_columns:
        raise ValueError(f"缺少必需的列: {missing_columns}")
    return True

