from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, flash
from models import db, User, Product, InventoryLog
from routes.auth import login_required, admin_required
from datetime import datetime
from sqlalchemy import desc
import re

inventory_bp = Blueprint('inventory', __name__, url_prefix='/inventory')

def generate_sku():
    """Generate unique SKU"""
    last_product = Product.query.order_by(desc(Product.id)).first()
    if last_product:
        match = re.search(r'PROD(\d+)', last_product.sku)
        if match:
            number = int(match.group(1)) + 1
            return f'PROD{number:03d}'
    return 'PROD001'

@inventory_bp.route('/products')
@login_required
def products():
    """List all products"""
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    
    query = Product.query
    
    if search:
        query = query.filter(
            db.or_(
                Product.name.ilike(f'%{search}%'),
                Product.sku.ilike(f'%{search}%')
            )
        )
    
    if category:
        query = query.filter(Product.category == category)
    
    products = query.order_by(desc(Product.created_at)).paginate(page=page, per_page=20)
    
    # Get all categories for filter
    categories = db.session.query(Product.category).distinct().all()
    categories = [c[0] for c in categories]
    
    return render_template('inventory/products.html',
                         products=products,
                         categories=categories,
                         search=search,
                         category=category)

@inventory_bp.route('/products/add', methods=['GET', 'POST'])
@login_required
def add_product():
    """Add new product"""
    if request.method == 'POST':
        try:
            sku = request.form.get('sku') or generate_sku()
            name = request.form.get('name')
            category = request.form.get('category')
            price = float(request.form.get('price', 0))
            quantity = int(request.form.get('quantity', 0))
            reorder_level = int(request.form.get('reorder_level', 10))
            description = request.form.get('description')
            
            if not name or not category:
                return render_template('inventory/add_product.html', 
                                     error='Name and category are required'), 400
            
            # Check if SKU already exists
            if Product.query.filter_by(sku=sku).first():
                return render_template('inventory/add_product.html',
                                     error='SKU already exists'), 400
            
            product = Product(
                sku=sku,
                name=name,
                category=category,
                price=price,
                quantity=quantity,
                reorder_level=reorder_level,
                description=description,
                created_by=session['user_id']
            )
            
            db.session.add(product)
            db.session.commit()
            
            # Create inventory log
            if quantity > 0:
                log = InventoryLog(
                    product_id=product.id,
                    transaction_type='in',
                    quantity_change=quantity,
                    quantity_before=0,
                    quantity_after=quantity,
                    notes='Initial stock entry',
                    created_by=session['user_id']
                )
                db.session.add(log)
                db.session.commit()
            
            return redirect(url_for('inventory.view_product', product_id=product.id))
        except ValueError:
            return render_template('inventory/add_product.html',
                                 error='Invalid price or quantity'), 400
        except Exception as e:
            db.session.rollback()
            return render_template('inventory/add_product.html',
                                 error=f'Error: {str(e)}'), 500
    
    return render_template('inventory/add_product.html', suggested_sku=generate_sku())

@inventory_bp.route('/products/<int:product_id>')
@login_required
def view_product(product_id):
    """View product details"""
    product = Product.query.get_or_404(product_id)
    logs = InventoryLog.query.filter_by(product_id=product_id).order_by(desc(InventoryLog.created_at)).all()
    
    return render_template('inventory/view_product.html', product=product, logs=logs)

@inventory_bp.route('/products/<int:product_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_product(product_id):
    """Edit product"""
    product = Product.query.get_or_404(product_id)
    
    if request.method == 'POST':
        try:
            product.name = request.form.get('name')
            product.category = request.form.get('category')
            product.price = float(request.form.get('price', 0))
            product.reorder_level = int(request.form.get('reorder_level', 10))
            product.description = request.form.get('description')
            product.updated_at = datetime.utcnow()
            
            db.session.commit()
            return redirect(url_for('inventory.view_product', product_id=product.id))
        except ValueError:
            return render_template('inventory/edit_product.html', product=product,
                                 error='Invalid price or quantity'), 400
        except Exception as e:
            db.session.rollback()
            return render_template('inventory/edit_product.html', product=product,
                                 error=f'Error: {str(e)}'), 500
    
    return render_template('inventory/edit_product.html', product=product)

@inventory_bp.route('/products/<int:product_id>/adjust-stock', methods=['POST'])
@login_required
def adjust_stock(product_id):
    """Adjust product stock"""
    product = Product.query.get_or_404(product_id)
    
    try:
        quantity_change = int(request.form.get('quantity_change', 0))
        notes = request.form.get('notes', '')
        
        if quantity_change == 0:
            return redirect(url_for('inventory.view_product', product_id=product_id))
        
        old_quantity = product.quantity
        product.quantity += quantity_change
        product.updated_at = datetime.utcnow()
        
        # Create inventory log
        log = InventoryLog(
            product_id=product_id,
            transaction_type='adjustment',
            quantity_change=quantity_change,
            quantity_before=old_quantity,
            quantity_after=product.quantity,
            notes=notes or 'Manual adjustment',
            created_by=session['user_id']
        )
        
        db.session.add(log)
        db.session.commit()
        
        return redirect(url_for('inventory.view_product', product_id=product_id))
    except ValueError:
        return redirect(url_for('inventory.view_product', product_id=product_id))

@inventory_bp.route('/api/products')
@login_required
def api_products():
    """API endpoint for products list"""
    products = Product.query.all()
    return jsonify([product.to_dict() for product in products])
