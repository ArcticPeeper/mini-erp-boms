from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify
from models import db, User, Product, Sale, SaleItem, InventoryLog, FinancialSummary
from routes.auth import login_required
from datetime import datetime, date
from sqlalchemy import desc
import random
import string

sales_bp = Blueprint('sales', __name__, url_prefix='/sales')

def generate_sale_number():
    """Generate unique sale number"""
    today = date.today().strftime('%Y%m%d')
    last_sale = Sale.query.filter(
        Sale.sale_number.like(f'SALE-{today}-%')
    ).order_by(desc(Sale.id)).first()
    
    if last_sale:
        match = last_sale.sale_number.split('-')[-1]
        try:
            number = int(match) + 1
            return f'SALE-{today}-{number:03d}'
        except:
            pass
    
    return f'SALE-{today}-001'

@sales_bp.route('/transactions')
@login_required
def transactions():
    """List all sales transactions"""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    search = request.args.get('search', '')
    
    query = Sale.query
    
    if status:
        query = query.filter(Sale.status == status)
    
    if search:
        query = query.filter(
            db.or_(
                Sale.sale_number.ilike(f'%{search}%'),
                Sale.customer_name.ilike(f'%{search}%')
            )
        )
    
    sales = query.order_by(desc(Sale.created_at)).paginate(page=page, per_page=20)
    
    return render_template('sales/transactions.html',
                         sales=sales,
                         status=status,
                         search=search)

@sales_bp.route('/new', methods=['GET', 'POST'])
@login_required
def new_sale():
    """Create new sale"""
    if request.method == 'POST':
        try:
            customer_name = request.form.get('customer_name')
            customer_email = request.form.get('customer_email')
            customer_phone = request.form.get('customer_phone')
            tax_amount = float(request.form.get('tax_amount', 0))
            discount_amount = float(request.form.get('discount_amount', 0))
            notes = request.form.get('notes')
            
            if not customer_name:
                return render_template('sales/new_sale.html',
                                     error='Customer name is required',
                                     products=Product.query.filter(Product.quantity > 0).all()), 400
            
            sale = Sale(
                sale_number=generate_sale_number(),
                customer_name=customer_name,
                customer_email=customer_email,
                customer_phone=customer_phone,
                tax_amount=tax_amount,
                discount_amount=discount_amount,
                notes=notes,
                created_by=session['user_id']
            )
            
            # Get sale items from form
            product_ids = request.form.getlist('product_id[]')
            quantities = request.form.getlist('quantity[]')
            
            if not product_ids:
                return render_template('sales/new_sale.html',
                                     error='At least one item is required',
                                     products=Product.query.filter(Product.quantity > 0).all()), 400
            
            total_items = 0
            for product_id, quantity in zip(product_ids, quantities):
                if not product_id or not quantity:
                    continue
                
                product = Product.query.get(product_id)
                if not product:
                    continue
                
                qty = int(quantity)
                if qty <= 0:
                    continue
                
                if qty > product.quantity:
                    return render_template('sales/new_sale.html',
                                         error=f'Insufficient stock for {product.name}',
                                         products=Product.query.filter(Product.quantity > 0).all()), 400
                
                item = SaleItem(
                    product_id=product.id,
                    quantity=qty,
                    unit_price=product.price
                )
                item.calculate_line_total()
                sale.items.append(item)
                total_items += qty
            
            if not sale.items:
                return render_template('sales/new_sale.html',
                                     error='At least one item is required',
                                     products=Product.query.filter(Product.quantity > 0).all()), 400
            
            sale.calculate_total()
            db.session.add(sale)
            db.session.flush()  # Get sale ID before creating logs
            
            # Update inventory and create logs
            for item in sale.items:
                product = item.product
                old_quantity = product.quantity
                product.quantity -= item.quantity
                product.updated_at = datetime.utcnow()
                
                log = InventoryLog(
                    product_id=product.id,
                    transaction_type='out',
                    quantity_change=-item.quantity,
                    quantity_before=old_quantity,
                    quantity_after=product.quantity,
                    reference=sale.sale_number,
                    notes=f'Sold in {sale.sale_number} to {customer_name}',
                    created_by=session['user_id']
                )
                db.session.add(log)
            
            # Update or create financial summary
            today = date.today()
            summary = FinancialSummary.query.filter_by(date=today).first()
            if not summary:
                summary = FinancialSummary(date=today)
                db.session.add(summary)
            
            summary.total_revenue += sale.total_amount
            summary.total_sales_count += 1
            summary.updated_at = datetime.utcnow()
            
            db.session.commit()
            
            return redirect(url_for('sales.view_sale', sale_id=sale.id))
        except ValueError as e:
            db.session.rollback()
            return render_template('sales/new_sale.html',
                                 error=f'Invalid input: {str(e)}',
                                 products=Product.query.filter(Product.quantity > 0).all()), 400
        except Exception as e:
            db.session.rollback()
            return render_template('sales/new_sale.html',
                                 error=f'Error creating sale: {str(e)}',
                                 products=Product.query.filter(Product.quantity > 0).all()), 500
    
    products = Product.query.filter(Product.quantity > 0).all()
    return render_template('sales/new_sale.html',
                         sale_number=generate_sale_number(),
                         products=products)

@sales_bp.route('/sales/<int:sale_id>')
@login_required
def view_sale(sale_id):
    """View sale details"""
    sale = Sale.query.get_or_404(sale_id)
    return render_template('sales/view_sale.html', sale=sale)

@sales_bp.route('/api/sales')
@login_required
def api_sales():
    """API endpoint for sales list"""
    sales = Sale.query.order_by(desc(Sale.created_at)).limit(50).all()
    return jsonify([sale.to_dict() for sale in sales])
