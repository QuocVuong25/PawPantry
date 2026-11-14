import secrets
from urllib.parse import urlsplit

from flask import abort, flash, redirect, render_template, request, session, url_for

from . import main
from .catalog import CATEGORIES, PRODUCTS
from .forms import CheckoutForm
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


@main.app_context_processor
def inject_shop_navigation():
    return {
        'cart_count': sum(_cart_quantities().values()),
        'shop_categories': CATEGORIES,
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


@main.route('/san-pham/<slug>')
def product_detail(slug):
    product = Product.query.filter_by(slug=slug).first_or_404()
    return render_template('product_detail.html', product=product)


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
def remove_from_cart(product_id):
    cart = _cart_quantities()
    cart.pop(str(product_id), None)
    session['cart'] = cart
    flash('Đã xóa sản phẩm khỏi giỏ hàng.', 'success')
    return redirect(url_for('.cart'))


@main.route('/thanh-toan', methods=['GET', 'POST'])
def checkout():
    items = _cart_items()
    if not items:
        flash('Giỏ hàng đang trống. Hãy chọn vài món ngon cho bé nhé!', 'error')
        return redirect(url_for('.products'))

    form = CheckoutForm()
    subtotal = _cart_total(items)
    shipping_fee = 0 if subtotal >= FREE_SHIPPING_THRESHOLD else STANDARD_SHIPPING_FEE
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        customer = Customer.query.filter_by(email=email).first()
        if customer is None:
            customer = Customer(
                name=form.name.data.strip(),
                email=email,
                phone=form.phone.data.strip(),
                address=form.address.data.strip(),
            )
            db.session.add(customer)
            db.session.flush()
        else:
            customer.name = form.name.data.strip()
            customer.phone = form.phone.data.strip()
            customer.address = form.address.data.strip()

        order = Order(
            customer_id=customer.id,
            public_id=secrets.token_hex(16),
            customer_name=form.name.data.strip(),
            email=email,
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
