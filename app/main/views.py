import secrets
from functools import wraps
from urllib.parse import urlsplit

from flask import abort, flash, g, jsonify, redirect, render_template, request, session, url_for

from . import main
from .catalog import CATEGORIES, PRODUCTS
from .forms import CheckoutForm, LoginForm, RegisterForm
from .. import db
from ..models import Customer, Order, OrderItem, Product


FREE_SHIPPING_THRESHOLD = 399000
STANDARD_SHIPPING_FEE = 29000
MAX_CART_QUANTITY = 99


def _cart_quantities():
    cart = session.get('cart', {})
    if not isinstance(cart, dict):
        session['cart'] = {}
        return {}

    quantities = {}
    for product_id, quantity in cart.items():
        try:
            product_id = int(product_id)
            quantity = int(quantity)
        except (TypeError, ValueError):
            continue
        if product_id > 0 and 1 <= quantity <= MAX_CART_QUANTITY:
            quantities[str(product_id)] = quantity
    if quantities != cart:
        session['cart'] = quantities
    return quantities


def _cart_items():
    quantities = _cart_quantities()
    if not quantities:
        return []
    products = Product.query.filter(Product.id.in_([int(item) for item in quantities])).all()
    items = [(product, quantities[str(product.id)]) for product in products]
    valid_ids = {str(product.id) for product, _ in items}
    if valid_ids != set(quantities):
        session['cart'] = {key: value for key, value in quantities.items() if key in valid_ids}
    return items


def _cart_total(items):
    return sum(product.price * quantity for product, quantity in items)


def _safe_return_url(value):
    if not value:
        return None
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or not parsed.path.startswith('/') or value.startswith('//'):
        return None
    return value


def _current_customer():
    customer_id = session.get('customer_id')
    return db.session.get(Customer, customer_id) if customer_id else None


def customer_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        customer = _current_customer()
        if customer is None:
            session.pop('customer_id', None)
            flash('Vui lòng đăng nhập để tiếp tục.', 'error')
            if request.endpoint == 'main.add_to_cart':
                next_url = _safe_return_url(request.form.get('next'))
                if next_url is None:
                    product = db.session.get(Product, kwargs.get('product_id'))
                    next_url = (
                        url_for('.product_detail', slug=product.slug)
                        if product is not None
                        else url_for('.products')
                    )
            elif request.endpoint in ('main.update_cart', 'main.remove_from_cart'):
                next_url = url_for('.cart')
            else:
                next_url = _safe_return_url(request.path) or url_for('.products')
            return redirect(url_for('.login', next=next_url))
        g.current_customer = customer
        return view(*args, **kwargs)

    return wrapped


@main.app_context_processor
def inject_shop_navigation():
    return {
        'cart_count': sum(_cart_quantities().values()),
        'shop_categories': CATEGORIES,
        'current_customer': _current_customer(),
    }


@main.route('/')
def index():
    featured_products = Product.query.filter_by(featured=True).limit(4).all()
    return render_template(
        'index.html',
        categories=CATEGORIES,
        products=featured_products,
    )


@main.route('/san-pham')
def products():
    query = Product.query
    search_term = request.args.get('q', '').strip()[:100]
    category = request.args.get('category', '').strip().lower()
    sort = request.args.get('sort', 'popular')

    if search_term:
        query = query.filter(
            db.or_(
                Product.name.ilike('%{}%'.format(search_term)),
                Product.description.ilike('%{}%'.format(search_term)),
            )
        )
    if category in ('cho', 'meo'):
        category_name = 'Chó' if category == 'cho' else 'Mèo'
        query = query.filter_by(category=category_name)
    if sort == 'price-asc':
        query = query.order_by(Product.price.asc())
    elif sort == 'price-desc':
        query = query.order_by(Product.price.desc())
    else:
        query = query.order_by(Product.featured.desc(), Product.id.asc())

    return render_template(
        'products.html',
        products=query.all(),
        categories=CATEGORIES,
        selected_category=category,
        search_term=search_term,
        sort=sort,
    )


@main.get('/api/san-pham')
def products_api():
    products = Product.query.order_by(Product.id.asc()).all()
    return jsonify(
        count=len(products),
        products=[
            {
                'id': product.id,
                'slug': product.slug,
                'name': product.name,
                'category': product.category,
                'description': product.description,
                'price': product.price,
                'old_price': product.old_price,
                'image': product.image,
                'badge': product.badge,
                'rating': product.rating,
                'stock': product.stock,
                'featured': product.featured,
            }
            for product in products
        ],
    )


@main.route('/san-pham/<slug>')
def product_detail(slug):
    product = Product.query.filter_by(slug=slug).first_or_404()
    return render_template('product_detail.html', product=product)


@main.route('/dang-ky', methods=['GET', 'POST'])
def register():
    if _current_customer() is not None:
        return redirect(url_for('.products'))
    session.pop('customer_id', None)

    form = RegisterForm()
    next_url = _safe_return_url(request.values.get('next')) or ''
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        customer = Customer.query.filter_by(email=email).first()
        if customer is not None and customer.is_registered:
            form.email.errors.append('Email này đã được đăng ký.')
        else:
            if customer is None:
                customer = Customer(
                    name=form.name.data.strip(),
                    email=email,
                    phone=form.phone.data.strip(),
                    address='',
                )
                db.session.add(customer)
            else:
                customer.name = form.name.data.strip()
                customer.phone = form.phone.data.strip()

            customer.set_password(form.password.data)
            db.session.commit()
            session['customer_id'] = customer.id
            flash('Đăng ký tài khoản thành công.', 'success')
            return redirect(url_for('.products'))

    return render_template('register.html', form=form, next_url=next_url)


