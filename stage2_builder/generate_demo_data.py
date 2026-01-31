"""
生成Demo数据文件
创建2020-2025年的微信和支付宝demo账单文件
"""
import os
from pathlib import Path
from datetime import datetime, timedelta
import random

# 项目根目录（stage2_builder 的上级）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
# Demo 数据目录：项目根目录下的 data/demo
DEMO_DIR = PROJECT_ROOT / "data" / "demo"
DEMO_DIR.mkdir(parents=True, exist_ok=True)

# 类目列表
CATEGORIES = {
    'wechat': ['餐饮美食', '交通出行', '服饰装扮', '日用百货', '数码电器', '娱乐休闲', '住房物业', '其他', '收入'],
    'alipay': ['餐饮美食', '交通出行', '服饰装扮', '日用百货', '数码电器', '娱乐休闲', '住房物业', '转账', '其他', '收入']
}

# 交易对方示例
COUNTERPARTIES = {
    '餐饮': ['星巴克咖啡', '肯德基', '麦当劳', '海底捞', '美团外卖', '饿了么'],
    '交通': ['滴滴出行', '高德打车', '地铁', '公交', '共享单车'],
    '服饰': ['优衣库', 'ZARA', 'H&M', '淘宝商城', '京东商城', '速写**店'],
    '日用': ['沃尔玛', '盒马鲜生', '7-11', '屈臣氏'],
    '数码': ['京东商城', '天猫商城', '小米商城', 'Apple Store'],
    '娱乐': ['电影院', 'KTV', '游乐园', '美团', '大众点评'],
    '住房': ['物业公司', '链家', '自如', '我爱我家'],
    '其他': ['其他商家', '其他', '其他支出']
}

# 商品说明模板
DETAIL_TEMPLATES = {
    '餐饮': ['{name}早餐套餐', '{name}午餐', '{name}晚餐', '{name}咖啡', '{name}外卖订单'],
    '交通': ['{name}费用', '{name}乘车', '{name}打车', '{name}出行'],
    '服饰': ['{name}服装', '{name}T恤', '{name}牛仔裤', '{name}鞋子'],
    '日用': ['{name}采购', '{name}购物', '{name}日用品', '{name}生鲜'],
    '数码': ['{name}手机', '{name}电子产品', '{name}电脑', '{name}配件'],
    '娱乐': ['{name}电影票', '{name}门票', '{name}娱乐', '{name}消费'],
    '住房': ['{name}物业费', '{name}房租', '{name}中介费', '{name}水电费'],
    '其他': ['{name}支出', '{name}费用', '{name}其他']
}

# 支付方式
PAY_CHANNELS = {
    'wechat': ['零钱', '零钱通', '微信支付'],
    'alipay': ['招商银行储蓄卡(5946)', '中信银行信用卡(0814)', '农业银行信用卡(7475)']
}

# 状态
STATUS = {
    'wechat': ['支付成功', '已收钱', '已存入零钱', '交易成功'],
    'alipay': ['交易成功', '支付成功', '已到账']
}


def generate_alipay_header(start_date, end_date, record_count):
    """生成支付宝文件头部（25行，表头在第25行，skiprows=24会跳过前24行，保留表头）"""
    export_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    start_str = start_date.strftime("%Y-%m-%d %H:%M:%S")
    end_str = end_date.strftime("%Y-%m-%d %H:%M:%S")
    
    header = [
        "支付宝交易明细",
        f"导出时间：{export_time}",
        f"起始时间：{start_str}",
        f"结束时间：{end_str}",
        f"共导出 {record_count} 条记录",
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行（第24行，会被skiprows=24跳过）
        "交易时间,交易分类,交易对方,商品说明,收/支,金额,收/付款方式,交易状态,交易订单号,商家订单号,备注"  # 第25行，表头
    ]
    return header


def generate_wechat_header(start_date, end_date, record_count):
    """生成微信文件头部（17行，表头在第17行，skiprows=16会跳过前16行，保留表头）"""
    export_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    start_str = start_date.strftime("%Y-%m-%d %H:%M:%S")
    end_str = end_date.strftime("%Y-%m-%d %H:%M:%S")
    
    header = [
        "微信支付账单明细",
        f"导出时间：{export_time}",
        f"起始时间：{start_str}",
        f"结束时间：{end_str}",
        f"共导出 {record_count} 条记录",
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行
        "",  # 空行（第16行，会被skiprows=16跳过）
        "交易时间,交易类型,交易对方,商品,收/支,金额(元),支付方式,当前状态,交易单号,商户单号,备注"  # 第17行，表头
    ]
    return header


