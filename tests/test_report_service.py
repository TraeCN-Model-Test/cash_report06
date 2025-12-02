"""报表服务单元测试"""
import pytest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from cashlog.models.db import Base
from cashlog.services.transaction_service import TransactionService
from cashlog.services.report_service import ReportService

# 使用内存数据库进行测试
TEST_DATABASE_URL = "sqlite:///:memory:"


@pytest.fixture
def db_session():
    """创建测试数据库会话"""
    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = Session()
    
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def sample_transactions(db_session):
    """创建测试数据"""
    # 2023-12月份交易
    TransactionService.create_transaction(db_session, {
        "amount": "5000.00",
        "category": "工资",
        "created_at": "2023-12-1 10:00:00"
    })
    TransactionService.create_transaction(db_session, {
        "amount": "1000.00",
        "category": "奖金",
        "created_at": "2023-12-15 10:00:00"
    })
    TransactionService.create_transaction(db_session, {
        "amount": "-1000.00",
        "category": "餐饮",
        "created_at": "2023-12-5 12:00:00"
    })
    TransactionService.create_transaction(db_session, {
        "amount": "-500.00",
        "category": "交通",
        "created_at": "2023-12-10 08:00:00"
    })
    TransactionService.create_transaction(db_session, {
        "amount": "-2000.00",
        "category": "购物",
        "created_at": "2023-12-20 14:00:00"
    })
    
    # 2023-11月份交易
    TransactionService.create_transaction(db_session, {
        "amount": "4500.00",
        "category": "工资",
        "created_at": "2023-11-1 10:00:00"
    })


def test_generate_monthly_report(sample_transactions, db_session):
    """测试生成月度报表"""
    report_data = ReportService.generate_monthly_report(db_session, "2023-12")
    
    # 验证汇总数据
    assert report_data["period"] == "2023-12"
    assert report_data["total_income"] == 6000.00  # 5000 + 1000
    assert report_data["total_expense"] == 3500.00  # 1000 + 500 + 2000
    assert report_data["balance"] == 2500.00  # 6000 - 3500
    assert report_data["transaction_count"] == 5
    assert report_data["has_data"] is True
    
    # 验证分类统计
    category_stats = report_data["category_stats"]
    assert "工资" in category_stats
    assert "奖金" in category_stats
    assert "餐饮" in category_stats
    assert "交通" in category_stats
    assert "购物" in category_stats
    
    # 验证分类金额
    assert category_stats["工资"]["income"] == 5000.00
    assert category_stats["奖金"]["income"] == 1000.00
    assert category_stats["餐饮"]["expense"] == 1000.00
    assert category_stats["交通"]["expense"] == 500.00
    assert category_stats["购物"]["expense"] == 2000.00
    
    # 验证分类占比（使用近似比较避免浮点数精度问题）
    assert abs(category_stats["工资"]["income_percentage"] - 83.33333333333334) < 1e-9  # 5000/6000*100
    assert abs(category_stats["奖金"]["income_percentage"] - 16.666666666666664) < 1e-9  # 1000/6000*100
    assert abs(category_stats["餐饮"]["expense_percentage"] - 28.571428571428573) < 1e-9  # 1000/3500*100
    assert abs(category_stats["交通"]["expense_percentage"] - 14.285714285714285) < 1e-9  # 500/3500*100
    assert abs(category_stats["购物"]["expense_percentage"] - 57.14285714285714) < 1e-9  # 2000/3500*100


def test_generate_monthly_report_no_data(db_session):
    """测试生成无数据的月度报表"""
    report_data = ReportService.generate_monthly_report(db_session, "2023-10")
    
    assert report_data["period"] == "2023-10"
    assert report_data["total_income"] == 0
    assert report_data["total_expense"] == 0
    assert report_data["balance"] == 0
    assert report_data["category_stats"] == {}
    assert report_data["has_data"] is False


def test_generate_monthly_report_without_month_parameter(db_session):
    """测试不指定月份参数时的报表生成"""
    # 创建一些交易数据
    TransactionService.create_transaction(db_session, {
        "amount": "5000.00",
        "category": "工资",
        "created_at": "2023-12-1 10:00:00"
    })
    
    # 不指定月份参数，将使用当前月份（但我们不验证具体月份值，只验证功能正常）
    try:
        report_data = ReportService.generate_monthly_report(db_session)
        # 验证返回的数据结构正确
        assert "period" in report_data
        assert "total_income" in report_data
        assert "total_expense" in report_data
        assert "balance" in report_data
        assert "category_stats" in report_data
        assert "has_data" in report_data
    except Exception as e:
        # 如果出现任何异常，测试失败
        assert False, f"调用generate_monthly_report()时出错: {str(e)}" 


