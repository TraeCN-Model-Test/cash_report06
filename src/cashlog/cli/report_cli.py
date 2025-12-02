"""报表相关命令行接口"""
import click
from typing import Optional
from cashlog.models.db import get_db, init_db
from cashlog.services.report_service import ReportService
from cashlog.utils.formatter import Formatter


@click.group()
def report():
    """报表管理命令组"""
    pass


@report.command()
@click.option("-m", "--month", help="月份，格式：YYYY-MM，默认为当前月")
@click.option("-f", "--format", type=click.Choice(["text", "markdown"]), default="text", help="输出格式，默认为text")
def monthly(month: Optional[str], format: str):
    """
    生成月度收支报表
    
    示例:
    cashlog report monthly  # 生成当前月报表
    cashlog report monthly -m 2023-10  # 生成指定月份报表
    cashlog report monthly --format markdown  # 生成Markdown格式报表
    """
    init_db()  # 确保数据库已初始化
    
    try:
        db = next(get_db())
        report_data = ReportService.generate_monthly_report(db, month)
        formatted_report = ReportService.format_report(report_data, format)
        
        if not report_data["has_data"]:
            Formatter.print_info(f"{month or '当前月'} 暂无交易数据")
        
        if format == "markdown":
            # 如果是 markdown 格式，保存到文件
            filename = f"收支报表_{report_data['target_period']}.md"
            with open(filename, "w", encoding="utf-8") as f:
                f.write(formatted_report)
            click.echo(f"报表已保存到: {filename}")
        else:
            # 打印报表
            from rich.console import Console
            console = Console()
            console.print(formatted_report)
        
    except ValueError as e:
        Formatter.print_error(str(e))
    except Exception as e:
        Formatter.print_error(f"生成报表失败: {str(e)}")


@report.command()
@click.option("-d", "--daily", help="指定日期，格式：YYYY-MM-DD")
@click.option("-w", "--weekly", help="指定周，格式：YYYY-WW")
@click.option("-q", "--quarterly", help="指定季度，格式：YYYY-Q1/Q2/Q3/Q4")
@click.option("-y", "--yearly", help="指定年，格式：YYYY")
@click.option("-s", "--start", help="自定义区间开始日期，格式：YYYY-MM-DD")
@click.option("-e", "--end", help="自定义区间结束日期，格式：YYYY-MM-DD")
@click.option("-c", "--category", help="分类筛选，支持多分类，逗号分隔")
@click.option("--fields", help="自定义显示字段，可选：金额,分类,待办 ID,日期,交易描述，逗号分隔")
@click.option("-f", "--format", type=click.Choice(["text", "markdown"]), default="text", help="输出格式，默认为text")
@click.option('--comparison', '-co', is_flag=True, help='显示环比对比数据')
def custom(daily: Optional[str], weekly: Optional[str], quarterly: Optional[str], yearly: Optional[str], start: Optional[str], end: Optional[str], category: Optional[str], fields: Optional[str], format: str, comparison: bool):
    """生成自定义收支报表"""
    init_db()  # 确保数据库已初始化
    
    try:
        # 确定时间维度和目标周期
        time_dimension = None
        target_period = None
        
        # 检查时间参数，只允许一个时间参数
        time_params = [daily, weekly, quarterly, yearly]
        if sum(1 for p in time_params if p is not None) > 1:
            Formatter.print_error("错误：只能指定一个时间参数（--daily/--weekly/--quarterly/--yearly）")
            return
        
        if daily:
            time_dimension = "daily"
            target_period = daily
        elif weekly:
            time_dimension = "weekly"
            target_period = weekly
        elif quarterly:
            time_dimension = "quarterly"
            target_period = quarterly
        elif yearly:
            time_dimension = "yearly"
            target_period = yearly
        else:
            # 如果没有指定时间维度参数，使用默认的月度
            time_dimension = "monthly"
        
        # 处理分类筛选
        categories = None
        if category:
            categories = [c.strip() for c in category.split(",")]
        
        # 处理自定义字段
        custom_fields = None
        if fields:
            custom_fields = [f.strip() for f in fields.split(",")]
        
        # 获取数据库会话
        db = next(get_db())
        report_data = ReportService.generate_custom_report(
            db, 
            time_dimension=time_dimension,
            target_period=target_period,
            start_date=start,
            end_date=end,
            categories=categories,
            fields=custom_fields,
            include_comparison=comparison
        )
        formatted_report = ReportService.format_report(report_data, format)
        
        if format == "markdown":
            # 如果是 markdown 格式，保存到文件
            if report_data.get("start_date") and report_data.get("end_date"):
                filename = f"收支报表_{report_data['start_date']}_至_{report_data['end_date']}.md"
            else:
                filename = f"收支报表_{report_data['target_period']}.md"
            with open(filename, "w", encoding="utf-8") as f:
                f.write(formatted_report)
            click.echo(f"报表已保存到: {filename}")
        else:
            # 打印报表
            from rich.console import Console
            console = Console()
            console.print(formatted_report)
    except ValueError as e:
        Formatter.print_error(f"参数错误: {str(e)}")
    except Exception as e:
        Formatter.print_error(f"生成报表失败: {str(e)}")
