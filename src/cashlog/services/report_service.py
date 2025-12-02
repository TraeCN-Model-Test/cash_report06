"""报表业务逻辑服务"""
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Union
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from cashlog.models.transaction import Transaction
from cashlog.models.todo import Todo


class ReportService:
    """报表服务类"""
    
    # 支持的时间维度
    TIME_DIMENSIONS = ["daily", "weekly", "monthly", "quarterly", "yearly"]
    
    # 支持的显示字段
    SUPPORTED_FIELDS = ["金额", "分类", "待办 ID", "日期", "交易描述"]

    @staticmethod
    def generate_monthly_report(db: Session, month: str = None) -> Dict[str, Any]:
        """
        生成月度收支报表

        Args:
            db: 数据库会话
            month: 月份，格式：YYYY-MM，默认为当前月

        Returns:
            报表数据，包含收入、支出、结余、分类统计等
        """
        # 验证月份格式
        if month:
            try:
                datetime.strptime(month, "%Y-%m")
            except ValueError:
                raise ValueError("月份格式应为YYYY-MM")
        
        # 调用自定义报表方法，时间维度为月度
        return ReportService.generate_custom_report(
            db, 
            time_dimension="monthly", 
            period=month or datetime.now().strftime("%Y-%m")
        )
    
    @staticmethod
    def generate_custom_report(
        db: Session,
        time_dimension: str = "monthly",
        period: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        categories: Optional[List[str]] = None,
        fields: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        生成自定义收支报表

        Args:
            db: 数据库会话
            time_dimension: 时间维度，支持 daily/weekly/quarterly/yearly/monthly
            period: 目标周期，格式根据时间维度而定
                          daily: YYYY-MM-DD
                          weekly: YYYY-WW（WW为周数）
                          monthly: YYYY-MM
                          quarterly: YYYY-Q1/Q2/Q3/Q4
                          yearly: YYYY
            start_date: 自定义区间开始日期，格式：YYYY-MM-DD
            end_date: 自定义区间结束日期，格式：YYYY-MM-DD
            categories: 分类筛选列表
            fields: 自定义显示字段列表

        Returns:
            报表数据，包含收入、支出、结余、分类统计、环比数据等
        """
        # 验证时间维度
        if time_dimension not in ReportService.TIME_DIMENSIONS:
            raise ValueError(f"无效的时间维度，支持: {', '.join(ReportService.TIME_DIMENSIONS)}")
        
        # 验证自定义区间
        if start_date or end_date:
            if not start_date or not end_date:
                raise ValueError("自定义区间必须同时指定开始和结束日期")
            
            # 验证日期格式
            try:
                start_dt = datetime.strptime(start_date, "%Y-%m-%d")
                end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            except ValueError:
                raise ValueError("日期格式应为YYYY-MM-DD")
            
            # 验证结束日期 >= 开始日期
            if end_dt < start_dt:
                raise ValueError("结束日期不能早于开始日期")
        
        # 根据时间维度和目标周期计算开始和结束日期
        if not start_date and not end_date:
            if not period:
                period = datetime.now().strftime("%Y-%m")
            
            start_dt, end_dt = ReportService._get_period_dates(time_dimension, period)
        
        # 验证字段
        if fields:
            invalid_fields = [f for f in fields if f not in ReportService.SUPPORTED_FIELDS]
            if invalid_fields:
                raise ValueError(f"无效的显示字段: {', '.join(invalid_fields)}，支持: {', '.join(ReportService.SUPPORTED_FIELDS)}")
        else:
            fields = ReportService.SUPPORTED_FIELDS
        
        # 验证分类
        if categories:
            # 获取所有可用分类
            available_categories = db.query(Transaction.category).distinct().all()
            available_categories = [cat[0] for cat in available_categories]
            invalid_categories = [c for c in categories if c not in available_categories]
            if invalid_categories:
                raise ValueError(f"无效分类: {', '.join(invalid_categories)}")
        
        # 构建查询条件
        query = db.query(Transaction)
        
        # 时间筛选
        query = query.filter(
            and_(Transaction.created_at >= start_dt, Transaction.created_at <= end_dt)
        )
        
        # 分类筛选
        if categories:
            query = query.filter(Transaction.category.in_(categories))
        
        # 执行查询
        transactions = query.all()
        
        if not transactions:
            return {
                "time_dimension": time_dimension,
                "period": period,
                "start_date": start_date,
                "end_date": end_date,
                "categories": categories,
                "fields": fields,
                "total_income": 0,
                "total_expense": 0,
                "balance": 0,
                "category_stats": {},
                "transactions": [],
                "transaction_count": 0,
                "has_data": False,
                "comparison": None
            }
        
        # 计算总收入和支出
        total_income = sum(t.amount for t in transactions if t.amount > 0)
        total_expense = -sum(t.amount for t in transactions if t.amount < 0)
        balance = total_income - total_expense
        
        # 按分类统计
        category_stats = {}
        for transaction in transactions:
            if transaction.category not in category_stats:
                category_stats[transaction.category] = {
                    "income": 0,
                    "expense": 0,
                    "count": 0
                }
            
            if transaction.amount > 0:
                category_stats[transaction.category]["income"] += transaction.amount
            else:
                category_stats[transaction.category]["expense"] += -transaction.amount
            category_stats[transaction.category]["count"] += 1
        
        # 计算分类占比
        for category, stats in category_stats.items():
            if total_income > 0:
                stats["income_percentage"] = (stats["income"] / total_income) * 100
            else:
                stats["income_percentage"] = 0
            if total_expense > 0:
                stats["expense_percentage"] = (stats["expense"] / total_expense) * 100
            else:
                stats["expense_percentage"] = 0
        
        # 整理交易数据（按自定义字段）
        transactions_data = []
        for transaction in transactions:
            transaction_dict = {}
            if "金额" in fields:
                transaction_dict["金额"] = transaction.amount
            if "分类" in fields:
                transaction_dict["分类"] = transaction.category
            if "待办 ID" in fields:
                transaction_dict["待办 ID"] = transaction.todo.id if transaction.todo else None
            if "日期" in fields:
                transaction_dict["日期"] = transaction.created_at.strftime("%Y-%m-%d")
            if "交易描述" in fields:
                transaction_dict["交易描述"] = transaction.notes if transaction.notes else ""
            transactions_data.append(transaction_dict)
        
        # 计算环比数据
        comparison_data = ReportService._calculate_comparison(db, time_dimension, period, categories)
        
        return {
            "time_dimension": time_dimension,
            "period": period,
            "start_date": start_date,
            "end_date": end_date,
            "categories": categories,
            "fields": fields,
            "total_income": total_income,
            "total_expense": total_expense,
            "balance": balance,
            "category_stats": category_stats,
            "transactions": transactions_data,
            "transaction_count": len(transactions),
            "has_data": True,
            "comparison": comparison_data
        }
    
    @staticmethod
    def _get_period_dates(time_dimension: str, period: str) -> tuple[datetime, datetime]:
        """
        根据时间维度和周期计算开始和结束日期
        """
        try:
            if time_dimension == "daily":
                # 格式：YYYY-MM-DD
                start_dt = datetime.strptime(period, "%Y-%m-%d")
                end_dt = start_dt + timedelta(days=1) - timedelta(seconds=1)
                return start_dt, end_dt
            elif time_dimension == "weekly":
                # 格式：YYYY-WW（ISO标准，周一为一周第一天）
                if not period.count("-W") == 1:
                    raise ValueError("周格式应为YYYY-WW，例如2025-W01")
                year_part, week_part = period.split("-W")
                if not year_part.isdigit() or len(year_part) != 4:
                    raise ValueError("周格式应为YYYY-WW，例如2025-W01")
                if not week_part.isdigit() or len(week_part) < 1 or len(week_part) > 2:
                    raise ValueError("周格式应为YYYY-WW，例如2025-W01")
                year, week = map(int, period.split("-W"))
                if week < 1 or week > 53:
                    raise ValueError("周数应在1-53之间")
                # 使用isocalendar方法计算ISO标准的周日期
                # 创建一个日期对象，然后调整到目标周
                # 首先获取当年的第一个周一
                first_day_of_year = datetime(year, 1, 1)
                # 计算第一个周一的日期
                if first_day_of_year.weekday() == 0:  # 周一
                    first_monday = first_day_of_year
                else:
                    days_until_monday = 0 - first_day_of_year.weekday()
                    if days_until_monday <= 0:
                        days_until_monday += 7
                    first_monday = first_day_of_year + timedelta(days=days_until_monday)
                # 计算目标周的起始日期
                start_dt = first_monday + timedelta(weeks=week - 1)
                end_dt = start_dt + timedelta(days=7) - timedelta(seconds=1)
                return start_dt, end_dt
            elif time_dimension == "monthly":
                # 格式：YYYY-MM
                start_dt = datetime.strptime(period + "-01", "%Y-%m-%d")
                # 计算下个月的第一天
                if start_dt.month == 12:
                    end_dt = datetime.strptime(f"{start_dt.year + 1}-01-01", "%Y-%m-%d")
                else:
                    end_dt = datetime.strptime(f"{start_dt.year}-{start_dt.month + 1:02d}-01", "%Y-%m-%d")
                end_dt -= timedelta(seconds=1)
                return start_dt, end_dt
            elif time_dimension == "quarterly":
                # 格式：YYYY-Q1/Q2/Q3/Q4
                year, quarter = period.split("-Q")
                quarter = int(quarter)
                if quarter not in [1, 2, 3, 4]:
                    raise ValueError("季度格式应为YYYY-Q1至Q4")
                start_month = (quarter - 1) * 3 + 1
                start_dt = datetime.strptime(f"{year}-{start_month:02d}-01", "%Y-%m-%d")
                # 计算下一季度的第一天
                if quarter == 4:
                    end_dt = datetime.strptime(f"{int(year) + 1}-01-01", "%Y-%m-%d")
                else:
                    end_dt = datetime.strptime(f"{year}-{start_month + 3:02d}-01", "%Y-%m-%d")
                end_dt -= timedelta(seconds=1)
                return start_dt, end_dt
            elif time_dimension == "yearly":
                # 格式：YYYY
                start_dt = datetime.strptime(f"{period}-01-01", "%Y-%m-%d")
                end_dt = datetime.strptime(f"{period}-12-31 23:59:59", "%Y-%m-%d %H:%M:%S")
                return start_dt, end_dt
        except ValueError as e:
            raise ValueError(f"无效的{time_dimension}周期格式: {str(e)}")
    
    @staticmethod
    def _calculate_comparison(
        db: Session,
        time_dimension: str,
        period: str,
        categories: Optional[List[str]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        计算环比数据
        """
        try:
            # 获取当前周期的开始和结束日期
            current_start, current_end = ReportService._get_period_dates(time_dimension, period)
            
            # 获取上一同期的开始和结束日期
            prev_start, prev_end, prev_period = ReportService._get_previous_period(
                time_dimension, period, current_start
            )
            
            if prev_start is None or prev_end is None or prev_period is None:
                return None
            
            # 查询当前周期的数据
            current_query = db.query(Transaction)
            current_query = current_query.filter(
                and_(Transaction.created_at >= current_start, Transaction.created_at <= current_end)
            )
            
            if categories:
                current_query = current_query.filter(Transaction.category.in_(categories))
            
            current_transactions = current_query.all()
            current_total_income = sum(t.amount for t in current_transactions if t.amount > 0)
            current_total_expense = -sum(t.amount for t in current_transactions if t.amount < 0)
            current_balance = current_total_income - current_total_expense
            
            # 查询上一同期的数据
            prev_query = db.query(Transaction)
            prev_query = prev_query.filter(
                and_(Transaction.created_at >= prev_start, Transaction.created_at <= prev_end)
            )
            
            if categories:
                prev_query = prev_query.filter(Transaction.category.in_(categories))
            
            prev_transactions = prev_query.all()
            
            if not prev_transactions:
                return {
                    "period": prev_period,
                    "total_income": 0,
                    "total_expense": 0,
                    "balance": 0,
                    "income_growth": None,
                    "expense_growth": None,
                    "balance_growth": None
                }
            
            # 计算上一同期的总收入和支出
            prev_total_income = sum(t.amount for t in prev_transactions if t.amount > 0)
            prev_total_expense = -sum(t.amount for t in prev_transactions if t.amount < 0)
            prev_balance = prev_total_income - prev_total_expense
            
            # 计算增长百分比
            income_growth = ReportService._calculate_growth_percentage(prev_total_income, current_total_income)
            expense_growth = ReportService._calculate_growth_percentage(prev_total_expense, current_total_expense)
            balance_growth = ReportService._calculate_growth_percentage(prev_balance, current_balance)
            
            return {
                "period": prev_period,
                "total_income": prev_total_income,
                "total_expense": prev_total_expense,
                "balance": prev_balance,
                "income_growth": income_growth,
                "expense_growth": expense_growth,
                "balance_growth": balance_growth
            }
        except Exception as e:
            return None
    
    @staticmethod
    def _get_previous_period(
        time_dimension: str,
        period: str,
        current_start: datetime
    ) -> tuple[Optional[datetime], Optional[datetime], Optional[str]]:
        """
        获取上一同期的开始日期、结束日期和周期标识
        """
        try:
            if time_dimension == "daily":
                prev_start = current_start - timedelta(days=1)
                prev_end = prev_start + timedelta(days=1) - timedelta(seconds=1)
                prev_period = prev_start.strftime("%Y-%m-%d")
            elif time_dimension == "weekly":
                prev_start = current_start - timedelta(days=7)
                prev_end = prev_start + timedelta(days=7) - timedelta(seconds=1)
                prev_period = prev_start.strftime("%Y-W%W")
            elif time_dimension == "monthly":
                if current_start.month == 1:
                    prev_start = datetime(current_start.year - 1, 12, 1)
                else:
                    prev_start = datetime(current_start.year, current_start.month - 1, 1)
                # 计算上一月的结束日期
                if prev_start.month == 12:
                    prev_end = datetime(prev_start.year + 1, 1, 1)
                else:
                    prev_end = datetime(prev_start.year, prev_start.month + 1, 1)
                prev_end -= timedelta(seconds=1)
                prev_period = prev_start.strftime("%Y-%m")
            elif time_dimension == "quarterly":
                year, quarter = period.split("-Q")
                quarter = int(quarter)
                if quarter == 1:
                    prev_year = int(year) - 1
                    prev_quarter = 4
                else:
                    prev_year = int(year)
                    prev_quarter = quarter - 1
                prev_period = f"{prev_year}-Q{prev_quarter}"
                prev_start, prev_end = ReportService._get_period_dates("quarterly", prev_period)
            elif time_dimension == "yearly":
                prev_start = datetime(int(period) - 1, 1, 1)
                prev_end = datetime(int(period), 1, 1) - timedelta(seconds=1)
                prev_period = str(int(period) - 1)
            else:
                return None, None, None
            
            return prev_start, prev_end, prev_period
        except:
            return None, None, None
    
    @staticmethod
    def _calculate_growth_percentage(prev_value: float, current_value: float) -> Optional[float]:
        """
        计算增长百分比
        """
        if prev_value == 0:
            return None if current_value == 0 else 100.0
        
        growth = ((current_value - prev_value) / prev_value) * 100
        return round(growth, 2)

    @staticmethod
    def format_report(report_data: Dict[str, Any], format_type: str = "text") -> str:
        """
        格式化报表输出

        Args:
            report_data: 报表数据
            format_type: 输出格式，text 或 markdown

        Returns:
            格式化后的报表字符串
        """
        if not report_data["has_data"]:
            # 处理不同时间维度的标题
            if not report_data.get("time_dimension"):
                title = f"{report_data['period']} 月度收支报表"
            else:
                if report_data["time_dimension"] == "daily":
                    title = f"{report_data['period']} 日报"
                elif report_data["time_dimension"] == "weekly":
                    title = f"{report_data['period']} 周报"
                elif report_data["time_dimension"] == "quarterly":
                    title = f"{report_data['period']} 季报"
                elif report_data["time_dimension"] == "yearly":
                    title = f"{report_data['period']} 年报"
                else:  # monthly
                    title = f"{report_data['period']} 月度收支报表"
            
            if format_type == "markdown":
                return f"# {title}\n\n暂无数据"
            else:
                return f"{title}\n" + "=" * 50 + "\n\n暂无数据"
        
        if format_type == "markdown":
            return ReportService._format_report_markdown(report_data)
        else:
            return ReportService._format_report_text(report_data)

    @staticmethod
    def _format_report_text(report_data: Dict[str, Any]) -> str:
        """格式化为文本格式"""
        lines = []
        
        # 生成标题
        if not report_data.get("time_dimension"):
            lines.append(f"{report_data['period']} 月度收支报表")
        else:
            if report_data["time_dimension"] == "daily":
                lines.append(f"{report_data['period']} 日报")
            elif report_data["time_dimension"] == "weekly":
                lines.append(f"{report_data['period']} 周报")
            elif report_data["time_dimension"] == "quarterly":
                lines.append(f"{report_data['period']} 季报")
            elif report_data["time_dimension"] == "yearly":
                lines.append(f"{report_data['period']} 年报")
            else:  # monthly
                lines.append(f"{report_data['period']} 月度收支报表")
        
        lines.append("=" * 50)
        
        # 显示自定义时间区间
        if report_data.get("start_date") and report_data.get("end_date"):
            lines.append(f"时间区间: {report_data['start_date']} 至 {report_data['end_date']}")
            lines.append("-" * 50)
        
        # 显示筛选的分类
        if report_data.get("categories"):
            lines.append(f"分类筛选: {', '.join(report_data['categories'])}")
            lines.append("-" * 50)
        
        # 汇总信息
        lines.append(f"总收入: {report_data['total_income']:.2f}")
        lines.append(f"总支出: {report_data['total_expense']:.2f}")
        lines.append(f"结余: {report_data['balance']:.2f}")
        lines.append(f"交易笔数: {report_data['transaction_count']}")
        
        # 环比数据
        if report_data.get("comparison") and report_data["comparison"] is not None:
            lines.append("\n环比分析（与上一同期对比）:")
            lines.append("-" * 50)
            comparison = report_data["comparison"]
            lines.append(f"上一同期: {comparison['period']}")
            lines.append(f"  总收入: {comparison['total_income']:.2f} ({ReportService._format_growth(comparison['income_growth'])})")
            lines.append(f"  总支出: {comparison['total_expense']:.2f} ({ReportService._format_growth(comparison['expense_growth'])})")
            lines.append(f"  结余: {comparison['balance']:.2f} ({ReportService._format_growth(comparison['balance_growth'])})")
        
        # 分类统计
        lines.append("\n分类统计:")
        lines.append("-" * 50)

        for category, stats in sorted(
            report_data["category_stats"].items(),
            key=lambda x: x[1]["income"] + x[1]["expense"],
            reverse=True
        ):
            total = stats["income"] + stats["expense"]
            lines.append(f"{category}:")
            lines.append(f"  收入: {stats['income']:.2f} ({stats['income_percentage']:.1f}%)")
            lines.append(f"  支出: {stats['expense']:.2f} ({stats['expense_percentage']:.1f}%)")
            lines.append(f"  总金额: {total:.2f}")
            lines.append(f"  笔数: {stats['count']}")
            lines.append("-" * 50)
        
        # 交易明细（如果有自定义字段且数据量不大）
        if report_data.get("transactions") and len(report_data["transactions"]) > 0:
            lines.append("\n交易明细:")
            lines.append("-" * 50)
            
            # 表头
            fields = report_data.get("fields", ReportService.SUPPORTED_FIELDS)
            header = "|"
            for field in fields:
                header += f" {field:<15} |"
            lines.append(header)
            lines.append("-" * 50)
            
            # 数据行
            for txn in report_data["transactions"]:
                row = "|"
                for field in fields:
                    value = txn.get(field, "-")
                    if isinstance(value, float):
                        value = f"{value:.2f}"
                    elif value is None:
                        value = "-"
                    row += f" {value:<15} |"
                lines.append(row)

        return "\n".join(lines)

    @staticmethod
    def _format_report_markdown(report_data: Dict[str, Any]) -> str:
        """格式化为Markdown格式"""
        lines = []
        
        # 生成标题
        if not report_data.get("time_dimension"):
            lines.append(f"# {report_data['period']} 月度收支报表")
        else:
            if report_data["time_dimension"] == "daily":
                lines.append(f"# {report_data['period']} 日报")
            elif report_data["time_dimension"] == "weekly":
                lines.append(f"# {report_data['period']} 周报")
            elif report_data["time_dimension"] == "quarterly":
                lines.append(f"# {report_data['period']} 季报")
            elif report_data["time_dimension"] == "yearly":
                lines.append(f"# {report_data['period']} 年报")
            else:  # monthly
                lines.append(f"# {report_data['period']} 月度收支报表")
        lines.append("")
        
        # 显示自定义时间区间
        if report_data.get("start_date") and report_data.get("end_date"):
            lines.append(f"**时间区间:** {report_data['start_date']} 至 {report_data['end_date']}")
            lines.append("")
        
        # 显示筛选的分类
        if report_data.get("categories"):
            lines.append(f"**分类筛选:** {', '.join(report_data['categories'])}")
            lines.append("")
        
        # 汇总信息
        lines.append("## 汇总信息")
        lines.append("| 项目 | 金额 |")
        lines.append("|-----|------|")
        lines.append(f"| 总收入 | {report_data['total_income']:.2f} |")
        lines.append(f"| 总支出 | {report_data['total_expense']:.2f} |")
        lines.append(f"| 结余 | {report_data['balance']:.2f} |")
        lines.append(f"| 交易笔数 | {report_data['transaction_count']} |")
        lines.append("")
        
        # 环比数据
        if report_data.get("comparison") and report_data["comparison"] is not None:
            lines.append("## 环比分析（与上一同期对比）")
            comparison = report_data["comparison"]
            lines.append("| 项目 | 上一同期 | 增长幅度 |")
            lines.append("|-----|---------|---------|")
            lines.append(f"| 总收入 | {comparison['total_income']:.2f} | {ReportService._format_growth(comparison['income_growth'])} |")
            lines.append(f"| 总支出 | {comparison['total_expense']:.2f} | {ReportService._format_growth(comparison['expense_growth'])} |")
            lines.append(f"| 结余 | {comparison['balance']:.2f} | {ReportService._format_growth(comparison['balance_growth'])} |")
            lines.append("")

        # 分类统计
        lines.append("## 分类统计")
        lines.append("| 分类 | 收入 | 收入占比 | 支出 | 支出占比 | 总金额 | 笔数 |")
        lines.append("|-----|------|---------|------|---------|-------|------|")

        for category, stats in sorted(
            report_data["category_stats"].items(),
            key=lambda x: x[1]["income"] + x[1]["expense"],
            reverse=True
        ):
            total = stats["income"] + stats["expense"]
            lines.append(
                f"| {category} | "
                f"{stats['income']:.2f} | "
                f"{stats['income_percentage']:.1f}% | "
                f"{stats['expense']:.2f} | "
                f"{stats['expense_percentage']:.1f}% | "
                f"{total:.2f} | "
                f"{stats['count']} |"
            )
        lines.append("")
        
        # 交易明细
        if report_data.get("transactions") and len(report_data["transactions"]) > 0:
            lines.append("## 交易明细")
            fields = report_data.get("fields", ReportService.SUPPORTED_FIELDS)
            
            # 构建表头
            header = "|"
            for field in fields:
                header += f" {field} |"
            lines.append(header)
            
            # 构建分隔线
            separator = "|"
            for _ in fields:
                separator += "---|"
            lines.append(separator)
            
            # 构建数据行
            for txn in report_data["transactions"]:
                row = "|"
                for field in fields:
                    value = txn.get(field, "-")
                    if isinstance(value, float):
                        value = f"{value:.2f}"
                    elif value is None:
                        value = "-"
                    row += f" {value} |"
                lines.append(row)

        return "\n".join(lines)
    
    @staticmethod
    def _format_growth(growth: Optional[float]) -> str:
        """
        格式化增长百分比
        """
        if growth is None:
            return "-"
        elif growth > 0:
            return f"+{growth:.2f}%"
        else:
            return f"{growth:.2f}%"