def test_generate_monthly_report_invalid_month(db_session):
    """测试无效的月份格式"""
    with pytest.raises(ValueError):
        ReportService.generate_monthly_report(db_session, "202312")
    
    with pytest.raises(ValueError):
        ReportService.generate_monthly_report(db_session, "2023/12")


def test_format_report_text(sample_transactions, db_session):
    """测试文本格式报表"""
    report_data = ReportService.generate_monthly_report(db_session, "2023-12")
    text_report = ReportService.format_report(report_data, "text")
    
    # 验证文本报表包含关键信息
    assert "2023-12 月度收支报表" in text_report
    assert "总收入: 6000.00" in text_report
    assert "总支出: 3500.00" in text_report
    assert "结余: 2500.00" in text_report
    assert "工资:" in text_report
    assert "餐饮:" in text_report


def test_format_report_markdown(sample_transactions, db_session):
    """测试Markdown格式报表"""
    report_data = ReportService.generate_monthly_report(db_session, "2023-12")
    markdown_report = ReportService.format_report(report_data, "markdown")
    
    # 验证Markdown报表包含关键信息
    assert "# 2023-12 月度收支报表" in markdown_report
    assert "| 总收入 | 6000.00 |" in markdown_report
    assert "| 总支出 | 3500.00 |" in markdown_report
    assert "| 结余 | 2500.00 |" in markdown_report
    assert "| 工资 |" in markdown_report
    assert "| 餐饮 |" in markdown_report


def test_format_report_no_data_text(db_session):
    """测试无数据文本格式报表"""
    report_data = ReportService.generate_monthly_report(db_session, "2023-10")
    text_report = ReportService.format_report(report_data, "text")
    
    assert "2023-10 月度收支报表" in text_report
    assert "暂无数据" in text_report


def test_format_report_no_data_markdown(db_session):
    """测试无数据Markdown格式报表"""
    report_data = ReportService.generate_monthly_report(db_session, "2023-10")
    markdown_report = ReportService.format_report(report_data, "markdown")
    
    assert "# 2023-10 月度收支报表" in markdown_report
    assert "暂无数据" in markdown_report


def test_generate_custom_report_daily(sample_transactions, db_session):
    """测试按天生成报表"""
    report_data = ReportService.generate_custom_report(
            db_session,
            time_dimension="daily",
            period="2023-12-01"
        )
    
    assert report_data["period"] == "2023-12-01"
    assert report_data["total_income"] == 5000.00
    assert report_data["total_expense"] == 0.00
    assert report_data["balance"] == 5000.00


def test_generate_custom_report_weekly(sample_transactions, db_session):
    """测试按周生成报表"""
    # 2023-12-01属于2023-W48
    report_data = ReportService.generate_custom_report(
            db_session,
            time_dimension="weekly",
            period="2023-W48"
        )
    
    assert report_data["period"] == "2023-W48"
    assert report_data["total_income"] == 5000.00  # 只有2023-12-1的工资5000
    assert report_data["total_expense"] == 1000.00  # 只有2023-12-5的餐饮1000
    assert report_data["balance"] == 4000.00


def test_generate_custom_report_quarterly(sample_transactions, db_session):
    """测试按季度生成报表"""
    report_data = ReportService.generate_custom_report(
            db_session,
            time_dimension="quarterly",
            period="2023-Q4"
        )
    
    assert report_data["period"] == "2023-Q4"
    assert report_data["total_income"] == 6000.00
    assert report_data["total_expense"] == 3500.00
    assert report_data["balance"] == 2500.00


def test_generate_custom_report_yearly(sample_transactions, db_session):
    """测试按年生成报表"""
    report_data = ReportService.generate_custom_report(
            db_session,
            time_dimension="yearly",
            period="2023"
        )
    
    assert report_data["period"] == "2023"
    assert report_data["total_income"] == 10500.00
    assert report_data["total_expense"] == 3500.00
    assert report_data["balance"] == 7000.00


def test_generate_custom_report_custom_period(db_session):
    """测试自定义时间区间"""
    # 创建测试数据
    from datetime import datetime
    TransactionService.create_transaction(db_session, {
        "amount": "2000.00",
        "category": "工资",
        "created_at": "2023-12-5 10:00:00"
    })
    TransactionService.create_transaction(db_session, {
        "amount": "-500.00",
        "category": "餐饮",
        "created_at": "2023-12-10 12:00:00"
    })
    TransactionService.create_transaction(db_session, {
        "amount": "3000.00",
        "category": "奖金",
        "created_at": "2023-12-15 10:00:00"
    })
    
    start_date = datetime(2023, 12, 1)
    end_date = datetime(2023, 12, 10)
    
    report_data = ReportService.generate_custom_report(
            db_session,
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d")
        )
    
    assert "2023-12-01_to_2023-12-10" in report_data["period"]
    assert report_data["total_income"] == 2000.00
    assert report_data["total_expense"] == 500.00
    assert report_data["balance"] == 1500.00


