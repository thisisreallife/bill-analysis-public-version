"""
账单分析报告生成脚本
自动生成包含5个部分的HTML报告：
1. 汇总数据
2. 时间序列图
3. 特定周期结果
4. Top5交易明细
5. 全部数据表格（支持筛选和排序）
"""
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional, Callable
import json
import webbrowser
import os

# 添加项目根目录到路径（stage2_builder）
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
# 仓库根目录（上一级），用于解析 data/original data 等路径
REPO_ROOT = Path(__file__).resolve().parent.parent

from src.utils import setup_logging, load_config
from src.data_loader import DataLoader
from src.data_cleaner import DataCleaner
from src.analyzer import BillAnalyzer
import pandas as pd
# 注意：图表通过JavaScript在HTML中生成，不需要导入plotly


def get_quarterly_time_series(analyzer: BillAnalyzer):
    """
    获取季度时间序列数据（总收入、总支出、净支出）
    
    Returns:
        DataFrame包含period, income, expense, net_expense
    """
    data = analyzer.data.copy()
    
    if 'yearquarter' not in data.columns:
        data['yearquarter'] = data['ts'].dt.to_period('Q')
    
    # 按季度汇总
    quarterly = data.groupby('yearquarter').agg({
        'Amount': lambda x: data.loc[x.index[data.loc[x.index, 'Type'] == '收入'], 'Amount'].sum() if 'Type' in data.columns else 0,
    }).reset_index()
    
    # 分别计算收入和支出
    income_data = data[data['Type'] == '收入'].groupby('yearquarter')['Amount'].sum().reset_index()
    income_data.columns = ['yearquarter', 'income']
    
    expense_data = data[data['Type'] == '支出'].groupby('yearquarter')['Amount'].sum().reset_index()
    expense_data.columns = ['yearquarter', 'expense']
    
    # 合并
    quarterly = pd.merge(income_data, expense_data, on='yearquarter', how='outer').fillna(0)
    quarterly['net_expense'] = quarterly['income'] - quarterly['expense']
    quarterly['period'] = quarterly['yearquarter'].astype(str)
    
    return quarterly[['period', 'income', 'expense', 'net_expense']]


# 注意：图表是通过JavaScript在HTML中直接生成的，不需要plotly
# 这个函数保留用于未来可能的服务器端图表生成
def create_time_series_chart(quarterly_data: pd.DataFrame):
    """
    创建时间序列图（净支出/总支出/总收入）
    注意：当前版本使用JavaScript在浏览器中生成图表，此函数未使用
    
    Args:
        quarterly_data: 季度数据DataFrame
        
    Returns:
        None (图表通过JavaScript生成)
    """
    # 图表通过JavaScript在HTML中生成，不需要plotly
    return None


def get_quarterly_statistics(analyzer: BillAnalyzer, start_quarter: str, end_quarter: str) -> dict:
    """
    获取特定季度范围的统计信息
    
    Args:
        analyzer: BillAnalyzer实例
        start_quarter: 起始季度，如 '2024Q1'
        end_quarter: 结束季度，如 '2024Q4'
        
    Returns:
        统计信息字典
    """
    data = analyzer.data.copy()
    
    if 'yearquarter' not in data.columns:
        data['yearquarter'] = data['ts'].dt.to_period('Q')
    
    # 过滤季度范围
    filtered = data[
        (data['yearquarter'].astype(str) >= start_quarter) &
        (data['yearquarter'].astype(str) <= end_quarter)
    ]
    
    stats = {
        'record_count': len(filtered),
        'income': filtered[filtered['Type'] == '收入']['Amount'].sum() if 'Type' in filtered.columns else 0,
        'expense': filtered[filtered['Type'] == '支出']['Amount'].sum() if 'Type' in filtered.columns else 0,
    }
    stats['net_expense'] = stats['income'] - stats['expense']
    
    return stats


def get_all_quarterly_statistics(analyzer: BillAnalyzer) -> dict:
    """
    获取所有季度范围的统计信息（用于前端计算）
    
    Args:
        analyzer: BillAnalyzer实例
        
    Returns:
        字典，key为季度，value为统计信息
    """
    data = analyzer.data.copy()
    
    if 'yearquarter' not in data.columns:
        data['yearquarter'] = data['ts'].dt.to_period('Q')
    
    result = {}
    for quarter in sorted(data['yearquarter'].dropna().unique()):
        quarter_str = str(quarter)
        filtered = data[data['yearquarter'].astype(str) == quarter_str]
        
        result[quarter_str] = {
            'record_count': len(filtered),
            'income': filtered[filtered['Type'] == '收入']['Amount'].sum() if 'Type' in filtered.columns else 0,
            'expense': filtered[filtered['Type'] == '支出']['Amount'].sum() if 'Type' in filtered.columns else 0,
        }
        result[quarter_str]['net_expense'] = result[quarter_str]['income'] - result[quarter_str]['expense']
    
    return result


