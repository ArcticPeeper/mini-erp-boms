from flask import Blueprint, render_template, request, session
from models import db, Sale, FinancialSummary
from routes.auth import login_required
from datetime import datetime, date, timedelta
from sqlalchemy import func

finance_bp = Blueprint('finance', __name__, url_prefix='/finance')

@finance_bp.route('/summary')
@login_required
def summary():
    """Finance summary dashboard"""
    # Get date range
    days = request.args.get('days', 30, type=int)
    start_date = date.today() - timedelta(days=days)
    
    # Get financial summaries
    summaries = FinancialSummary.query.filter(
        FinancialSummary.date >= start_date
    ).order_by(FinancialSummary.date.desc()).all()
    
    # Calculate totals
    total_revenue = sum(s.total_revenue for s in summaries)
    total_sales = sum(s.total_sales_count for s in summaries)
    avg_revenue_per_day = total_revenue / len(summaries) if summaries else 0
    
    # Get today's summary
    today = date.today()
    today_summary = FinancialSummary.query.filter_by(date=today).first()
    
    # Get highest revenue day
    highest_day = max(summaries, key=lambda x: x.total_revenue) if summaries else None
    
    return render_template('finance/summary.html',
                         summaries=summaries,
                         total_revenue=total_revenue,
                         total_sales=total_sales,
                         avg_revenue_per_day=avg_revenue_per_day,
                         today_summary=today_summary,
                         highest_day=highest_day,
                         days=days)

@finance_bp.route('/revenue')
@login_required
def revenue():
    """Revenue analysis"""
    # Get sales by month
    sales = Sale.query.all()
    
    monthly_data = {}
    for sale in sales:
        month_key = sale.created_at.strftime('%Y-%m')
        if month_key not in monthly_data:
            monthly_data[month_key] = {'revenue': 0, 'count': 0}
        monthly_data[month_key]['revenue'] += sale.total_amount
        monthly_data[month_key]['count'] += 1
    
    # Get sales by customer
    customer_data = db.session.query(
        Sale.customer_name,
        func.sum(Sale.total_amount).label('total_spent'),
        func.count(Sale.id).label('purchase_count')
    ).group_by(Sale.customer_name).order_by(func.sum(Sale.total_amount).desc()).limit(10).all()
    
    return render_template('finance/revenue.html',
                         monthly_data=monthly_data,
                         customer_data=customer_data)

@finance_bp.route('/api/summary')
@login_required
def api_summary():
    """API endpoint for finance summary"""
    today = date.today()
    summary = FinancialSummary.query.filter_by(date=today).first()
    
    if summary:
        return {
            'date': summary.date.isoformat(),
            'total_revenue': summary.total_revenue,
            'total_sales': summary.total_sales_count
        }
    return {
        'date': today.isoformat(),
        'total_revenue': 0,
        'total_sales': 0
    }