def generate_transaction_id(platform, date):
    """生成交易单号"""
    date_str = date.strftime("%Y%m%d")
    random_str = ''.join([str(random.randint(0, 9)) for _ in range(20)])
    if platform == 'alipay':
        return f"{date_str}2200141088141{random_str}"
    else:
        return f"420000{random_str}"


def generate_poi_id(date):
    """生成商家订单号"""
    date_str = date.strftime("%Y%m%d%H%M%S")
    random_str = ''.join([str(random.randint(0, 9)) for _ in range(5)])
    return f"POI{date_str}{random_str}"


def generate_alipay_record(date, category, counterparty, detail, trans_type, amount, pay_channel, status, trans_id, poi_id, remark=""):
    """生成支付宝记录"""
    return f"{date.strftime('%Y-%m-%d %H:%M:%S')},{category},{counterparty},{detail},{trans_type},{amount:.2f},{pay_channel},{status},{trans_id},{poi_id},{remark}"


def generate_wechat_record(date, category, counterparty, detail, trans_type, amount, pay_channel, status, trans_id, poi_id, remark=""):
    """生成微信记录"""
    return f"{date.strftime('%Y-%m-%d %H:%M:%S')},{category},{counterparty},{detail},{trans_type},¥{amount:.2f},{pay_channel},{status},{trans_id},{poi_id},{remark}"


def generate_quarter_data(year, quarter, platform):
    """生成一个季度的数据"""
    # 季度起始和结束日期
    quarter_start_month = (quarter - 1) * 3 + 1
    start_date = datetime(year, quarter_start_month, 1)
    
    if quarter == 4:
        end_date = datetime(year, 12, 31, 23, 59, 59)
    else:
        next_month = quarter_start_month + 3
        end_date = datetime(year, next_month, 1) - timedelta(seconds=1)
    
    records = []
    purchase_records = {}  # 用于记录购买记录，以便生成退款
    
    # 生成20-30条记录
    num_records = random.randint(20, 30)
    
    for i in range(num_records):
        # 随机日期
        days_offset = random.randint(0, (end_date - start_date).days)
        date = start_date + timedelta(days=days_offset, 
                                      hours=random.randint(8, 22),
                                      minutes=random.randint(0, 59),
                                      seconds=random.randint(0, 59))
        
        # 决定是收入还是支出
        if random.random() < 0.15:  # 15%概率是收入
            trans_type = '收入'
            category = '收入'
            counterparty = random.choice(['张三', '李四', '王五', '赵六', '公司'])
            detail = random.choice(['转账收款', '工资', '红包收款', '退款收款'])
            amount = random.uniform(100, 5000)
        elif random.random() < 0.05:  # 5%概率是退款
            trans_type = '不计收支'
            category = '退款'
            # 从已有购买记录中选择一个进行退款
            if purchase_records:
                purchase = random.choice(list(purchase_records.values()))
                counterparty = purchase['counterparty']
                detail = f"退款-{purchase['detail']}"
                # 决定是全额还是部分退款
                if random.random() < 0.3:  # 30%概率部分退款
                    amount = purchase['amount'] * random.uniform(0.3, 0.8)
                else:
                    amount = purchase['amount']
            else:
                counterparty = random.choice(COUNTERPARTIES['其他'])
                detail = '退款-其他商品'
                amount = random.uniform(50, 500)
        else:  # 80%概率是支出
            trans_type = '支出'
            # 随机选择类目
            cat_key = random.choice(['餐饮', '交通', '服饰', '日用', '数码', '娱乐', '住房', '其他'])
            # 映射到实际类目名称
            cat_mapping = {
                '餐饮': '餐饮美食',
                '交通': '交通出行',
                '服饰': '服饰装扮',
                '日用': '日用百货',
                '数码': '数码电器',
                '娱乐': '娱乐休闲',
                '住房': '住房物业',
                '其他': '其他'
            }
            category = cat_mapping.get(cat_key, '其他')
            if category not in CATEGORIES[platform]:
                category = random.choice([c for c in CATEGORIES[platform] if c != '收入'])
            
            counterparty = random.choice(COUNTERPARTIES.get(cat_key, COUNTERPARTIES['其他']))
            detail_template = random.choice(DETAIL_TEMPLATES.get(cat_key, DETAIL_TEMPLATES['其他']))
            detail = detail_template.format(name=counterparty)
            amount = random.uniform(10, 3000)
            
        # 生成交易信息
        pay_channel = random.choice(PAY_CHANNELS[platform])
        status = random.choice(STATUS[platform])
        trans_id = generate_transaction_id(platform, date)
        poi_id = generate_poi_id(date)
        
        # 记录购买记录（用于后续生成退款）
        if trans_type == '支出' and random.random() < 0.1:  # 10%的购买记录可能被退款
            purchase_records[poi_id] = {
                'counterparty': counterparty,
                'detail': detail,
                'amount': amount,
                'date': date
            }
        
        # 生成记录
        if platform == 'alipay':
            record = generate_alipay_record(date, category, counterparty, detail, trans_type, 
                                          amount, pay_channel, status, trans_id, poi_id)
        else:
            record = generate_wechat_record(date, category, counterparty, detail, trans_type,
                                          amount, pay_channel, status, trans_id, poi_id)
        
        records.append(record)
    
    # 生成一些退款记录（对应之前的购买记录）
    for poi_id, purchase in list(purchase_records.items())[:int(len(purchase_records) * 0.3)]:
        # 退款时间在购买后1-10天
        refund_date = purchase['date'] + timedelta(days=random.randint(1, 10),
                                                   hours=random.randint(8, 20))
        if refund_date <= end_date:
            # 决定全额还是部分退款
            if random.random() < 0.5:  # 50%概率全额退款
                refund_amount = purchase['amount']
            else:  # 50%概率部分退款
                refund_amount = purchase['amount'] * random.uniform(0.2, 0.7)
            
            refund_trans_id = f"{purchase['date'].strftime('%Y%m%d')}2200141088141{''.join([str(random.randint(0, 9)) for _ in range(20)])}_{poi_id.replace('POI', '')}"
            pay_channel = random.choice(PAY_CHANNELS[platform])
            if platform == 'alipay':
                record = generate_alipay_record(refund_date, '退款', purchase['counterparty'],
                                               f"退款-{purchase['detail']}", '不计收支',
                                               refund_amount, pay_channel, '退款成功',
                                               refund_trans_id, poi_id)
            else:
                record = generate_wechat_record(refund_date, '退款', purchase['counterparty'],
                                               f"退款-{purchase['detail']}", '不计收支',
                                               refund_amount, pay_channel, '退款成功',
                                               refund_trans_id, poi_id)
            records.append(record)
    
    return records, start_date, end_date