def get_top5_transactions(analyzer: BillAnalyzer, start_quarter: str, end_quarter: str, transaction_type: str) -> pd.DataFrame:
    """
    获取特定季度范围的Top5交易
    
    Args:
        analyzer: BillAnalyzer实例
        start_quarter: 起始季度
        end_quarter: 结束季度
        transaction_type: '收入' 或 '支出'
        
    Returns:
        Top5交易DataFrame
    """
    data = analyzer.data.copy()
    
    if 'yearquarter' not in data.columns:
        data['yearquarter'] = data['ts'].dt.to_period('Q')
    
    # 过滤季度范围和交易类型
    filtered = data[
        (data['yearquarter'].astype(str) >= start_quarter) &
        (data['yearquarter'].astype(str) <= end_quarter) &
        (data['Type'] == transaction_type)
    ]
    
    # 获取Top5
    if len(filtered) == 0:
        return pd.DataFrame()
    
    top5 = filtered.nlargest(5, 'Amount')
    
    # 选择需要的列
    columns_to_show = ['Time', 'Category', 'Counterparty', 'Detail', 'Amount', 'Platform']
    available_columns = [col for col in columns_to_show if col in top5.columns]
    
    return top5[available_columns].copy()


def get_all_top5_transactions(analyzer: BillAnalyzer) -> dict:
    """
    获取所有季度范围的Top5交易（用于前端显示）
    
    Args:
        analyzer: BillAnalyzer实例
        
    Returns:
        字典，包含所有季度的Top5收入和支出
    """
    data = analyzer.data.copy()
    
    if 'yearquarter' not in data.columns:
        data['yearquarter'] = data['ts'].dt.to_period('Q')
    
    result = {}
    for quarter in sorted(data['yearquarter'].dropna().unique()):
        quarter_str = str(quarter)
        
        # 获取收入Top5
        income_data = data[
            (data['yearquarter'].astype(str) == quarter_str) &
            (data['Type'] == '收入')
        ]
        income_top5 = income_data.nlargest(5, 'Amount') if len(income_data) > 0 else pd.DataFrame()
        
        # 获取支出Top5
        expense_data = data[
            (data['yearquarter'].astype(str) == quarter_str) &
            (data['Type'] == '支出')
        ]
        expense_top5 = expense_data.nlargest(5, 'Amount') if len(expense_data) > 0 else pd.DataFrame()
        
        # 选择存在的列
        columns_to_show = ['Time', 'Category', 'Counterparty', 'Detail', 'Amount', 'Platform']
        available_columns_income = [col for col in columns_to_show if col in income_top5.columns] if len(income_top5) > 0 else []
        available_columns_expense = [col for col in columns_to_show if col in expense_top5.columns] if len(expense_top5) > 0 else []
        
        result[quarter_str] = {
            'income': income_top5[available_columns_income].to_dict('records') if len(income_top5) > 0 and available_columns_income else [],
            'expense': expense_top5[available_columns_expense].to_dict('records') if len(expense_top5) > 0 and available_columns_expense else []
        }
    
    return result


def get_available_quarters(analyzer: BillAnalyzer) -> list:
    """
    获取所有可用的季度列表
    
    Args:
        analyzer: BillAnalyzer实例
        
    Returns:
        季度列表，如 ['2024Q1', '2024Q2', ...]
    """
    data = analyzer.data.copy()
    
    if 'yearquarter' not in data.columns:
        data['yearquarter'] = data['ts'].dt.to_period('Q')
    
    quarters = sorted(data['yearquarter'].dropna().unique().astype(str).tolist())
    return quarters


