"""
数据清洗模块
负责清洗和标准化账单数据
"""
import logging
from typing import Optional
import pandas as pd
import numpy as np

from .utils import validate_dataframe

logger = logging.getLogger(__name__)


class DataCleaner:
    """数据清洗器"""
    
    def __init__(self, config: dict):
        """
        初始化数据清洗器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.field_mapping = config.get('field_mapping', {})
        self.wechat_mapping = self.field_mapping.get('wechat', {})
        self.alipay_mapping = self.field_mapping.get('alipay', {})
        self.manual_data = config.get('manual_data', [])
    
    def clean_wechat_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        清洗微信数据
        
        Args:
            df: 原始微信DataFrame
            
        Returns:
            清洗后的DataFrame
        """
        # 复制数据避免SettingWithCopyWarning
        df = df.copy()
        
        # 选择需要的列
        required_columns = list(self.wechat_mapping.keys())
        missing_columns = set(required_columns) - set(df.columns)
        if missing_columns:
            logger.warning(f"微信数据缺少列: {missing_columns}")
            # 只使用存在的列
            available_columns = [col for col in required_columns if col in df.columns]
            df = df[available_columns].copy()
            # 更新映射
            mapping = {k: v for k, v in self.wechat_mapping.items() if k in available_columns}
        else:
            df = df[required_columns].copy()
            mapping = self.wechat_mapping
        
        # 重命名列
        df.rename(columns=mapping, inplace=True)
        
        # 处理金额字段
        if 'Amount' in df.columns:
            df['Amount'] = df['Amount'].astype(str).str.replace('¥', '').str.strip()
            df['Amount'] = pd.to_numeric(df['Amount'], errors='coerce')
        
        # 添加平台标识
        df['Platform'] = 'wechat'
        
        logger.info(f"微信数据清洗完成，记录数: {len(df)}")
        return df
    
    def clean_alipay_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        清洗支付宝数据
        
        Args:
            df: 原始支付宝DataFrame
            
        Returns:
            清洗后的DataFrame
        """
        # 复制数据避免SettingWithCopyWarning
        df = df.copy()
        
        # 选择需要的列
        required_columns = list(self.alipay_mapping.keys())
        missing_columns = set(required_columns) - set(df.columns)
        if missing_columns:
            logger.warning(f"支付宝数据缺少列: {missing_columns}")
            # 只使用存在的列
            available_columns = [col for col in required_columns if col in df.columns]
            df = df[available_columns].copy()
            # 更新映射
            mapping = {k: v for k, v in self.alipay_mapping.items() if k in available_columns}
        else:
            df = df[required_columns].copy()
            mapping = self.alipay_mapping
        
        # 重命名列
        df.rename(columns=mapping, inplace=True)
        
        # 处理金额字段（支付宝可能已经是数字）
        if 'Amount' in df.columns:
            if df['Amount'].dtype == 'object':
                df['Amount'] = df['Amount'].astype(str).str.replace('¥', '').str.replace(',', '').str.strip()
            df['Amount'] = pd.to_numeric(df['Amount'], errors='coerce')
            # 填充NaN值为0
            df['Amount'] = df['Amount'].fillna(0)
        
        # 添加平台标识
        df['Platform'] = 'alipay'
        
        logger.info(f"支付宝数据清洗完成，记录数: {len(df)}")
        return df
    
    def merge_data(
        self,
        wechat_df: pd.DataFrame,
        alipay_df: pd.DataFrame
    ) -> pd.DataFrame:
        """
        合并微信和支付宝数据
        
        Args:
            wechat_df: 清洗后的微信DataFrame
            alipay_df: 清洗后的支付宝DataFrame
            
        Returns:
            合并后的DataFrame
        """
        # 确保列名一致
        wechat_cols = set(wechat_df.columns)
        alipay_cols = set(alipay_df.columns)
        
        if wechat_cols != alipay_cols:
            # 找出缺失的列并填充NaN
            missing_in_wechat = alipay_cols - wechat_cols
            missing_in_alipay = wechat_cols - alipay_cols
            
            for col in missing_in_wechat:
                wechat_df[col] = np.nan
            for col in missing_in_alipay:
                alipay_df[col] = np.nan
        
        # 确保列顺序一致
        all_columns = sorted(list(set(wechat_df.columns) | set(alipay_df.columns)))
        wechat_df = wechat_df.reindex(columns=all_columns)
        alipay_df = alipay_df.reindex(columns=all_columns)
        
        merged_df = pd.concat([wechat_df, alipay_df], ignore_index=True)
        logger.info(f"数据合并完成，总记录数: {len(merged_df)}")
        
        return merged_df
    
    def add_manual_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        添加手动输入的数据（如转账记录）
        
        Args:
            df: 现有DataFrame
            
        Returns:
            添加手动数据后的DataFrame
        """
        if not self.manual_data:
            return df
        
        # 手动数据的列顺序（与config.yaml中的顺序一致）
        manual_columns = [
            'Time', 'Category', 'Counterparty', 'Detail', 'Type', 'Amount',
            'Pay_Channel', 'Status', 'Trans_id', 'Poi_id', 'Remark', 'Platform'
        ]
        
        # 创建手动数据DataFrame，使用明确的列顺序
        manual_df = pd.DataFrame(
            self.manual_data,
            columns=manual_columns
        )
        
        # 处理NaN值（将字符串'null'和'None'转换为NaN）
        manual_df = manual_df.replace('null', np.nan)
        manual_df = manual_df.replace('None', np.nan)
        manual_df = manual_df.replace({None: np.nan})
        
        # 确保手动数据DataFrame的列顺序与主DataFrame一致
        # 如果主DataFrame有额外的列，手动数据中这些列会被填充为NaN
        # 如果手动数据有主DataFrame没有的列，这些列会被忽略
        current_columns = df.columns.tolist()
        manual_df = manual_df.reindex(columns=current_columns, fill_value=np.nan)
        
        result = pd.concat([df, manual_df], ignore_index=True)
        logger.info(f"添加手动数据完成，新增记录数: {len(manual_df)}")
        
        return result
    
    def process_time_fields(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        处理时间字段
        
        Args:
            df: DataFrame
            
        Returns:
            处理后的DataFrame
        """
        df = df.copy()
        
        if 'Time' in df.columns:
            # 转换为datetime
            df['ts'] = pd.to_datetime(df['Time'], format='mixed', errors='coerce')
            
            # 添加时间相关字段
            frequency = self.config.get('analysis', {}).get('time_series', {}).get('frequency', 'Q')
            if frequency == 'Q':
                df['yearquarter'] = df['ts'].dt.to_period('Q')
            elif frequency == 'M':
                df['yearmonth'] = df['ts'].dt.to_period('M')
            elif frequency == 'Y':
                df['year'] = df['ts'].dt.to_period('Y')
            elif frequency == 'W':
                df['yearweek'] = df['ts'].dt.to_period('W')
            elif frequency == 'D':
                df['date'] = df['ts'].dt.date
        
        return df
    
    def process_amount_fields(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        处理金额字段，生成Amount_Modify（收入为正，支出为负）
        
        Args:
            df: DataFrame
            
        Returns:
            处理后的DataFrame
        """
        df = df.copy()
        
        if 'Type' in df.columns and 'Amount' in df.columns:
            # 确保Amount是数值类型
            if df['Amount'].dtype == 'object':
                # 如果是字符串类型，尝试转换
                df['Amount'] = df['Amount'].astype(str).str.replace('¥', '').str.replace(',', '').str.strip()
                df['Amount'] = pd.to_numeric(df['Amount'], errors='coerce')
            elif df['Amount'].dtype not in ['int64', 'float64', 'int32', 'float32']:
                # 如果不是数值类型，尝试转换
                df['Amount'] = pd.to_numeric(df['Amount'], errors='coerce')
            
            # 填充NaN值为0
            df['Amount'] = df['Amount'].fillna(0)
            
            conditions = [
                (df['Type'] == '收入'),
                (df['Type'] == '支出')
            ]
            values = [
                df['Amount'],
                -df['Amount']
            ]
            df['Amount_Modify'] = np.select(conditions, values, default=0)
        
        return df
    
    def remove_refunded_purchases(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        识别并处理已退款的购买记录（支持全额退款和部分退款）
        
        退款记录特征：
        1. Type='不计收支' 且 Status包含'退款'
        2. Type='收入' 且 Status包含'已全额退款'或'已退款'
        3. Category='退款'
        
        处理逻辑：
        - 全额退款（退款金额 >= 购买金额）：剔除购买记录
        - 部分退款（退款金额 < 购买金额）：调整购买金额 = 原金额 - 退款金额
        - 支持多条退款记录对应一条购买记录（累计退款）
        
        匹配策略（按优先级）：
        1. 通过商家订单号（Poi_id）精确匹配
        2. 通过交易订单号（Trans_id）匹配（支持部分匹配）
        3. 通过金额、交易对方和时间匹配
        
        Args:
            df: 原始数据DataFrame
            
        Returns:
            处理后的DataFrame，已退款的购买记录被处理（剔除或调整金额）
        """
        df = df.copy()
        
        # 确保有必要的列
        required_cols = ['Type', 'Status', 'Amount']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            logger.warning(f"缺少必要列 {missing_cols}，跳过退款处理")
            return df
        
        # 识别退款记录
        refund_mask = (
            ((df['Type'] == '不计收支') & df['Status'].astype(str).str.contains('退款', na=False)) |
            ((df['Type'] == '收入') & df['Status'].astype(str).str.contains('已全额退款|已退款', na=False, regex=True)) |
            (df.get('Category', pd.Series([''] * len(df))).astype(str).str.contains('退款', na=False))
        )
        
        refunds = df[refund_mask].copy()
        purchases = df[~refund_mask & (df['Type'] == '支出')].copy()
        
        logger.info(f"找到 {len(refunds)} 条退款记录，{len(purchases)} 条支出记录")
        
        if len(refunds) == 0:
            logger.info("未找到退款记录，跳过退款处理")
            return df
        
        # 记录每个购买记录的累计退款金额和匹配信息
        df['_refund_amount'] = 0.0  # 累计退款金额
        df['_is_fully_refunded'] = False  # 是否全额退款（需要剔除）
        matched_pairs = []
        
        # 确保有时间字段用于匹配
        has_time = 'ts' in df.columns
        if not has_time and 'Time' in df.columns:
            df['ts'] = pd.to_datetime(df['Time'], format='mixed', errors='coerce')
            has_time = True
        
        def find_matching_purchase(refund_poi_id, refund_trans_id, refund_counterparty, refund_time, refund_amount):
            """
            查找匹配的购买记录
            
            Returns:
                (purchase_idx, match_method) 或 (None, None)
            """
            # 策略1: 通过Poi_id（商家订单号）匹配
            if refund_poi_id and refund_poi_id != 'nan' and refund_poi_id != '':
                poi_candidates = purchases[
                    (purchases['Poi_id'].astype(str) == refund_poi_id) &
                    (~df.loc[purchases.index, '_is_fully_refunded'])  # 只匹配未全额退款的
                ]
                if len(poi_candidates) > 0:
                    # 选择金额最接近的（不要求完全匹配，支持部分退款）
                    best_match_idx = abs(poi_candidates['Amount'] - refund_amount).idxmin()
                    return best_match_idx, 'Poi_id'
            
            # 策略2: 通过Trans_id（交易订单号）匹配
            if refund_trans_id and refund_trans_id != 'nan' and refund_trans_id != '':
                # 尝试提取原单号（退款单号可能包含原单号）
                # 例如：2025021023001110881413811002_4226763999080148130_320897700312143081
                # 原单号可能是：2025021023001110881413811002 或 4226763999080148130
                trans_id_parts = refund_trans_id.split('_')
                trans_id_candidates = []
                
                # 尝试完整匹配
                trans_id_candidates.append(refund_trans_id)
                # 尝试各部分匹配
                for part in trans_id_parts:
                    if len(part) > 10:  # 只考虑较长的部分
                        trans_id_candidates.append(part)
                
                for trans_id_pattern in trans_id_candidates:
                    trans_candidates = purchases[
                        purchases['Trans_id'].astype(str).str.contains(trans_id_pattern, na=False, regex=False) &
                        (~df.loc[purchases.index, '_is_fully_refunded'])
                    ]
                    if len(trans_candidates) > 0:
                        # 选择金额最接近的（不要求完全匹配）
                        best_match_idx = abs(trans_candidates['Amount'] - refund_amount).idxmin()
                        return best_match_idx, 'Trans_id'
            
            # 策略3: 通过交易对方和时间匹配（不要求金额完全匹配）
            if refund_counterparty and refund_counterparty != 'nan' and refund_counterparty != '':
                counterparty_candidates = purchases[
                    (purchases['Counterparty'].astype(str) == refund_counterparty) &
                    (~df.loc[purchases.index, '_is_fully_refunded'])
                ]
                
                if len(counterparty_candidates) > 0 and has_time and pd.notna(refund_time):
                    # 选择时间最接近且退款时间在购买时间之后的
                    time_filtered = counterparty_candidates[
                        counterparty_candidates['ts'] < refund_time
                    ]
                    if len(time_filtered) > 0:
                        # 选择金额最接近的（不要求完全匹配）
                        best_match_idx = abs(time_filtered['Amount'] - refund_amount).idxmin()
                        return best_match_idx, 'Amount+Counterparty+Time'
                elif len(counterparty_candidates) > 0:
                    # 如果没有时间信息，选择金额最接近的
                    best_match_idx = abs(counterparty_candidates['Amount'] - refund_amount).idxmin()
                    return best_match_idx, 'Amount+Counterparty'
            
            return None, None
        
        for refund_idx, refund in refunds.iterrows():
            refund_amount = refund.get('Amount', 0)
            if pd.isna(refund_amount) or refund_amount == 0:
                continue
            
            refund_time = refund.get('ts') if has_time else None
            refund_poi_id = str(refund.get('Poi_id', '')) if pd.notna(refund.get('Poi_id')) else ''
            refund_trans_id = str(refund.get('Trans_id', '')) if pd.notna(refund.get('Trans_id')) else ''
            refund_counterparty = str(refund.get('Counterparty', '')) if pd.notna(refund.get('Counterparty')) else ''
            
            # 查找匹配的购买记录
            purchase_idx, match_method = find_matching_purchase(
                refund_poi_id, refund_trans_id, refund_counterparty, refund_time, refund_amount
            )
            
            if purchase_idx is None:
                continue
            
            # 获取购买记录信息
            purchase = df.loc[purchase_idx]
            purchase_amount = purchase.get('Amount', 0)
            current_refund_amount = df.loc[purchase_idx, '_refund_amount']
            new_total_refund = current_refund_amount + refund_amount
            
            # 记录匹配信息
            matched_pairs.append({
                'purchase_idx': purchase_idx,
                'refund_idx': refund_idx,
                'match_method': match_method,
                'purchase_amount': purchase_amount,
                'refund_amount': refund_amount,
                'total_refund': new_total_refund
            })
            
            # 更新累计退款金额
            df.loc[purchase_idx, '_refund_amount'] = new_total_refund
            
            # 判断是否全额退款
            if new_total_refund >= purchase_amount - 0.01:  # 允许小误差
                df.loc[purchase_idx, '_is_fully_refunded'] = True
                logger.debug(f"全额退款: 购买记录 {purchase_idx} (¥{purchase_amount:.2f}) <-> 退款记录 {refund_idx} (累计退款 ¥{new_total_refund:.2f})")
            else:
                logger.debug(f"部分退款: 购买记录 {purchase_idx} (¥{purchase_amount:.2f}) <-> 退款记录 {refund_idx} (退款 ¥{refund_amount:.2f}, 累计 ¥{new_total_refund:.2f})")
        
        # 保存原始金额用于日志记录
        df['_original_amount'] = df['Amount'].copy()
        
        # 处理部分退款：调整购买金额
        partial_refund_count = 0
        partial_refund_total = 0.0
        for idx in df.index:
            if df.loc[idx, '_refund_amount'] > 0 and not df.loc[idx, '_is_fully_refunded']:
                original_amount = df.loc[idx, '_original_amount']
                refund_amount = df.loc[idx, '_refund_amount']
                new_amount = original_amount - refund_amount
                df.loc[idx, 'Amount'] = new_amount
                partial_refund_count += 1
                partial_refund_total += refund_amount
                logger.debug(f"部分退款调整: 记录 {idx}, 原金额 ¥{original_amount:.2f}, 退款 ¥{refund_amount:.2f}, 新金额 ¥{new_amount:.2f}")
        
        # 更新Amount_Modify字段（如果存在）
        if 'Amount_Modify' in df.columns:
            for idx in df.index:
                if df.loc[idx, '_refund_amount'] > 0 and not df.loc[idx, '_is_fully_refunded']:
                    # 重新计算Amount_Modify
                    if df.loc[idx, 'Type'] == '支出':
                        df.loc[idx, 'Amount_Modify'] = -df.loc[idx, 'Amount']
                    elif df.loc[idx, 'Type'] == '收入':
                        df.loc[idx, 'Amount_Modify'] = df.loc[idx, 'Amount']
        
        # 记录匹配结果
        if matched_pairs:
            # 按购买记录分组，显示累计退款情况
            purchase_groups = {}
            for pair in matched_pairs:
                purchase_idx = pair['purchase_idx']
                if purchase_idx not in purchase_groups:
                    purchase_groups[purchase_idx] = []
                purchase_groups[purchase_idx].append(pair)
            
            logger.info(f"成功匹配 {len(matched_pairs)} 条退款记录，涉及 {len(purchase_groups)} 条购买记录")
            logger.info("=" * 80)
            logger.info("退款处理详情：")
            
            full_refund_count = 0
            partial_refund_count_logged = 0
            
            for purchase_idx, pairs in purchase_groups.items():
                purchase = df.loc[purchase_idx]
                original_amount = df.loc[purchase_idx, '_original_amount']  # 使用保存的原始金额
                total_refund = df.loc[purchase_idx, '_refund_amount']
                is_full_refund = df.loc[purchase_idx, '_is_fully_refunded']
                
                if is_full_refund:
                    full_refund_count += 1
                    logger.info(f"\n【全额退款】购买记录 {purchase_idx}:")
                else:
                    partial_refund_count_logged += 1
                    logger.info(f"\n【部分退款】购买记录 {purchase_idx}:")
                
                logger.info(f"  购买记录:")
                logger.info(f"    时间: {purchase.get('Time', 'N/A')}")
                logger.info(f"    类型: {purchase.get('Type', 'N/A')}")
                logger.info(f"    类目: {purchase.get('Category', 'N/A')}")
                logger.info(f"    交易对方: {purchase.get('Counterparty', 'N/A')}")
                logger.info(f"    商品说明: {purchase.get('Detail', 'N/A')}")
                logger.info(f"    原金额: ¥{original_amount:.2f}")
                if not is_full_refund:
                    logger.info(f"    调整后金额: ¥{purchase.get('Amount', 0):.2f}")
                logger.info(f"    累计退款: ¥{total_refund:.2f}")
                logger.info(f"    状态: {purchase.get('Status', 'N/A')}")
                logger.info(f"    平台: {purchase.get('Platform', 'N/A')}")
                logger.info(f"    交易单号: {purchase.get('Trans_id', 'N/A')}")
                logger.info(f"    商家单号: {purchase.get('Poi_id', 'N/A')}")
                
                logger.info(f"  退款记录 ({len(pairs)} 条):")
                for i, pair in enumerate(pairs, 1):
                    refund = df.loc[pair['refund_idx']]
                    logger.info(f"    退款 {i} (匹配方式: {pair['match_method']}):")
                    logger.info(f"      时间: {refund.get('Time', 'N/A')}")
                    logger.info(f"      类型: {refund.get('Type', 'N/A')}")
                    logger.info(f"      类目: {refund.get('Category', 'N/A')}")
                    logger.info(f"      交易对方: {refund.get('Counterparty', 'N/A')}")
                    logger.info(f"      商品说明: {refund.get('Detail', 'N/A')}")
                    logger.info(f"      金额: ¥{pair['refund_amount']:.2f}")
                    logger.info(f"      状态: {refund.get('Status', 'N/A')}")
                    logger.info(f"      平台: {refund.get('Platform', 'N/A')}")
                    logger.info(f"      交易单号: {refund.get('Trans_id', 'N/A')}")
                    logger.info(f"      商家单号: {refund.get('Poi_id', 'N/A')}")
            
            logger.info("=" * 80)
            logger.info(f"统计: 全额退款 {full_refund_count} 条，部分退款 {partial_refund_count_logged} 条")
        else:
            logger.info("未找到匹配的退款记录")
        
        # 剔除全额退款的购买记录
        before_count = len(df)
        df = df[~df['_is_fully_refunded']].copy()
        after_count = len(df)
        removed_count = before_count - after_count
        
        # 删除临时列
        for col in ['_refund_amount', '_is_fully_refunded', '_original_amount']:
            if col in df.columns:
                df = df.drop(columns=[col])
        
        logger.info(f"退款处理完成:")
        logger.info(f"  - 剔除了 {removed_count} 条全额退款的购买记录")
        logger.info(f"  - 调整了 {partial_refund_count} 条部分退款的购买记录（减少支出 ¥{partial_refund_total:.2f}）")
        logger.info(f"  - 剩余 {after_count} 条记录")
        
        return df
    
    def filter_valid_transactions(
        self,
        df: pd.DataFrame,
        valid_status: Optional[list] = None
    ) -> pd.DataFrame:
        """
        过滤有效交易
        根据原始notebook逻辑，同时过滤Type（只保留'收入'和'支出'）和Status
        
        Args:
            df: DataFrame
            valid_status: 有效状态列表，如果为None则使用配置中的列表
            
        Returns:
            过滤后的DataFrame
        """
        if valid_status is None:
            valid_status = self.config.get('valid_status', [])
        
        if not valid_status:
            return df
        
        # 根据原始notebook逻辑：同时过滤Type和Status
        # data_cleaned.loc[data_cleaned.Type.isin(['支出', '收入']) & data_cleaned.Status.isin(effect_status)]
        mask = pd.Series(True, index=df.index)
        
        # 过滤Type（只保留收入和支出）
        if 'Type' in df.columns:
            mask = mask & df['Type'].isin(['收入', '支出'])
        
        # 过滤有效状态
        if 'Status' in df.columns:
            mask = mask & df['Status'].isin(valid_status)
        
        result = df[mask].copy()
        logger.info(f"过滤有效交易，保留记录数: {len(result)}/{len(df)}")
        return result
    
    def clean_all(
        self,
        wechat_df: pd.DataFrame,
        alipay_df: pd.DataFrame,
        add_manual: bool = True,
        process_time: bool = True,
        process_amount: bool = True,
        filter_valid: bool = True,
        remove_refunded: bool = True
    ) -> pd.DataFrame:
        """
        完整的数据清洗流程
        
        Args:
            wechat_df: 原始微信DataFrame
            alipay_df: 原始支付宝DataFrame
            add_manual: 是否添加手动数据
            process_time: 是否处理时间字段
            process_amount: 是否处理金额字段
            filter_valid: 是否过滤有效交易
            remove_refunded: 是否剔除已退款的购买记录
            
        Returns:
            清洗后的DataFrame
        """
        # 清洗各平台数据
        wechat_cleaned = self.clean_wechat_data(wechat_df)
        alipay_cleaned = self.clean_alipay_data(alipay_df)
        
        # 合并数据
        merged = self.merge_data(wechat_cleaned, alipay_cleaned)
        
        # 添加手动数据
        if add_manual:
            merged = self.add_manual_data(merged)
        
        # 处理时间字段（退款匹配需要时间信息）
        if process_time:
            merged = self.process_time_fields(merged)
        
        # 处理金额字段
        if process_amount:
            merged = self.process_amount_fields(merged)
        
        # 剔除已退款的购买记录（在过滤有效交易之前，因为退款记录可能不在有效状态列表中）
        if remove_refunded:
            logger.info("开始处理退款记录...")
            merged = self.remove_refunded_purchases(merged)
        
        # 过滤有效交易
        if filter_valid:
            merged = self.filter_valid_transactions(merged)
        
        logger.info(f"数据清洗完成，最终记录数: {len(merged)}")
        return merged