@main.route('/dang-nhap', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    next_url = _safe_return_url(request.values.get('next')) or ''
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        customer = Customer.query.filter_by(email=email).first()
        if customer is not None and customer.check_password(form.password.data):
            session['customer_id'] = customer.id
            flash('Đăng nhập thành công.', 'success')
            return redirect(_safe_return_url(request.form.get('next')) or url_for('.products'))
        flash('Email hoặc mật khẩu không đúng.', 'error')

    return render_template('login.html', form=form, next_url=next_url)


@main.post('/dang-xuat')
def logout():
    session.pop('customer_id', None)
    flash('Bạn đã đăng xuất.', 'success')
    return redirect(url_for('.index'))


@main.route('/gio-hang')
def cart():
    items = _cart_items()
    subtotal = _cart_total(items)
    return render_template(
        'cart.html',
        items=items,
        subtotal=subtotal,
        shipping_fee=0 if subtotal >= FREE_SHIPPING_THRESHOLD or subtotal == 0 else STANDARD_SHIPPING_FEE,
        free_shipping_threshold=FREE_SHIPPING_THRESHOLD,
        max_quantity=MAX_CART_QUANTITY,
    )


@main.route('/gio-hang/them/<int:product_id>', methods=['POST'])
@customer_required
def add_to_cart(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    if product.stock < 1:
        flash('Sản phẩm hiện đã hết hàng.', 'error')
        return redirect(_safe_return_url(request.form.get('next')) or url_for('.products'))

    try:
        quantity = int(request.form.get('quantity', '1'))
    except (TypeError, ValueError):
        quantity = 1
    quantity = max(1, min(quantity, MAX_CART_QUANTITY, product.stock))

    cart = _cart_quantities()
    current_quantity = int(cart.get(str(product.id), 0))
    cart[str(product.id)] = min(current_quantity + quantity, MAX_CART_QUANTITY, product.stock)
    session['cart'] = cart
    flash('Đã thêm {} vào giỏ hàng.'.format(product.name), 'success')
    return redirect(_safe_return_url(request.form.get('next')) or url_for('.cart'))


@main.route('/gio-hang/cap-nhat', methods=['POST'])
@customer_required
def update_cart():
    quantities = _cart_quantities()
    for product_id in list(quantities):
        field_name = 'quantity-{}'.format(product_id)
        if field_name not in request.form:
            continue
        try:
            requested_quantity = int(request.form[field_name])
        except (TypeError, ValueError):
            flash('Số lượng sản phẩm không hợp lệ.', 'error')
            return redirect(url_for('.cart'))
        if requested_quantity <= 0:
            quantities.pop(product_id, None)
            continue
        product = db.session.get(Product, int(product_id))
        if product is None or product.stock <= 0:
            quantities.pop(product_id, None)
            continue
        quantities[product_id] = min(requested_quantity, MAX_CART_QUANTITY, product.stock)

    session['cart'] = quantities
    flash('Giỏ hàng đã được cập nhật.', 'success')
    return redirect(url_for('.cart'))


@main.route('/gio-hang/xoa/<int:product_id>', methods=['POST'])
@customer_required
def remove_from_cart(product_id):
    cart = _cart_quantities()
    cart.pop(str(product_id), None)
    session['cart'] = cart
    flash('Đã xóa sản phẩm khỏi giỏ hàng.', 'success')
    return redirect(url_for('.cart'))


@main.route('/thanh-toan', methods=['GET', 'POST'])
@customer_required
def checkout():
    items = _cart_items()
    if not items:
        flash('Giỏ hàng đang trống. Hãy chọn vài món ngon cho bé nhé!', 'error')
        return redirect(url_for('.products'))

    form = CheckoutForm()
    customer = g.current_customer
    if request.method == 'GET':
        form.name.data = customer.name
        form.email.data = customer.email
        form.phone.data = customer.phone
        form.address.data = customer.address
    subtotal = _cart_total(items)
    shipping_fee = 0 if subtotal >= FREE_SHIPPING_THRESHOLD else STANDARD_SHIPPING_FEE
    if form.validate_on_submit():
        customer.name = form.name.data.strip()
        customer.phone = form.phone.data.strip()
        customer.address = form.address.data.strip()

        order = Order(
            customer_id=customer.id,
            public_id=secrets.token_hex(16),
            customer_name=form.name.data.strip(),
            email=customer.email,
            phone=form.phone.data.strip(),
            address=form.address.data.strip(),
            note=form.note.data.strip() or None,
            subtotal=subtotal,
            shipping_fee=shipping_fee,
            total=subtotal + shipping_fee,
            status='pending',
        )
        db.session.add(order)
        db.session.flush()
        for product, quantity in items:
            if quantity > product.stock:
                flash('Số lượng {} vừa thay đổi. Vui lòng kiểm tra lại giỏ hàng.'.format(product.name), 'error')
                db.session.rollback()
                return redirect(url_for('.cart'))
            db.session.add(
                OrderItem(
                    order_id=order.id,
                    product_name=product.name,
                    product_slug=product.slug,
                    unit_price=product.price,
                    quantity=quantity,
                )
            )
            product.stock -= quantity

        db.session.commit()
        session['cart'] = {}
        return redirect(url_for('.order_confirmation', public_id=order.public_id))

    return render_template(
        'checkout.html',
        form=form,
        items=items,
        subtotal=subtotal,
        shipping_fee=shipping_fee,
        total=subtotal + shipping_fee,
    )


@main.route('/don-hang/<public_id>')
def order_confirmation(public_id):
    order = Order.query.filter_by(public_id=public_id).first_or_404()
    return render_template('order_confirmation.html', order=order)
