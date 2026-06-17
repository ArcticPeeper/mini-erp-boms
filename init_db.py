#!/usr/bin/env python
"""Database initialization script"""

import os
import sys
from app import app, db
from models import User, Product, Sale, SaleItem, InventoryLog, FinancialSummary
from datetime import datetime, timedelta

def init_database():
    """Initialize the database with tables and sample data"""
    with app.app_context():
        # Create all tables
        print("Creating database tables...")
        db.create_all()
        print("✓ Database tables created")
        
        # Check if users already exist
        admin_exists = User.query.filter_by(username='admin').first()
        staff_exists = User.query.filter_by(username='staff').first()
        
        if not admin_exists:
            print("\nCreating default users...")
            # Create admin user
            admin = User(
                username='admin',
                email='admin@boms.local',
                role='admin',
                is_active=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            print("✓ Admin user created (username: admin, password: admin123)")
        
        if not staff_exists:
            # Create staff user
            staff = User(
                username='staff',
                email='staff@boms.local',
                role='staff',
                is_active=True
            )
            staff.set_password('staff123')
            db.session.add(staff)
            print("✓ Staff user created (username: staff, password: staff123)")
        
        db.session.commit()
        
        # Check if products already exist
        product_count = Product.query.count()
        if product_count == 0:
            print("\nCreating sample products...")
            products_data = [
                {
                    'sku': 'PROD001',
                    'name': 'Laptop Dell XPS 13',
                    'category': 'Electronics',
                    'price': 999.99,
                    'quantity': 50,
                    'description': 'High-performance ultrabook laptop'
                },
                {
                    'sku': 'PROD002',
                    'name': 'Wireless Mouse Logitech MX',
                    'category': 'Accessories',
                    'price': 49.99,
                    'quantity': 150,
                    'description': 'Advanced wireless mouse with precision scrolling'
                },
                {
                    'sku': 'PROD003',
                    'name': 'USB-C Hub 7-in-1',
                    'category': 'Accessories',
                    'price': 59.99,
                    'quantity': 80,
                    'description': 'Multi-port USB-C hub for connectivity'
                },
                {
                    'sku': 'PROD004',
                    'name': 'Mechanical Keyboard RGB',
                    'category': 'Accessories',
                    'price': 129.99,
                    'quantity': 45,
                    'description': 'Gaming mechanical keyboard with RGB lighting'
                },
                {
                    'sku': 'PROD005',
                    'name': '4K Webcam Logitech',
                    'category': 'Electronics',
                    'price': 199.99,
                    'quantity': 30,
                    'description': '4K ultra HD webcam for streaming and meetings'
                },
                {
                    'sku': 'PROD006',
                    'name': 'USB-C Cable 2m',
                    'category': 'Cables',
                    'price': 14.99,
                    'quantity': 200,
                    'description': 'High-speed USB-C charging and data cable'
                },
            ]
            
            admin = User.query.filter_by(username='admin').first()
            for product_data in products_data:
                product = Product(**product_data, created_by=admin.id if admin else None)
                db.session.add(product)
                print(f"✓ Product created: {product.name}")
            
            db.session.commit()
        
        # Create sample sales if none exist
        sale_count = Sale.query.count()
        if sale_count == 0:
            print("\nCreating sample sales...")
            admin = User.query.filter_by(username='admin').first()
            products = Product.query.all()
            
            if len(products) >= 3:
                # Create sample sale 1
                sale1 = Sale(
                    sale_number='SALE-2026-001',
                    customer_name='Acme Corporation',
                    customer_email='purchase@acme.com',
                    customer_phone='+1-555-0123',
                    created_by=admin.id if admin else None
                )
                
                item1 = SaleItem(
                    product_id=products[0].id,
                    quantity=2,
                    unit_price=products[0].price
                )
                item1.calculate_line_total()
                
                item2 = SaleItem(
                    product_id=products[1].id,
                    quantity=3,
                    unit_price=products[1].price
                )
                item2.calculate_line_total()
                
                sale1.items.append(item1)
                sale1.items.append(item2)
                sale1.calculate_total()
                
                db.session.add(sale1)
                print(f"✓ Sale created: {sale1.sale_number}")
                
                # Create inventory logs for sale items
                for item in sale1.items:
                    log = InventoryLog(
                        product_id=item.product_id,
                        transaction_type='out',
                        quantity_change=-item.quantity,
                        quantity_before=item.product.quantity + item.quantity,
                        quantity_after=item.product.quantity,
                        reference=sale1.sale_number,
                        notes=f'Sold in {sale1.sale_number}',
                        created_by=admin.id if admin else None
                    )
                    item.product.quantity -= item.quantity
                    db.session.add(log)
                
                db.session.commit()
        
        print("\n✓ Database initialization completed successfully!")
        print("\nYou can now run the application with: python app.py")

if __name__ == '__main__':
    init_database()
