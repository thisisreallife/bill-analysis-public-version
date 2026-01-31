"""
数据加载模块
负责从CSV文件加载支付宝和微信账单数据
"""
import logging
import os
from pathlib import Path
from typing import List, Optional, Tuple
import pandas as pd
import numpy as np

from .utils import classify_files, validate_dataframe, get_data_path

logger = logging.getLogger(__name__)


class DataLoader:
    """数据加载器"""
    
    def __init__(self, config: dict):
        """
        初始化数据加载器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.data_config = config.get('data', {})
        self.alipay_config = self.data_config.get('alipay', {})
        self.wechat_config = self.data_config.get('wechat', {})
        
    def load_alipay_files(
        self,
        data_path: Optional[str] = None,
        file_list: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        加载支付宝账单文件
        
        Args:
            data_path: 数据目录路径，如果为None则使用配置中的路径
            file_list: 要加载的文件列表，如果为None则自动查找所有支付宝文件
            
        Returns:
            合并后的DataFrame
        """
        if data_path is None:
            data_path = self.data_config.get('original_data_path', 'data/original data')
        
        data_path = get_data_path(data_path)
        
        if not data_path.exists():
            raise FileNotFoundError(f"数据目录不存在: {data_path}")
        
        # 如果没有提供文件列表，自动查找
        if file_list is None:
            all_files = os.listdir(data_path)
            file_list, _ = classify_files(all_files)
        
        if not file_list:
            logger.warning("未找到支付宝文件")
            return pd.DataFrame()
        
        dfs = []
        for file in file_list:
            try:
                file_path = data_path / file
                if not file_path.exists():
                    logger.warning(f"文件不存在: {file_path}")
                    continue
                
                df = pd.read_csv(
                    file_path,
                    skiprows=self.alipay_config.get('skip_rows', 24),
                    encoding=self.alipay_config.get('encoding', 'GBK'),
                    sep=self.alipay_config.get('sep', ',|\\t,'),
                    engine=self.alipay_config.get('engine', 'python')
                )
                dfs.append(df)
                logger.info(f"成功加载支付宝文件: {file}, 记录数: {len(df)}")
            except Exception as e:
                logger.error(f"加载支付宝文件失败 {file}: {e}")
                continue
        
        if not dfs:
            raise ValueError("没有成功加载任何支付宝文件")
        
        result = pd.concat(dfs, ignore_index=True)
        logger.info(f"支付宝数据加载完成，总记录数: {len(result)}")
        return result
    
    def load_wechat_files(
        self,
        data_path: Optional[str] = None,
        file_list: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        加载微信账单文件
        
        Args:
            data_path: 数据目录路径
            file_list: 要加载的文件列表
            
        Returns:
            合并后的DataFrame
        """
        if data_path is None:
            data_path = self.data_config.get('original_data_path', 'data/original data')
        
        data_path = get_data_path(data_path)
        
        if not data_path.exists():
            raise FileNotFoundError(f"数据目录不存在: {data_path}")
        
        # 如果没有提供文件列表，自动查找
        if file_list is None:
            all_files = os.listdir(data_path)
            _, file_list = classify_files(all_files)
        
        if not file_list:
            logger.warning("未找到微信文件")
            return pd.DataFrame()
        
        dfs = []
        special_files = self.wechat_config.get('special_files', {})
        
        for file in file_list:
            try:
                file_path = data_path / file
                if not file_path.exists():
                    logger.warning(f"文件不存在: {file_path}")
                    continue
                
                # 检查文件扩展名，判断是Excel还是CSV
                file_ext = file_path.suffix.lower()
                
                # 检查是否是特殊文件
                file_config = special_files.get(file, {})
                
                df = None
                last_error = None
                
                # 如果是Excel文件（.xlsx, .xls），使用read_excel
                if file_ext in ['.xlsx', '.xls']:
                    logger.info(f"检测到Excel文件: {file}")
                    # 尝试不同的skiprows读取Excel
                    excel_read_params_list = [
                        {'skiprows': file_config.get('skip_rows', self.wechat_config.get('skip_rows', 16))},
                        {'skiprows': 0},
                        {'skiprows': 1},
                        {'skiprows': 16},
                        {'skiprows': 17}
                    ]
                    
                    for read_params in excel_read_params_list:
                        try:
                            df = pd.read_excel(file_path, **read_params)
                            # 检查是否包含预期的列名
                            if df is not None and len(df) > 0:
                                if '交易时间' in df.columns or '交易类型' in df.columns:
                                    logger.info(f"成功读取Excel文件，使用skiprows={read_params.get('skiprows', 0)}")
                                    break
                                elif len(df.columns) > 5:  # 如果列数足够多，可能是正确的
                                    logger.info(f"成功读取Excel文件（列数检查），使用skiprows={read_params.get('skiprows', 0)}")
                                    break
                        except Exception as e:
                            last_error = e
                            continue
                
                # 如果是CSV文件，使用原有的CSV读取逻辑
                else:
                    # 尝试多种方式读取文件
                    read_params_list = [
                        {
                            'skiprows': file_config.get('skip_rows', self.wechat_config.get('skip_rows', 16)),
                            'encoding': file_config.get('encoding', self.wechat_config.get('encoding', 'utf-8')),
                            'sep': file_config.get('sep', self.wechat_config.get('sep', ',')),
                            'engine': file_config.get('engine', self.wechat_config.get('engine', 'python'))
                        },
                        {
                            'skiprows': file_config.get('skip_rows', self.wechat_config.get('skip_rows', 16)),
                            'encoding': 'utf-8',
                            'sep': ',',
                            'engine': 'python'
                        },
                        {
                            'skiprows': file_config.get('skip_rows', self.wechat_config.get('skip_rows', 16)),
                            'encoding': 'gbk',
                            'sep': ',',
                            'engine': 'python'
                        },
                        {
                            'skiprows': file_config.get('skip_rows', self.wechat_config.get('skip_rows', 16)),
                            'encoding': 'utf-8',
                            'sep': '\t',
                            'engine': 'python'
                        }
                    ]
                    
                    # 对于pandas >= 1.3，尝试使用on_bad_lines
                    try:
                        read_params_list_v2 = [
                            {
                                'skiprows': file_config.get('skip_rows', self.wechat_config.get('skip_rows', 16)),
                                'encoding': 'utf-8',
                                'sep': ',',
                                'engine': 'python',
                                'on_bad_lines': 'skip'
                            },
                            {
                                'skiprows': file_config.get('skip_rows', self.wechat_config.get('skip_rows', 16)),
                                'encoding': 'gbk',
                                'sep': ',',
                                'engine': 'python',
                                'on_bad_lines': 'skip'
                            }
                        ]
                        read_params_list = read_params_list_v2 + read_params_list
                    except:
                        pass
                    
                    # 对于pandas < 1.3，尝试使用error_bad_lines
                    try:
                        read_params_list_v1 = [
                            {
                                'skiprows': file_config.get('skip_rows', self.wechat_config.get('skip_rows', 16)),
                                'encoding': 'utf-8',
                                'sep': ',',
                                'engine': 'python',
                                'error_bad_lines': False,
                                'warn_bad_lines': False
                            }
                        ]
                        read_params_list = read_params_list_v1 + read_params_list
                    except:
                        pass
                    
                    for read_params in read_params_list:
                        try:
                            df = pd.read_csv(file_path, **read_params)
                            if df is not None and len(df) > 0:
                                break
                        except Exception as e:
                            last_error = e
                            continue
                
                if df is None or len(df) == 0:
                    logger.error(f"加载微信文件失败 {file}: 所有读取方式都失败，最后错误: {last_error}")
                    continue
                
                # 处理交易单号和商户单号中的制表符
                if '交易单号' in df.columns:
                    df['交易单号'] = df['交易单号'].astype(str).str.strip('\t')
                if '商户单号' in df.columns:
                    df['商户单号'] = df['商户单号'].astype(str).str.strip('\t')
                
                dfs.append(df)
                logger.info(f"成功加载微信文件: {file}, 记录数: {len(df)}")
            except Exception as e:
                logger.error(f"加载微信文件失败 {file}: {e}")
                continue
        
        if not dfs:
            raise ValueError("没有成功加载任何微信文件")
        
        result = pd.concat(dfs, ignore_index=True)
        logger.info(f"微信数据加载完成，总记录数: {len(result)}")
        return result
    
    def load_all_data(
        self,
        data_path: Optional[str] = None
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        加载所有数据
        
        Args:
            data_path: 数据目录路径
            
        Returns:
            (支付宝DataFrame, 微信DataFrame)
        """
        alipay_data = self.load_alipay_files(data_path)
        wechat_data = self.load_wechat_files(data_path)
        
        return alipay_data, wechat_data