def generate_all_demo_files():
    """生成所有demo文件"""
    print("开始生成Demo数据文件...")
    
    # 生成2020-2025年的数据
    for year in range(2020, 2026):
        for quarter in range(1, 5):
            # 生成微信数据
            wechat_records, start_date, end_date = generate_quarter_data(year, quarter, 'wechat')
            wechat_filename = f"微信支付账单({year}{quarter*3-2:02d}01-{year}{quarter*3:02d}{[31,30,30,31][quarter-1]}).csv"
            wechat_path = DEMO_DIR / wechat_filename
            
            wechat_header = generate_wechat_header(start_date, end_date, len(wechat_records))
            with open(wechat_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(wechat_header))
                f.write('\n')
                f.write('\n'.join(wechat_records))
                if wechat_records:
                    f.write('\n')
            
            print(f"生成: {wechat_filename} ({len(wechat_records)} 条记录)")
            
            # 生成支付宝数据（按季度）
            alipay_records, start_date, end_date = generate_quarter_data(year, quarter, 'alipay')
            alipay_filename = f"支付宝交易明细({year}{quarter*3-2:02d}01-{year}{quarter*3:02d}{[31,30,30,31][quarter-1]}).csv"
            alipay_path = DEMO_DIR / alipay_filename
            
            alipay_header = generate_alipay_header(start_date, end_date, len(alipay_records))
            with open(alipay_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(alipay_header))
                f.write('\n')
                f.write('\n'.join(alipay_records))
                if alipay_records:
                    f.write('\n')
            
            print(f"生成: {alipay_filename} ({len(alipay_records)} 条记录)")
    
    print(f"\nDemo数据文件生成完成！文件保存在: {DEMO_DIR}")


if __name__ == "__main__":
    generate_all_demo_files()