def test_generate_custom_report_invalid_end_date(db_session):
    """测试结束日期早于开始日期"""
    from datetime import datetime
    start_date = datetime(2023, 12, 15)
    end_date = datetime(2023, 12, 1)
    
    with pytest.raises(ValueError):
        ReportService.generate_custom_report(
            db_session,
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d")
        )


def test_generate_custom_report_category_filter(sample_transactions, db_session):
    """测试分类筛选功能"""
    report_data = ReportService.generate_custom_report(
            db_session,
            time_dimension="monthly",
            period="2023-12",
            categories=["餐饮", "交通"]
        )
    
    # 只应包含餐饮和交通分类的支出，收入不受影响
    assert report_data["total_income"] == 6000.00
    assert report_data["total_expense"] == 1500.00  # 1000 + 500
    assert report_data["balance"] == 4500.00
    assert len(report_data["category_stats"]) == 2
    assert "餐饮" in report_data["category_stats"]
    assert "交通" in report_data["category_stats"]


def test_generate_custom_report_invalid_category(db_session):
    """测试无效分类"""
    with pytest.raises(ValueError):
            ReportService.generate_custom_report(
                db_session,
                time_dimension="monthly",
                period="2023-12",
                categories=["不存在的分类"]
            )


def test_generate_custom_report_custom_fields(db_session):
    """测试自定义字段功能"""
    # 创建测试数据
    TransactionService.create_transaction(db_session, {
        "amount": "5000.00",
        "category": "工资",
        "description": "12月工资",
        "created_at": "2023-12-1 10:00:00"
    })
    
    report_data = ReportService.generate_custom_report(
            db_session,
            time_dimension="monthly",
            period="2023-12",
            fields=["amount", "category", "created_at"]
        )
    
    # 验证交易列表中的字段
    for txn in report_data["transactions"]:
        assert "amount" in txn
        assert "category" in txn
        assert "created_at" in txn
        assert "description" not in txn  # 不在选择的字段中


def test_generate_custom_report_invalid_fields(db_session):
    """测试无效字段"""
    with pytest.raises(ValueError):
            ReportService.generate_custom_report(
                db_session,
                time_dimension="monthly",
                period="2023-12",
                fields=["不存在的字段"]
            )


def test_generate_custom_report_with_comparison(db_session):
    """测试包含环比数据"""
    # 创建本月数据
    TransactionService.create_transaction(db_session, {
        "amount": "5000.00",
        "category": "工资",
        "created_at": "2023-12-1 10:00:00"
    })
    TransactionService.create_transaction(db_session, {
        "amount": "-1000.00",
        "category": "餐饮",
        "created_at": "2023-12-5 12:00:00"
    })
    
    # 创建上月数据
    TransactionService.create_transaction(db_session, {
        "amount": "4500.00",
        "category": "工资",
        "created_at": "2023-11-1 10:00:00"
    })
    TransactionService.create_transaction(db_session, {
        "amount": "-800.00",
        "category": "餐饮",
        "created_at": "2023-11-5 12:00:00"
    })
    
    report_data = ReportService.generate_custom_report(
        db_session,
        time_dimension="monthly",
        period="2023-12"
    )
    
    # 验证环比数据存在
    assert "comparison" in report_data
    assert report_data["comparison"] is not None
    assert report_data["comparison"]["period"] == "2023-11"
    assert report_data["comparison"]["total_income"] == 4500.00
    assert abs(report_data["comparison"]["income_growth"] - 11.11111111111111) < 1e-9  # (5000-4500)/4500*100
    assert abs(report_data["comparison"]["expense_growth"] - 25.0) < 1e-9  # (1000-800)/800*100


def test_format_report_with_comparison(db_session):
    """测试包含环比数据的报表格式化"""
    # 创建测试数据
    TransactionService.create_transaction(db_session, {
        "amount": "5000.00",
        "category": "工资",
        "created_at": "2023-12-01 10:00:00"
    })
    TransactionService.create_transaction(db_session, {
        "amount": "4500.00",
        "category": "工资",
        "created_at": "2023-11-01 10:00:00"
    })
    
    report_data = ReportService.generate_custom_report(
        db_session,
        time_dimension="monthly",
        period="2023-12"
    )
    
    text_report = ReportService.format_report(report_data, "text")
    
    # 验证环比数据存在
    assert "环比对比" in text_report
    assert "2023-11" in text_report
    assert "4500.00" in text_report
    assert "+11.11%" in text_report
    
    markdown_report = ReportService.format_report(report_data, "markdown")
    assert "## 环比对比" in markdown_report
    assert "2023-11" in markdown_report
