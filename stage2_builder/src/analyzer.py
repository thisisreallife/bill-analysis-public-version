"""
数据分析模块
提供各种分析功能
"""
import logging
from typing import Optional, Dict, List
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


class BillAnalyzer:
    """账单分析器"""
    
    def __init__(self, data: pd.DataFrame, config: dict):
        """
        初始化分析器
        
        Args:
            data: 清洗后的数据DataFrame
            config: 配置字典
        """
        self.data = data.copy()
        self.config = config
        self.analysis_config = config.get('analysis', {})
    
    def get_summary_statistics(self) -> Dict:
        """
        获取汇总统计信息
        
        Returns:
            统计信息字典
        """
        stats = {}
        
        # 基本统计
        stats['total_records'] = len(self.data)
        stats['date_range'] = {
            'start': self.data['ts'].min() if 'ts' in self.data.columns else None,
            'end': self.data['ts'].max() if 'ts' in self.data.columns else None
        }
        
        # 金额统计
        if 'Amount_Modify' in self.data.columns:
            stats['total_amount'] = self.data['Amount_Modify'].sum()
            stats['income'] = self.data[self.data['Type'] == '收入']['Amount'].sum() if 'Type' in self.data.columns else 0
            stats['expense'] = self.data[self.data['Type'] == '支出']['Amount'].sum() if 'Type' in self.data.columns else 0
            stats['net_amount'] = stats['income'] - stats['expense']
        
        # 平台统计
        if 'Platform' in self.data.columns:
            stats['platform_distribution'] = self.data['Platform'].value_counts().to_dict()
        
        # 类型统计
        if 'Type' in self.data.columns:
            stats['type_distribution'] = self.data['Type'].value_counts().to_dict()
        
        # 状态统计
        if 'Status' in self.data.columns:
            stats['status_distribution'] = self.data['Status'].value_counts().to_dict()
        
        return stats
    
    def get_time_series_data(
        self,
        frequency: str = 'Q',
        amount_column: str = 'Amount_Modify'
    ) -> pd.DataFrame:
        """
        获取时间序列数据
        
        Args:
            frequency: 时间频率 ('Q', 'M', 'Y', 'W', 'D')
            amount_column: 金额列名
            
        Returns:
            时间序列DataFrame
        """
        if 'ts' not in self.data.columns:
            raise ValueError("数据中缺少时间字段 'ts'")
        
        if amount_column not in self.data.columns:
            raise ValueError(f"数据中缺少金额字段 '{amount_column}'")
        
        # 根据频率设置period列
        period_col = None
        if frequency == 'Q' and 'yearquarter' in self.data.columns:
            period_col = 'yearquarter'
        elif frequency == 'M' and 'yearmonth' in self.data.columns:
            period_col = 'yearmonth'
        elif frequency == 'Y' and 'year' in self.data.columns:
            period_col = 'year'
        elif frequency == 'W' and 'yearweek' in self.data.columns:
            period_col = 'yearweek'
        elif frequency == 'D' and 'date' in self.data.columns:
            period_col = 'date'
        else:
            # 动态创建period列
            if frequency == 'Q':
                self.data['yearquarter'] = self.data['ts'].dt.to_period('Q')
                period_col = 'yearquarter'
            elif frequency == 'M':
                self.data['yearmonth'] = self.data['ts'].dt.to_period('M')
                period_col = 'yearmonth'
            elif frequency == 'Y':
                self.data['year'] = self.data['ts'].dt.to_period('Y')
                period_col = 'year'
            elif frequency == 'W':
                self.data['yearweek'] = self.data['ts'].dt.to_period('W')
                period_col = 'yearweek'
            elif frequency == 'D':
                self.data['date'] = self.data['ts'].dt.date
                period_col = 'date'
        
        # 按时间分组汇总
        time_series = self.data.groupby(period_col)[amount_column].sum().reset_index()
        time_series.columns = ['period', 'amount']
        time_series['period'] = time_series['period'].astype(str)
        
        return time_series
    
    def get_category_analysis(
        self,
        top_n: int = 10,
        transaction_type: Optional[str] = None
    ) -> pd.DataFrame:
        """
        获取类目分析
        
        Args:
            top_n: 返回前N个类目
            transaction_type: 交易类型 ('收入' 或 '支出')，None表示全部
            
        Returns:
            类目分析DataFrame
        """
        df = self.data.copy()
        
        # 过滤交易类型
        if transaction_type:
            df = df[df['Type'] == transaction_type]
        
        if 'Category' not in df.columns:
            logger.warning("数据中缺少Category字段")
            return pd.DataFrame()
        
        # 按类目汇总
        category_stats = df.groupby('Category').agg({
            'Amount': ['sum', 'count', 'mean'],
            'Amount_Modify': 'sum' if 'Amount_Modify' in df.columns else 'sum'
        }).reset_index()
        
        # 扁平化列名
        category_stats.columns = ['Category', 'Total_Amount', 'Count', 'Avg_Amount', 'Net_Amount']
        
        # 排序并取前N
        category_stats = category_stats.sort_values('Total_Amount', ascending=False).head(top_n)
        
        return category_stats
    
    def get_top_transactions(
        self,
        top_n: int = 10,
        transaction_type: Optional[str] = None,
        sort_by: str = 'Amount'
    ) -> pd.DataFrame:
        """
        获取最大金额的交易
        
        Args:
            top_n: 返回前N条
            transaction_type: 交易类型
            sort_by: 排序字段
            
        Returns:
            交易DataFrame
        """
        df = self.data.copy()
        
        if transaction_type:
            df = df[df['Type'] == transaction_type]
        
        if sort_by not in df.columns:
            sort_by = 'Amount'
        
        result = df.nlargest(top_n, sort_by)
        return result
    
    def get_period_analysis(
        self,
        period: str,
        transaction_type: Optional[str] = None
    ) -> pd.DataFrame:
        """
        获取特定时间段的分析
        
        Args:
            period: 时间段，如 '2024Q2'
            transaction_type: 交易类型
            
        Returns:
            分析结果DataFrame
        """
        df = self.data.copy()
        
        # 过滤时间段
        if 'yearquarter' in df.columns:
            df = df[df['yearquarter'].astype(str) == period]
        
        if transaction_type:
            df = df[df['Type'] == transaction_type]
        
        return df
    
    def detect_change_points(self) -> List:
        """
        变点检测（待实现）
        
        Returns:
            变点列表
        """
        # TODO: 实现变点检测算法
        logger.warning("变点检测功能尚未实现")
        return []
    
    def stl_decomposition(self) -> Dict:
        """
        STL时间序列分解（待实现）
        
        Returns:
            分解结果字典
        """
        # TODO: 实现STL分解
        logger.warning("STL分解功能尚未实现")
        return {}

