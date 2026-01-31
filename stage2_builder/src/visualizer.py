"""
可视化模块
提供各种图表生成功能
"""
import logging
from typing import Optional, Dict
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

logger = logging.getLogger(__name__)


class Visualizer:
    """可视化器"""
    
    def __init__(self, config: dict):
        """
        初始化可视化器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.viz_config = config.get('visualization', {})
        self.theme = self.viz_config.get('theme', 'plotly_white')
        self.width = self.viz_config.get('figure_width', 1200)
        self.height = self.viz_config.get('figure_height', 600)
    
    def plot_time_series(
        self,
        data: pd.DataFrame,
        x_column: str = 'period',
        y_column: str = 'amount',
        title: str = '时间序列图',
        show: bool = False
    ) -> go.Figure:
        """
        绘制时间序列图
        
        Args:
            data: 时间序列DataFrame
            x_column: X轴列名
            y_column: Y轴列名
            title: 图表标题
            show: 是否显示图表
            
        Returns:
            Plotly Figure对象
        """
        fig = px.line(
            data,
            x=x_column,
            y=y_column,
            title=title,
            labels={x_column: '时间', y_column: '金额（元）'}
        )
        
        fig.update_layout(
            template=self.theme,
            width=self.width,
            height=self.height,
            xaxis_title='时间',
            yaxis_title='金额（元）',
            hovermode='x unified'
        )
        
        if show:
            fig.show()
        
        return fig
    
    def plot_category_bar(
        self,
        data: pd.DataFrame,
        x_column: str = 'Category',
        y_column: str = 'Total_Amount',
        title: str = '类目分析',
        top_n: int = 10,
        show: bool = False
    ) -> go.Figure:
        """
        绘制类目柱状图
        
        Args:
            data: 类目分析DataFrame
            x_column: X轴列名
            y_column: Y轴列名
            title: 图表标题
            top_n: 显示前N个类目
            show: 是否显示图表
            
        Returns:
            Plotly Figure对象
        """
        # 取前N个
        plot_data = data.head(top_n).copy()
        
        fig = px.bar(
            plot_data,
            x=x_column,
            y=y_column,
            title=title,
            labels={x_column: '类目', y_column: '金额（元）'}
        )
        
        fig.update_layout(
            template=self.theme,
            width=self.width,
            height=self.height,
            xaxis_title='类目',
            yaxis_title='金额（元）',
            xaxis={'categoryorder': 'total descending'}
        )
        
        if show:
            fig.show()
        
        return fig
    
    def plot_pie_chart(
        self,
        data: pd.DataFrame,
        values_column: str,
        names_column: str,
        title: str = '分布图',
        show: bool = False
    ) -> go.Figure:
        """
        绘制饼图
        
        Args:
            data: DataFrame
            values_column: 数值列名
            names_column: 名称列名
            title: 图表标题
            show: 是否显示图表
            
        Returns:
            Plotly Figure对象
        """
        fig = px.pie(
            data,
            values=values_column,
            names=names_column,
            title=title
        )
        
        fig.update_layout(
            template=self.theme,
            width=self.width,
            height=self.height
        )
        
        if show:
            fig.show()
        
        return fig
    
    def plot_platform_comparison(
        self,
        data: pd.DataFrame,
        show: bool = False
    ) -> go.Figure:
        """
        绘制平台对比图
        
        Args:
            data: 包含Platform列的DataFrame
            show: 是否显示图表
            
        Returns:
            Plotly Figure对象
        """
        if 'Platform' not in data.columns:
            raise ValueError("数据中缺少Platform字段")
        
        platform_stats = data.groupby('Platform').agg({
            'Amount': 'sum',
            'Amount_Modify': 'sum' if 'Amount_Modify' in data.columns else 'sum'
        }).reset_index()
        
        fig = px.bar(
            platform_stats,
            x='Platform',
            y='Amount',
            title='平台消费对比',
            labels={'Platform': '平台', 'Amount': '金额（元）'}
        )
        
        fig.update_layout(
            template=self.theme,
            width=self.width,
            height=self.height
        )
        
        if show:
            fig.show()
        
        return fig
    
    def plot_income_expense_comparison(
        self,
        data: pd.DataFrame,
        period_column: str = 'yearquarter',
        show: bool = False
    ) -> go.Figure:
        """
        绘制收支对比图
        
        Args:
            data: DataFrame
            period_column: 时间段列名
            show: 是否显示图表
            
        Returns:
            Plotly Figure对象
        """
        if 'Type' not in data.columns or period_column not in data.columns:
            raise ValueError(f"数据中缺少必需字段")
        
        # 按时间段和类型汇总
        summary = data.groupby([period_column, 'Type'])['Amount'].sum().reset_index()
        summary[period_column] = summary[period_column].astype(str)
        
        fig = px.bar(
            summary,
            x=period_column,
            y='Amount',
            color='Type',
            title='收支对比',
            labels={period_column: '时间段', 'Amount': '金额（元）'},
            barmode='group'
        )
        
        fig.update_layout(
            template=self.theme,
            width=self.width,
            height=self.height
        )
        
        if show:
            fig.show()
        
        return fig
    
    def create_dashboard(
        self,
        analyzer,
        show: bool = False
    ) -> Dict[str, go.Figure]:
        """
        创建仪表板（包含多个图表）
        
        Args:
            analyzer: BillAnalyzer实例
            show: 是否显示图表
            
        Returns:
            图表字典
        """
        figures = {}
        
        try:
            # 时间序列图
            time_series_data = analyzer.get_time_series_data()
            figures['time_series'] = self.plot_time_series(
                time_series_data,
                title='消费时间序列',
                show=show
            )
        except Exception as e:
            logger.error(f"创建时间序列图失败: {e}")
        
        try:
            # 类目分析图
            category_data = analyzer.get_category_analysis(top_n=10)
            if not category_data.empty:
                figures['category'] = self.plot_category_bar(
                    category_data,
                    title='类目消费Top 10',
                    show=show
                )
        except Exception as e:
            logger.error(f"创建类目分析图失败: {e}")
        
        try:
            # 平台对比图
            if 'Platform' in analyzer.data.columns:
                figures['platform'] = self.plot_platform_comparison(
                    analyzer.data,
                    show=show
                )
        except Exception as e:
            logger.error(f"创建平台对比图失败: {e}")
        
        try:
            # 收支对比图
            if 'yearquarter' in analyzer.data.columns:
                figures['income_expense'] = self.plot_income_expense_comparison(
                    analyzer.data,
                    show=show
                )
        except Exception as e:
            logger.error(f"创建收支对比图失败: {e}")
        
        return figures

