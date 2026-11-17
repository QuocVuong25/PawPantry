import re
import unicodedata
from functools import wraps
from urllib.parse import urlsplit

from flask import abort, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy import or_

from . import admin
from .forms import (
    AdminLoginForm,
    OrderStatusForm,
    ProductForm,
    parse_vnd_amount,
)
from .. import db
from ..main.forms import CustomerForm
from ..models import AdminUser, Customer, Order, Product


ORDER_STATUSES = {
    'pending': 'Chờ xác nhận',
    'confirmed': 'Đã xác nhận',
    'shipped': 'Đang giao',
    'completed': 'Hoàn tất',
    'cancelled': 'Đã hủy',
}


def _admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        admin_id = session.get('admin_user_id')
        g.admin_user = db.session.get(AdminUser, admin_id) if admin_id else None
        if g.admin_user is None:
            session.pop('admin_user_id', None)
            flash('Vui lòng đăng nhập để truy cập trang quản trị.', 'error')
            return redirect(url_for('.login', next=request.path))
        return view(*args, **kwargs)

    return wrapped


def _safe_admin_next(value):
    if not value:
        return None
    parsed = urlsplit(value)
    if (
        parsed.scheme
        or parsed.netloc
        or not parsed.path.startswith('/admin')
        or value.startswith('//')
    ):
        return None
    return value


def _slug_for_product(name, current_id=None):
    name = name.replace('đ', 'd').replace('Đ', 'D')
    slug = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode('ascii')
    slug = re.sub(r'[^a-zA-Z0-9]+', '-', slug.lower()).strip('-') or 'san-pham'
    base_slug = slug[:90].rstrip('-') or 'san-pham'
    candidate = base_slug
    suffix = 2
    while True:
        existing = Product.query.filter_by(slug=candidate).first()
        if existing is None or existing.id == current_id:
            return candidate
        ending = '-{}'.format(suffix)
        candidate = '{}{}'.format(base_slug[:100 - len(ending)], ending)
        suffix += 1


@admin.route('/dang-nhap', methods=['GET', 'POST'])
def login():
    if session.get('admin_user_id'):
        account = db.session.get(AdminUser, session['admin_user_id'])
        if account is not None:
            return redirect(url_for('.dashboard'))
        session.pop('admin_user_id', None)

    form = AdminLoginForm()
    if form.validate_on_submit():
        account = AdminUser.query.filter_by(username=form.username.data.strip()).first()
        if account is not None and account.check_password(form.password.data):
            cart = session.get('cart')
            customer_id = session.get('customer_id')
            session.clear()
            if cart is not None:
                session['cart'] = cart
            if customer_id is not None:
                session['customer_id'] = customer_id
            session['admin_user_id'] = account.id
            return redirect(_safe_admin_next(request.args.get('next')) or url_for('.dashboard'))
        flash('Tên đăng nhập hoặc mật khẩu không chính xác.', 'error')

    return render_template('admin/login.html', form=form)


@admin.post('/dang-xuat')
@_admin_required
def logout():
    session.pop('admin_user_id', None)
    flash('Bạn đã đăng xuất khỏi trang quản trị.', 'success')
    return redirect(url_for('.login'))


@admin.get('/')
@_admin_required
def dashboard():
    return render_template(
        'admin/dashboard.html',
        product_count=Product.query.count(),
        customer_count=Customer.query.count(),
        order_count=Order.query.count(),
        pending_count=Order.query.filter_by(status='pending').count(),
        latest_orders=Order.query.order_by(Order.created_at.desc()).limit(8).all(),
        status_labels=ORDER_STATUSES,
    )


@admin.get('/san-pham')
@_admin_required
def products():
    all_products = Product.query.order_by(Product.id.desc()).all()
    return render_template('admin/products.html', products=all_products)


@admin.route('/san-pham/them', methods=['GET', 'POST'])
@_admin_required
def add_product():
    form = ProductForm()
    if form.validate_on_submit():
        old_price_value = (form.old_price.data or '').strip()
        old_price = parse_vnd_amount(old_price_value) if old_price_value else None
        if old_price is not None and old_price <= parse_vnd_amount(form.price.data):
            form.old_price.errors.append('Giá cũ phải cao hơn giá bán.')
            return render_template('admin/product_form.html', form=form, product=None)

        product = Product(
            slug=_slug_for_product(form.name.data),
            name=form.name.data.strip(),
            category=form.category.data,
            description=form.description.data.strip(),
            price=parse_vnd_amount(form.price.data),
            old_price=old_price,
            image=form.image.data.strip(),
            badge=(form.badge.data or '').strip() or None,
            rating=form.rating.data,
            stock=form.stock.data,
            featured=form.featured.data,
        )
        db.session.add(product)
        db.session.commit()
        flash('Đã thêm sản phẩm vào cửa hàng.', 'success')
        return redirect(url_for('.products'))

    return render_template('admin/product_form.html', form=form, product=None)


