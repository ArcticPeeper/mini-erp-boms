from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify
from models import db, User, Product, Sale, SaleItem, InventoryLog, FinancialSummary
from routes.auth import login_required
from datetime import datetime, date
from sqlalchemy import func, desc

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/dashboard')

@dashboard_bp.route('/')
@login_required
def dashboard():
    """Main dashboard"""
    user = User.query.get(session['user_id'])
    
    # Get statistics
    total_products = Product.query.count()
    total_sales = Sale.query.count()
    low_stock_products = Product.query.filter(Product.quantity <= Product.reorder_level).count()
    
    # Get total revenue
    total_revenue = db.session.query(func.sum(Sale.total_amount)).scalar() or 0
    
    # Get today's sales
    today_start = datetime.combine(date.today(), datetime.min.time())
    today_sales = Sale.query.filter(Sale.created_at >= today_start).count()
    today_revenue = db.session.query(func.sum(Sale.total_amount)).filter(
        Sale.created_at >= today_start
    ).scalar() or 0
    
    # Get recent sales
    recent_sales = Sale.query.order_by(desc(Sale.created_at)).limit(5).all()
    
    # Get top products
    top_products = db.session.query(
        Product.name,
        Product.sku,
        func.sum(SaleItem.quantity).label('total_sold')
    ).join(SaleItem).group_by(Product.id).order_by(desc('total_sold')).limit(5).all()
    
    # Get low stock alerts
    low_stock = Product.query.filter(Product.quantity <= Product.reorder_level).all()
    
    return render_template('dashboard/dashboard.html',
                         user=user,
                         total_products=total_products,
                         total_sales=total_sales,
                         low_stock_products=low_stock_products,
                         total_revenue=total_revenue,
                         today_sales=today_sales,
                         today_revenue=today_revenue,
                         recent_sales=recent_sales,
                         top_products=top_products,
                         low_stock=low_stock)

@dashboard_bp.route('/api/stats')
@login_required
def api_stats():
    """API endpoint for dashboard statistics"""
    total_products = Product.query.count()
    total_sales = Sale.query.count()
    total_revenue = db.session.query(func.sum(Sale.total_amount)).scalar() or 0
    low_stock = Product.query.filter(Product.quantity <= Product.reorder_level).count()
    
    return jsonify({
        'total_products': total_products,
        'total_sales': total_sales,
        'total_revenue': round(total_revenue, 2),
        'low_stock': low_stock
    })