def generate_html_report(
    analyzer: BillAnalyzer,
    quarterly_data: pd.DataFrame,
    output_path: str = None,
    all_quarterly_stats: dict = None,
    all_top5_data: dict = None
) -> str:
    """
    生成HTML报告（包含5个部分）
    
    Args:
        analyzer: BillAnalyzer实例
        quarterly_data: 季度时间序列数据
        output_path: 输出路径
        all_quarterly_stats: 所有季度的统计数据（如果为None则自动计算）
        all_top5_data: 所有季度的Top5交易数据（如果为None则自动计算）
        
    Returns:
        生成的报告文件路径
    """
    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"output/bill_analysis_report_{timestamp}.html"
    
    # 确保输出目录存在
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    # 获取统计数据
    stats = analyzer.get_summary_statistics()
    
    # 获取可用季度
    available_quarters = get_available_quarters(analyzer)
    
    # 如果没有提供，则计算所有季度的统计数据
    if all_quarterly_stats is None:
        all_quarterly_stats = get_all_quarterly_statistics(analyzer)
    
    # 如果没有提供，则计算所有季度的Top5交易
    if all_top5_data is None:
        all_top5_data = get_all_top5_transactions(analyzer)
    
    # 获取全部数据用于表格显示
    all_data = analyzer.data.copy()
    # 选择要显示的列
    display_columns = ['Time', 'Type', 'Category', 'Counterparty', 'Detail', 'Amount', 'Platform', 'Pay_Channel', 'Status']
    available_display_columns = [col for col in display_columns if col in all_data.columns]
    all_data_display = all_data[available_display_columns].copy()
    # 将NaN替换为空字符串，将时间转换为字符串
    for col in all_data_display.columns:
        # 检查是否是日期时间类型
        if all_data_display[col].dtype.name.startswith('datetime'):
            all_data_display[col] = all_data_display[col].dt.strftime('%Y-%m-%d %H:%M:%S')
        # 将NaN和None替换为空字符串
        all_data_display[col] = all_data_display[col].fillna('')
    # 转换为字典列表，确保所有值都是可序列化的
    all_data_json = []
    for _, row in all_data_display.iterrows():
        record = {}
        for col in available_display_columns:
            val = row[col]
            # 处理各种类型的值
            if pd.isna(val):
                record[col] = ''
            elif isinstance(val, (int, float)):
                record[col] = val
            else:
                record[col] = str(val) if val else ''
        all_data_json.append(record)
    
    # 生成季度选择器的HTML（必须在if语句外定义）
    quarter_options = ''.join([f'<option value="{q}">{q}</option>' for q in available_quarters])
    
    # 生成HTML内容
    timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>账单分析报告 - {timestamp_str}</title>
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
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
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
            background: linear-gradient(135deg, #84fab0 0%, #8fd3f4 100%);
        }}
        .stat-card.expense {{
            background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
        }}
        .stat-card.net {{
            background: linear-gradient(135deg, #a8edea 0%, #fed6e3 100%);
        }}
        .stat-label {{
            font-size: 0.9em;
            color: #666;
            margin-bottom: 10px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }}
        .stat-value {{
            font-size: 1.8em;
            font-weight: bold;
            color: #333;
        }}
        .chart-container {{
            margin: 30px 0;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 10px;
        }}
        .control-group {{
            margin: 20px 0;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 10px;
        }}
        .control-group label {{
            display: block;
            margin-bottom: 10px;
            font-weight: 600;
            color: #667eea;
        }}
        .control-group select {{
            padding: 10px;
            border: 2px solid #667eea;
            border-radius: 5px;
            font-size: 1em;
            width: 200px;
            margin-right: 10px;
        }}
        .control-group button {{
            padding: 10px 20px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 5px;
            font-size: 1em;
            cursor: pointer;
            margin-left: 10px;
        }}
        .control-group button:hover {{
            background: #5568d3;
        }}
        .table-container {{
            overflow-x: auto;
            margin: 20px 0;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            background: white;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background: #667eea;
            color: white;
            font-weight: 600;
        }}
        tr:hover {{
            background: #f5f5f5;
        }}
        .footer {{
            text-align: center;
            padding: 20px;
            color: #666;
            background: #f8f9fa;
        }}
        .no-data {{
            text-align: center;
            padding: 40px;
            color: #999;
            font-style: italic;
        }}
        .filter-container {{
            margin: 20px 0;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 10px;
        }}
        .filter-row {{
            display: flex;
            flex-wrap: wrap;
            gap: 15px;
            margin-bottom: 15px;
            align-items: center;
        }}
        .filter-item {{
            display: flex;
            flex-direction: column;
            min-width: 150px;
        }}
        .filter-item label {{
            font-size: 0.85em;
            color: #666;
            margin-bottom: 5px;
            font-weight: 600;
        }}
        .filter-item input, .filter-item select {{
            padding: 8px;
            border: 2px solid #ddd;
            border-radius: 5px;
            font-size: 0.9em;
        }}
        .filter-item input:focus, .filter-item select:focus {{
            border-color: #667eea;
            outline: none;
        }}
        .filter-buttons {{
            display: flex;
            gap: 10px;
            margin-top: 10px;
        }}
        .filter-buttons button {{
            padding: 10px 20px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 5px;
            font-size: 1em;
            cursor: pointer;
        }}
        .filter-buttons button:hover {{
            background: #5568d3;
        }}
        .filter-buttons button.secondary {{
            background: #6c757d;
        }}
        .filter-buttons button.secondary:hover {{
            background: #5a6268;
        }}
        .data-table-container {{
            overflow-x: auto;
            max-height: 600px;
            overflow-y: auto;
            margin: 20px 0;
            border: 1px solid #ddd;
            border-radius: 10px;
        }}
        .data-table-container table {{
            width: 100%;
            border-collapse: collapse;
        }}
        .data-table-container th {{
            position: sticky;
            top: 0;
            z-index: 10;
            cursor: pointer;
            user-select: none;
        }}
        .data-table-container th:hover {{
            background: #5568d3;
        }}
        .sort-indicator {{
            margin-left: 5px;
            font-size: 0.8em;
        }}
        .pagination {{
            display: flex;
            justify-content: center;
            align-items: center;
            gap: 10px;
            margin: 20px 0;
        }}
        .pagination button {{
            padding: 8px 15px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 5px;
            cursor: pointer;
        }}
        .pagination button:disabled {{
            background: #ccc;
            cursor: not-allowed;
        }}
        .pagination span {{
            color: #666;
        }}
    </style>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 账单分析报告</h1>
            <p>生成时间: {timestamp_str}</p>
        </div>
        
        <div class="content">
            <!-- 第一部分：汇总数据 -->
            <div class="section">
                <h2 class="section-title">📈 第一部分：汇总数据</h2>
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
                        <div class="stat-label">净支出</div>
                        <div class="stat-value">¥{stats.get('net_amount', 0):,.2f}</div>
                    </div>
                </div>
                <div style="padding: 20px; background: #f8f9fa; border-radius: 10px; margin-top: 20px;">
                    <p><strong>时间范围:</strong> {stats.get('date_range', {}).get('start', 'N/A')} 至 {stats.get('date_range', {}).get('end', 'N/A')}</p>
                </div>
            </div>
            
            <!-- 第二部分：时间序列图 -->
            <div class="section">
                <h2 class="section-title">📊 第二部分：时间序列图</h2>
                <div id="timeSeriesChart" class="chart-container">
                    <!-- 图表将通过JavaScript渲染 -->
                </div>
            </div>
            
            <!-- 第三部分：特定周期结果 -->
            <div class="section">
                <h2 class="section-title">📅 第三部分：特定周期结果</h2>
                <div class="control-group">
                    <label>选择时间范围（年-季度）:</label>
                    <select id="quarterStart">
                        {quarter_options}
                    </select>
                    <span>至</span>
                    <select id="quarterEnd">
                        {quarter_options}
                    </select>
                    <button onclick="updateQuarterlyStats()">更新统计</button>
                </div>
                <div id="quarterlyStats" class="stats-grid">
                    <!-- 将通过JavaScript更新 -->
                </div>
            </div>
            
            <!-- 第四部分：Top5交易明细 -->
            <div class="section">
                <h2 class="section-title">🔍 第四部分：Top5交易明细</h2>
                <div class="control-group">
                    <label>选择时间范围:</label>
                    <select id="top5QuarterStart">
                        {quarter_options}
                    </select>
                    <span>至</span>
                    <select id="top5QuarterEnd">
                        {quarter_options}
                    </select>
                    <button onclick="updateTop5Transactions()">更新明细</button>
                </div>
                <div id="top5Tables">
                    <!-- 将通过JavaScript更新 -->
                </div>
            </div>
            
            <!-- 第五部分：全部数据表格 -->
            <div class="section">
                <h2 class="section-title">📋 第五部分：全部数据表格</h2>
                <div class="filter-container">
                    <div class="filter-row">
                        <div class="filter-item">
                            <label>时间</label>
                            <input type="text" id="filterTime" placeholder="筛选时间..." onkeyup="applyFilters()">
                        </div>
                        <div class="filter-item">
                            <label>类型</label>
                            <select id="filterType" onchange="applyFilters()">
                                <option value="">全部</option>
                                <option value="收入">收入</option>
                                <option value="支出">支出</option>
                            </select>
                        </div>
                        <div class="filter-item">
                            <label>类目</label>
                            <input type="text" id="filterCategory" placeholder="筛选类目..." onkeyup="applyFilters()">
                        </div>
                        <div class="filter-item">
                            <label>交易对方</label>
                            <input type="text" id="filterCounterparty" placeholder="筛选交易对方..." onkeyup="applyFilters()">
                        </div>
                        <div class="filter-item">
                            <label>平台</label>
                            <select id="filterPlatform" onchange="applyFilters()">
                                <option value="">全部</option>
                                <option value="wechat">微信</option>
                                <option value="alipay">支付宝</option>
                            </select>
                        </div>
                        <div class="filter-item">
                            <label>金额范围</label>
                            <div style="display: flex; gap: 5px;">
                                <input type="number" id="filterAmountMin" placeholder="最小" style="width: 70px;" onkeyup="applyFilters()">
                                <span>-</span>
                                <input type="number" id="filterAmountMax" placeholder="最大" style="width: 70px;" onkeyup="applyFilters()">
                            </div>
                        </div>
                    </div>
                    <div class="filter-buttons">
                        <button onclick="applyFilters()">应用筛选</button>
                        <button onclick="clearFilters()" class="secondary">清除筛选</button>
                        <button onclick="exportFilteredData()" class="secondary">导出当前数据</button>
                    </div>
                    <div style="margin-top: 10px; color: #666;">
                        <span id="recordCount">显示 0 条记录</span>
                    </div>
                </div>
                <div class="data-table-container">
                    <table id="allDataTable">
                        <thead>
                            <tr>
                                <th onclick="sortTable('Time')">时间 <span class="sort-indicator" id="sort-Time"></span></th>
                                <th onclick="sortTable('Type')">类型 <span class="sort-indicator" id="sort-Type"></span></th>
                                <th onclick="sortTable('Category')">类目 <span class="sort-indicator" id="sort-Category"></span></th>
                                <th onclick="sortTable('Counterparty')">交易对方 <span class="sort-indicator" id="sort-Counterparty"></span></th>
                                <th onclick="sortTable('Detail')">商品说明 <span class="sort-indicator" id="sort-Detail"></span></th>
                                <th onclick="sortTable('Amount')">金额 <span class="sort-indicator" id="sort-Amount"></span></th>
                                <th onclick="sortTable('Platform')">平台 <span class="sort-indicator" id="sort-Platform"></span></th>
                                <th onclick="sortTable('Pay_Channel')">支付方式 <span class="sort-indicator" id="sort-Pay_Channel"></span></th>
                                <th onclick="sortTable('Status')">状态 <span class="sort-indicator" id="sort-Status"></span></th>
                            </tr>
                        </thead>
                        <tbody id="allDataTableBody">
                            <!-- 将通过JavaScript填充 -->
                        </tbody>
                    </table>
                </div>
                <div class="pagination">
                    <button onclick="previousPage()" id="prevPageBtn">上一页</button>
                    <span>第 <span id="currentPage">1</span> 页，共 <span id="totalPages">1</span> 页</span>
                    <button onclick="nextPage()" id="nextPageBtn">下一页</button>
                </div>
            </div>
        </div>
        
        <div class="footer">
            <p>报告生成时间: {timestamp_str}</p>
        </div>
    </div>
    
    <script>
        // 时间序列图数据
        var timeSeriesData = {json.dumps({
            'x': quarterly_data['period'].tolist(),
            'income': quarterly_data['income'].tolist(),
            'expense': quarterly_data['expense'].tolist(),
            'net_expense': quarterly_data['net_expense'].tolist()
        })};
        
        // 渲染时间序列图
        var timeSeriesTrace1 = {{
            x: timeSeriesData.x,
            y: timeSeriesData.income,
            mode: 'lines+markers',
            name: '总收入',
            line: {{color: '#84fab0', width: 2}},
            marker: {{size: 6}}
        }};
        
        var timeSeriesTrace2 = {{
            x: timeSeriesData.x,
            y: timeSeriesData.expense,
            mode: 'lines+markers',
            name: '总支出',
            line: {{color: '#fa709a', width: 2}},
            marker: {{size: 6}}
        }};
        
        var timeSeriesTrace3 = {{
            x: timeSeriesData.x,
            y: timeSeriesData.net_expense,
            mode: 'lines+markers',
            name: '净支出',
            line: {{color: '#667eea', width: 2}},
            marker: {{size: 6}}
        }};
        
        var timeSeriesLayout = {{
            title: '时间序列图：总收入/总支出/净支出',
            xaxis: {{title: '季度'}},
            yaxis: {{title: '金额（元）'}},
            hovermode: 'x unified',
            template: 'plotly_white',
            width: 1200,
            height: 600,
            legend: {{
                orientation: "h",
                yanchor: "bottom",
                y: 1.02,
                xanchor: "right",
                x: 1
            }}
        }};
        
        Plotly.newPlot('timeSeriesChart', [timeSeriesTrace1, timeSeriesTrace2, timeSeriesTrace3], timeSeriesLayout);
        
        // 季度统计数据
        var quarterlyStatsData = {json.dumps(all_quarterly_stats)};
        
        // Top5交易数据
        var top5TransactionsData = {json.dumps(all_top5_data)};
        
        // 全部数据表格相关变量
        var allDataTableData = {json.dumps(all_data_json)};
        var filteredData = allDataTableData;
        var currentPage = 1;
        var recordsPerPage = 50;
        var currentSortColumn = null;
        var currentSortDirection = 'asc';
        
        // 初始化表格
        function initDataTable() {{
            filteredData = allDataTableData;
            currentPage = 1;
            renderTable();
        }}
        
        // 渲染表格
        function renderTable() {{
            var tbody = document.getElementById('allDataTableBody');
            var startIndex = (currentPage - 1) * recordsPerPage;
            var endIndex = startIndex + recordsPerPage;
            var pageData = filteredData.slice(startIndex, endIndex);
            
            var html = '';
            for (var i = 0; i < pageData.length; i++) {{
                var row = pageData[i];
                html += '<tr>';
                html += '<td>' + (row.Time || '-') + '</td>';
                html += '<td>' + (row.Type || '-') + '</td>';
                html += '<td>' + (row.Category || '-') + '</td>';
                html += '<td>' + (row.Counterparty || '-') + '</td>';
                html += '<td>' + (row.Detail || '-') + '</td>';
                html += '<td>¥' + (parseFloat(row.Amount) || 0).toFixed(2) + '</td>';
                html += '<td>' + (row.Platform || '-') + '</td>';
                html += '<td>' + (row.Pay_Channel || '-') + '</td>';
                html += '<td>' + (row.Status || '-') + '</td>';
                html += '</tr>';
            }}
            tbody.innerHTML = html;
            
            // 更新分页信息
            var totalPages = Math.ceil(filteredData.length / recordsPerPage);
            document.getElementById('currentPage').textContent = currentPage;
            document.getElementById('totalPages').textContent = totalPages;
            document.getElementById('prevPageBtn').disabled = currentPage === 1;
            document.getElementById('nextPageBtn').disabled = currentPage >= totalPages;
            document.getElementById('recordCount').textContent = '显示 ' + filteredData.length + ' 条记录（共 ' + allDataTableData.length + ' 条）';
            
            // 更新排序指示器
            updateSortIndicators();
        }}
        
        // 应用筛选
        function applyFilters() {{
            var filterTime = document.getElementById('filterTime').value.toLowerCase();
            var filterType = document.getElementById('filterType').value;
            var filterCategory = document.getElementById('filterCategory').value.toLowerCase();
            var filterCounterparty = document.getElementById('filterCounterparty').value.toLowerCase();
            var filterPlatform = document.getElementById('filterPlatform').value;
            var filterAmountMin = parseFloat(document.getElementById('filterAmountMin').value) || -Infinity;
            var filterAmountMax = parseFloat(document.getElementById('filterAmountMax').value) || Infinity;
            
            filteredData = allDataTableData.filter(function(row) {{
                if (filterTime && !(row.Time || '').toLowerCase().includes(filterTime)) return false;
                if (filterType && row.Type !== filterType) return false;
                if (filterCategory && !(row.Category || '').toLowerCase().includes(filterCategory)) return false;
                if (filterCounterparty && !(row.Counterparty || '').toLowerCase().includes(filterCounterparty)) return false;
                if (filterPlatform && row.Platform !== filterPlatform) return false;
                var amount = parseFloat(row.Amount) || 0;
                if (amount < filterAmountMin || amount > filterAmountMax) return false;
                return true;
            }});
            
            currentPage = 1;
            renderTable();
        }}
        
        // 清除筛选
        function clearFilters() {{
            document.getElementById('filterTime').value = '';
            document.getElementById('filterType').value = '';
            document.getElementById('filterCategory').value = '';
            document.getElementById('filterCounterparty').value = '';
            document.getElementById('filterPlatform').value = '';
            document.getElementById('filterAmountMin').value = '';
            document.getElementById('filterAmountMax').value = '';
            filteredData = allDataTableData;
            currentPage = 1;
            renderTable();
        }}
        
        // 排序表格
        function sortTable(column) {{
            if (currentSortColumn === column) {{
                currentSortDirection = currentSortDirection === 'asc' ? 'desc' : 'asc';
            }} else {{
                currentSortColumn = column;
                currentSortDirection = 'asc';
            }}
            
            filteredData.sort(function(a, b) {{
                var aVal = a[column] || '';
                var bVal = b[column] || '';
                
                // 如果是数字列（Amount），进行数值比较
                if (column === 'Amount') {{
                    aVal = parseFloat(aVal) || 0;
                    bVal = parseFloat(bVal) || 0;
                    return currentSortDirection === 'asc' ? aVal - bVal : bVal - aVal;
                }}
                
                // 字符串比较
                aVal = String(aVal).toLowerCase();
                bVal = String(bVal).toLowerCase();
                
                if (currentSortDirection === 'asc') {{
                    return aVal > bVal ? 1 : (aVal < bVal ? -1 : 0);
                }} else {{
                    return aVal < bVal ? 1 : (aVal > bVal ? -1 : 0);
                }}
            }});
            
            currentPage = 1;
            renderTable();
        }}
        
        // 更新排序指示器
        function updateSortIndicators() {{
            // 清除所有指示器
            var indicators = document.querySelectorAll('.sort-indicator');
            for (var i = 0; i < indicators.length; i++) {{
                indicators[i].textContent = '';
            }}
            
            // 设置当前排序列的指示器
            if (currentSortColumn) {{
                var indicator = document.getElementById('sort-' + currentSortColumn);
                if (indicator) {{
                    indicator.textContent = currentSortDirection === 'asc' ? '↑' : '↓';
                }}
            }}
        }}
        
        // 分页功能
        function previousPage() {{
            if (currentPage > 1) {{
                currentPage--;
                renderTable();
            }}
        }}
        
        function nextPage() {{
            var totalPages = Math.ceil(filteredData.length / recordsPerPage);
            if (currentPage < totalPages) {{
                currentPage++;
                renderTable();
            }}
        }}
        
        // 导出筛选后的数据
        function exportFilteredData() {{
            if (filteredData.length === 0) {{
                alert('没有数据可导出');
                return;
            }}
            
            // 创建CSV内容
            var headers = ['时间', '类型', '类目', '交易对方', '商品说明', '金额', '平台', '支付方式', '状态'];
            var csvContent = headers.join(',') + '\\n';
            
            for (var i = 0; i < filteredData.length; i++) {{
                var row = filteredData[i];
                var csvRow = [
                    '"' + (row.Time || '') + '"',
                    '"' + (row.Type || '') + '"',
                    '"' + (row.Category || '') + '"',
                    '"' + (row.Counterparty || '') + '"',
                    '"' + (row.Detail || '') + '"',
                    (parseFloat(row.Amount) || 0).toFixed(2),
                    '"' + (row.Platform || '') + '"',
                    '"' + (row.Pay_Channel || '') + '"',
                    '"' + (row.Status || '') + '"'
                ];
                csvContent += csvRow.join(',') + '\\n';
            }}
            
            // 创建下载链接
            var blob = new Blob(['\\ufeff' + csvContent], {{ type: 'text/csv;charset=utf-8;' }});
            var link = document.createElement('a');
            var url = URL.createObjectURL(blob);
            link.setAttribute('href', url);
            link.setAttribute('download', '账单数据_' + new Date().toISOString().slice(0, 10) + '.csv');
            link.style.visibility = 'hidden';
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
        }}
        
        function updateQuarterlyStats() {{
            var startQuarter = document.getElementById('quarterStart').value;
            var endQuarter = document.getElementById('quarterEnd').value;
            
            var recordCount = 0;
            var income = 0;
            var expense = 0;
            
            // 遍历所有季度，累加范围内的数据
            for (var quarter in quarterlyStatsData) {{
                if (quarter >= startQuarter && quarter <= endQuarter) {{
                    var stats = quarterlyStatsData[quarter];
                    recordCount += stats.record_count || 0;
                    income += stats.income || 0;
                    expense += stats.expense || 0;
                }}
            }}
            
            var netExpense = income - expense;
            
            var html = `
                <div class="stat-card">
                    <div class="stat-label">记录数</div>
                    <div class="stat-value">${{recordCount.toLocaleString()}}</div>
                </div>
                <div class="stat-card income">
                    <div class="stat-label">总收入</div>
                    <div class="stat-value">¥${{income.toFixed(2)}}</div>
                </div>
                <div class="stat-card expense">
                    <div class="stat-label">总支出</div>
                    <div class="stat-value">¥${{expense.toFixed(2)}}</div>
                </div>
                <div class="stat-card net">
                    <div class="stat-label">净支出</div>
                    <div class="stat-value">¥${{netExpense.toFixed(2)}}</div>
                </div>
            `;
            
            document.getElementById('quarterlyStats').innerHTML = html;
        }}
        
        function updateTop5Transactions() {{
            var startQuarter = document.getElementById('top5QuarterStart').value;
            var endQuarter = document.getElementById('top5QuarterEnd').value;
            
            // 收集范围内的所有交易
            var allIncome = [];
            var allExpense = [];
            
            for (var quarter in top5TransactionsData) {{
                if (quarter >= startQuarter && quarter <= endQuarter) {{
                    var data = top5TransactionsData[quarter];
                    if (data.income) {{
                        allIncome = allIncome.concat(data.income);
                    }}
                    if (data.expense) {{
                        allExpense = allExpense.concat(data.expense);
                    }}
                }}
            }}
            
            // 按金额排序并取Top5
            allIncome.sort(function(a, b) {{ return (b.Amount || 0) - (a.Amount || 0); }});
            allExpense.sort(function(a, b) {{ return (b.Amount || 0) - (a.Amount || 0); }});
            
            var top5Income = allIncome.slice(0, 5);
            var top5Expense = allExpense.slice(0, 5);
            
            // 生成表格HTML
            var html = '';
            
            // 收入Top5表格
            html += '<div class="table-container" style="margin-bottom: 30px;">';
            html += '<h3 style="color: #667eea; margin-bottom: 15px;">收入 Top 5</h3>';
            if (top5Income.length > 0) {{
                html += '<table><thead><tr><th>时间</th><th>类目</th><th>交易对方</th><th>商品说明</th><th>金额</th><th>平台</th></tr></thead><tbody>';
                for (var i = 0; i < top5Income.length; i++) {{
                    var item = top5Income[i];
                    html += '<tr>';
                    html += '<td>' + (item.Time || '-') + '</td>';
                    html += '<td>' + (item.Category || '-') + '</td>';
                    html += '<td>' + (item.Counterparty || '-') + '</td>';
                    html += '<td>' + (item.Detail || '-') + '</td>';
                    html += '<td>¥' + (item.Amount || 0).toFixed(2) + '</td>';
                    html += '<td>' + (item.Platform || '-') + '</td>';
                    html += '</tr>';
                }}
                html += '</tbody></table>';
            }} else {{
                html += '<div class="no-data">该时间段内无收入记录</div>';
            }}
            html += '</div>';
            
            // 支出Top5表格
            html += '<div class="table-container">';
            html += '<h3 style="color: #667eea; margin-bottom: 15px;">支出 Top 5</h3>';
            if (top5Expense.length > 0) {{
                html += '<table><thead><tr><th>时间</th><th>类目</th><th>交易对方</th><th>商品说明</th><th>金额</th><th>平台</th></tr></thead><tbody>';
                for (var i = 0; i < top5Expense.length; i++) {{
                    var item = top5Expense[i];
                    html += '<tr>';
                    html += '<td>' + (item.Time || '-') + '</td>';
                    html += '<td>' + (item.Category || '-') + '</td>';
                    html += '<td>' + (item.Counterparty || '-') + '</td>';
                    html += '<td>' + (item.Detail || '-') + '</td>';
                    html += '<td>¥' + (item.Amount || 0).toFixed(2) + '</td>';
                    html += '<td>' + (item.Platform || '-') + '</td>';
                    html += '</tr>';
                }}
                html += '</tbody></table>';
            }} else {{
                html += '<div class="no-data">该时间段内无支出记录</div>';
            }}
            html += '</div>';
            
            document.getElementById('top5Tables').innerHTML = html;
        }}
        
        // 初始化：设置默认值为第一个和最后一个季度
        window.onload = function() {{
            var quarters = {json.dumps(available_quarters)};
            if (quarters.length > 0) {{
                document.getElementById('quarterStart').value = quarters[0];
                document.getElementById('quarterEnd').value = quarters[quarters.length - 1];
                document.getElementById('top5QuarterStart').value = quarters[0];
                document.getElementById('top5QuarterEnd').value = quarters[quarters.length - 1];
                updateQuarterlyStats();
            }}
            // 初始化数据表格
            initDataTable();
        }};
    </script>
</body>
</html>"""
    
    # 保存文件
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    return output_path


def run_analysis_from_path(
    data_path: str,
    config_path: Optional[str] = None,
    output_dir: Optional[str] = None,
    open_browser: bool = True,
    step_callback: Optional[Callable[[str], None]] = None,
) -> str:
    """
    对指定数据目录运行分析并生成 HTML 报告（不依赖 config 的 original_data_path）。

    Args:
        data_path: 解压后的数据目录（包含支付宝/微信 CSV 的路径）。
        config_path: 配置文件路径，None 时使用 stage2_builder/config/config.yaml。
        output_dir: 报告输出目录，None 时使用 config 的 output_path 或 'output'。
        open_browser: 是否在生成后用默认浏览器打开报告。
        step_callback: 可选，每完成一步调用 callback(步骤描述)，供 GUI 展示中间结果。

    Returns:
        生成的 HTML 报告文件路径。
    """
    logger = setup_logging("INFO")

    def step(msg: str) -> None:
        logger.info(msg)
        if step_callback:
            step_callback(msg)

    try:
        step("加载配置文件...")
        config = load_config(config_path)

        data_path_resolved = Path(data_path)
        if not data_path_resolved.is_absolute():
            data_path_resolved = REPO_ROOT / data_path
        data_path_str = str(data_path_resolved)

        if output_dir is None:
            output_dir = config.get("data", {}).get("output_path", "output")
        out_path = Path(output_dir)
        if not out_path.is_absolute():
            out_path = REPO_ROOT / output_dir
        out_path.mkdir(parents=True, exist_ok=True)

        step("初始化数据加载器...")
        loader = DataLoader(config)
        step("开始加载数据...")
        alipay_data, wechat_data = loader.load_all_data(data_path_str)

        step("开始清洗数据...")
        cleaner = DataCleaner(config)
        cleaned_data = cleaner.clean_all(
            wechat_data,
            alipay_data,
            add_manual=True,
            process_time=True,
            process_amount=True,
            filter_valid=True,
        )

        step("开始分析数据...")
        analyzer = BillAnalyzer(cleaned_data, config)
        stats = analyzer.get_summary_statistics()
        step(f"  总记录数: {stats.get('total_records', 0)}")
        step(f"  总收入: ¥{stats.get('income', 0):,.2f}")
        step(f"  总支出: ¥{stats.get('expense', 0):,.2f}")
        step(f"  净支出: ¥{stats.get('net_amount', 0):,.2f}")

        step("生成季度时间序列数据...")
        quarterly_data = get_quarterly_time_series(analyzer)
        step("计算所有季度的统计数据...")
        all_quarterly_stats = get_all_quarterly_statistics(analyzer)
        step("计算所有季度的 Top5 交易...")
        all_top5_data = get_all_top5_transactions(analyzer)

        step("生成 HTML 报告...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = f"bill_analysis_report_{timestamp}.html"
        report_path = str(out_path / report_filename)
        generate_html_report(
            analyzer, quarterly_data, report_path,
            all_quarterly_stats, all_top5_data
        )
        step(f"报告已保存至: {report_path}")

        if open_browser:
            try:
                abs_path = os.path.abspath(report_path)
                if os.name == "nt":
                    file_url = f"file:///{abs_path.replace(os.sep, '/')}"
                else:
                    file_url = f"file://{abs_path}"
                webbrowser.open(file_url)
                step("报告已在浏览器中打开")
            except Exception as e:
                logger.warning(f"无法自动打开浏览器: {e}")

        return report_path
    except Exception as e:
        logger.error(f"程序执行失败: {e}", exc_info=True)
        raise


def main():
    """主函数"""
    # 设置日志
    logger = setup_logging("INFO")
    logger.info("=" * 50)
    logger.info("账单分析报告生成")
    logger.info("=" * 50)
    
    try:
        # 加载配置
        logger.info("加载配置文件...")
        config = load_config()
        
        # 初始化组件
        logger.info("初始化数据加载器...")
        loader = DataLoader(config)
        
        logger.info("初始化数据清洗器...")
        cleaner = DataCleaner(config)
        
        # 加载数据（默认使用项目根目录下的 data/original data）
        logger.info("开始加载数据...")
        data_path = config.get('data', {}).get('original_data_path', 'data/original data')
        if not Path(data_path).is_absolute():
            data_path = str(REPO_ROOT / data_path)
        alipay_data, wechat_data = loader.load_all_data(data_path)
        
        # 清洗数据
        logger.info("开始清洗数据...")
        cleaned_data = cleaner.clean_all(
            wechat_data,
            alipay_data,
            add_manual=True,
            process_time=True,
            process_amount=True,
            filter_valid=True
        )
        
        # 分析数据
        logger.info("开始分析数据...")
        analyzer = BillAnalyzer(cleaned_data, config)
        stats = analyzer.get_summary_statistics()
        
        logger.info("统计信息:")
        logger.info(f"  总记录数: {stats.get('total_records', 0)}")
        logger.info(f"  总收入: ¥{stats.get('income', 0):,.2f}")
        logger.info(f"  总支出: ¥{stats.get('expense', 0):,.2f}")
        logger.info(f"  净支出: ¥{stats.get('net_amount', 0):,.2f}")
        
        # 获取季度时间序列数据
        logger.info("生成季度时间序列数据...")
        quarterly_data = get_quarterly_time_series(analyzer)
        logger.info(f"  季度数: {len(quarterly_data)}")
        
        # 获取所有季度的统计数据
        logger.info("计算所有季度的统计数据...")
        all_quarterly_stats = get_all_quarterly_statistics(analyzer)
        
        # 获取所有季度的Top5交易
        logger.info("计算所有季度的Top5交易...")
        all_top5_data = get_all_top5_transactions(analyzer)
        
        # 生成HTML报告
        logger.info("生成HTML报告...")
        report_path = generate_html_report(analyzer, quarterly_data, None, all_quarterly_stats, all_top5_data)
        logger.info(f"报告已保存至: {report_path}")
        
        # 自动在浏览器中打开报告
        try:
            # 转换为绝对路径
            abs_path = os.path.abspath(report_path)
            # 使用 file:// 协议打开本地文件
            # Windows路径需要特殊处理
            if os.name == 'nt':  # Windows系统
                file_url = f"file:///{abs_path.replace(os.sep, '/')}"
            else:  # Unix/Linux/Mac系统
                file_url = f"file://{abs_path}"
            logger.info(f"正在浏览器中打开报告...")
            webbrowser.open(file_url)
            logger.info(f"报告已在浏览器中打开")
        except Exception as e:
            logger.warning(f"无法自动打开浏览器: {e}")
            logger.info(f"请手动打开文件: {abs_path if 'abs_path' in locals() else report_path}")
        
        logger.info("=" * 50)
        logger.info("报告生成完成！")
        logger.info("=" * 50)
        
        return report_path
        
    except Exception as e:
        logger.error(f"程序执行失败: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()