@admin.route('/san-pham/<int:product_id>/sua', methods=['GET', 'POST'])
@_admin_required
def edit_product(product_id):
    product = db.get_or_404(Product, product_id)
    form = ProductForm(obj=product)
    if request.method == 'GET':
        form.price.data = str(product.price)
        form.old_price.data = str(product.old_price) if product.old_price is not None else ''

    if form.validate_on_submit():
        old_price_value = (form.old_price.data or '').strip()
        old_price = parse_vnd_amount(old_price_value) if old_price_value else None
        if old_price is not None and old_price <= parse_vnd_amount(form.price.data):
            form.old_price.errors.append('Giá cũ phải cao hơn giá bán.')
            return render_template('admin/product_form.html', form=form, product=product)

        product.slug = _slug_for_product(form.name.data, current_id=product.id)
        product.name = form.name.data.strip()
        product.category = form.category.data
        product.description = form.description.data.strip()
        product.price = parse_vnd_amount(form.price.data)
        product.old_price = old_price
        product.image = form.image.data.strip()
        product.badge = (form.badge.data or '').strip() or None
        product.rating = form.rating.data
        product.stock = form.stock.data
        product.featured = form.featured.data
        db.session.commit()
        flash('Đã cập nhật sản phẩm.', 'success')
        return redirect(url_for('.products'))

    return render_template('admin/product_form.html', form=form, product=product)


@admin.post('/san-pham/<int:product_id>/xoa')
@_admin_required
def delete_product(product_id):
    product = db.get_or_404(Product, product_id)
    db.session.delete(product)
    db.session.commit()
    flash('Đã xóa sản phẩm khỏi cửa hàng.', 'success')
    return redirect(url_for('.products'))


@admin.get('/khach-hang')
@_admin_required
def customers():
    search = request.args.get('q', '').strip()[:100]
    query = Customer.query
    if search:
        pattern = '%{}%'.format(search)
        query = query.filter(
            or_(
                Customer.name.ilike(pattern),
                Customer.email.ilike(pattern),
                Customer.phone.ilike(pattern),
            )
        )
    customer_list = query.order_by(Customer.created_at.desc()).all()
    return render_template('admin/customers.html', customers=customer_list, search=search)


@admin.route('/khach-hang/them', methods=['GET', 'POST'])
@_admin_required
def add_customer():
    form = CustomerForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if Customer.query.filter_by(email=email).first():
            form.email.errors.append('Email này đã có trong danh sách khách hàng.')
            return render_template('admin/customer_form.html', form=form, customer=None)

        customer = Customer(
            name=form.name.data.strip(),
            email=email,
            phone=form.phone.data.strip(),
            address=form.address.data.strip(),
        )
        db.session.add(customer)
        db.session.commit()
        flash('Đã thêm khách hàng.', 'success')
        return redirect(url_for('.customers'))

    return render_template('admin/customer_form.html', form=form, customer=None)


@admin.route('/khach-hang/<int:customer_id>/sua', methods=['GET', 'POST'])
@_admin_required
def edit_customer(customer_id):
    customer = db.get_or_404(Customer, customer_id)
    form = CustomerForm(obj=customer)
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        duplicate = Customer.query.filter(
            Customer.email == email,
            Customer.id != customer.id,
        ).first()
        if duplicate:
            form.email.errors.append('Email này đã thuộc về một khách hàng khác.')
            return render_template('admin/customer_form.html', form=form, customer=customer)

        customer.name = form.name.data.strip()
        customer.email = email
        customer.phone = form.phone.data.strip()
        customer.address = form.address.data.strip()
        db.session.commit()
        flash('Đã cập nhật thông tin khách hàng.', 'success')
        return redirect(url_for('.customers'))

    return render_template('admin/customer_form.html', form=form, customer=customer)


@admin.route('/don-hang', methods=['GET', 'POST'])
@_admin_required
def orders():
    if request.method == 'POST':
        form = OrderStatusForm()
        order_id = request.form.get('order_id', type=int)
        order = db.session.get(Order, order_id) if order_id else None
        if order is None:
            abort(404)
        if form.validate_on_submit():
            order.status = form.status.data
            db.session.commit()
            flash('Đã cập nhật trạng thái đơn hàng.', 'success')
        else:
            flash('Trạng thái đơn hàng không hợp lệ.', 'error')
        return redirect(url_for('.orders'))

    order_list = Order.query.order_by(Order.created_at.desc()).all()
    return render_template(
        'admin/orders.html',
        orders=order_list,
        status_labels=ORDER_STATUSES,
    )
