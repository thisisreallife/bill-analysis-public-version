"""
报告生成模块
生成HTML分析报告
"""
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional
import pandas as pd

from .visualizer import Visualizer
from .analyzer import BillAnalyzer

logger = logging.getLogger(__name__)


class ReportGenerator:
    """报告生成器"""
    
    def __init__(self, config: dict):
        """
        初始化报告生成器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.report_config = config.get('report', {})
        self.output_dir = Path(self.report_config.get('output_dir', 'output'))
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_html_report(
        self,
        analyzer: BillAnalyzer,
        visualizer: Visualizer,
        output_path: Optional[str] = None
    ) -> str:
        """
        生成HTML报告
        
        Args:
            analyzer: BillAnalyzer实例
            visualizer: Visualizer实例
            output_path: 输出路径，如果为None则自动生成
            
        Returns:
            生成的报告文件路径
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"bill_analysis_report_{timestamp}.html"
        else:
            output_path = Path(output_path)
        
        # 获取统计数据
        stats = analyzer.get_summary_statistics()
        
        # 生成图表
        figures = visualizer.create_dashboard(analyzer, show=False)
        
        # 生成HTML内容
        html_content = self._generate_html_content(stats, figures, analyzer)
        
        # 保存文件
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        logger.info(f"报告已生成: {output_path}")
        return str(output_path)
    
    def _generate_html_content(
        self,
        stats: Dict,
        figures: Dict,
        analyzer: BillAnalyzer
    ) -> str:
        """
        生成HTML内容
        
        Args:
            stats: 统计数据
            figures: 图表字典
            analyzer: BillAnalyzer实例
            
        Returns:
            HTML字符串
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>账单分析报告 - {timestamp}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            color: #333;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 10px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }}
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
        }}
        .header p {{
            font-size: 1.1em;
            opacity: 0.9;
        }}
        .content {{
            padding: 30px;
        }}
        .section {{
            margin-bottom: 40px;
        }}
        .section-title {{
            font-size: 1.8em;
            color: #667eea;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 3px solid #667eea;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .stat-card {{
            background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            text-align: center;
        }}
        .stat-card.income {{
            background: linear-gradient(135deg, #a8edea 0%, #fed6e3 100%);
        }}
        .stat-card.expense {{
            background: linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%);
        }}
        .stat-card.net {{
            background: linear-gradient(135deg, #d299c2 0%, #fef9d7 100%);
        }}
        .stat-value {{
            font-size: 2em;
            font-weight: bold;
            margin: 10px 0;
        }}
        .stat-label {{
            font-size: 1.1em;
            color: #666;
        }}
        .chart-container {{
            margin: 30px 0;
            padding: 20px;
            background: #f9f9f9;
            border-radius: 10px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background-color: #667eea;
            color: white;
        }}
        tr:hover {{
            background-color: #f5f5f5;
        }}
    </style>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 账单分析报告</h1>
            <p>生成时间: {timestamp}</p>
        </div>
        <div class="content">
            <!-- 统计概览 -->
            <div class="section">
                <h2 class="section-title">📈 统计概览</h2>
                <div class="stats-grid">
                    <div class="stat-card">
                        <div class="stat-label">总记录数</div>
                        <div class="stat-value">{stats.get('total_records', 0):,}</div>
                    </div>
                    <div class="stat-card income">
                        <div class="stat-label">总收入</div>
                        <div class="stat-value">¥{stats.get('income', 0):,.2f}</div>
                    </div>
                    <div class="stat-card expense">
                        <div class="stat-label">总支出</div>
                        <div class="stat-value">¥{stats.get('expense', 0):,.2f}</div>
                    </div>
                    <div class="stat-card net">
                        <div class="stat-label">净金额</div>
                        <div class="stat-value">¥{stats.get('net_amount', 0):,.2f}</div>
                    </div>
                </div>
            </div>
"""
        
        # 添加时间范围
        if stats.get('date_range'):
            date_range = stats['date_range']
            html += f"""
            <div class="section">
                <h2 class="section-title">📅 时间范围</h2>
                <p><strong>开始时间:</strong> {date_range.get('start', 'N/A')}</p>
                <p><strong>结束时间:</strong> {date_range.get('end', 'N/A')}</p>
            </div>
"""
        
        # 添加图表
        if figures:
            html += """
            <div class="section">
                <h2 class="section-title">📊 可视化分析</h2>
"""
            for fig_name, fig in figures.items():
                fig_json = fig.to_json()
                html += f"""
                <div class="chart-container">
                    <div id="chart_{fig_name}"></div>
                </div>
                <script>
                    var figure_{fig_name} = {fig_json};
                    Plotly.newPlot('chart_{fig_name}', figure_{fig_name}.data, figure_{fig_name}.layout);
                </script>
"""
            html += """
            </div>
"""
        
        # 添加类目分析表格
        try:
            category_data = analyzer.get_category_analysis(top_n=15)
            if not category_data.empty:
                html += """
            <div class="section">
                <h2 class="section-title">🏷️ 类目分析 Top 15</h2>
                <table>
                    <thead>
                        <tr>
                            <th>类目</th>
                            <th>总金额</th>
                            <th>交易次数</th>
                            <th>平均金额</th>
                        </tr>
                    </thead>
                    <tbody>
"""
                for _, row in category_data.iterrows():
                    html += f"""
                        <tr>
                            <td>{row['Category']}</td>
                            <td>¥{row['Total_Amount']:,.2f}</td>
                            <td>{int(row['Count'])}</td>
                            <td>¥{row['Avg_Amount']:,.2f}</td>
                        </tr>
"""
                html += """
                    </tbody>
                </table>
            </div>
"""
        except Exception as e:
            logger.warning(f"生成类目分析表格失败: {e}")
        
        html += """
        </div>
    </div>
</body>
</html>
"""
        return html

