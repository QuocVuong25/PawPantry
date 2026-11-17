import unittest
from flask import current_app
from click.testing import CliRunner
from urllib.parse import parse_qs, urlsplit
from app import create_app, db
from app.admin.forms import ProductForm
from app.main.catalog import PRODUCTS
from app.models import AdminUser, Customer, Order, Product


class BasicsTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing')
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        for item in PRODUCTS:
            db.session.add(Product(**item))
        admin = AdminUser(username='shopadmin')
        admin.set_password('correct horse battery staple')
        db.session.add(admin)
        db.session.commit()
        self.client = self.app.test_client()

    def login_customer(self, email='minhanh@example.com', password='customer password'):
        customer = Customer.query.filter_by(email=email).first()
        if customer is None:
            customer = Customer(
                name='Nguyen Minh Anh',
                email=email,
                phone='0912345678',
                address='12 Nguyen Trai, Quan 1, TP HCM',
            )
            customer.set_password(password)
            db.session.add(customer)
            db.session.commit()
        response = self.client.post(
            '/dang-nhap',
            data={'email': email, 'password': password},
        )
        self.assertEqual(response.status_code, 302)
        return customer

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_app_exists(self):
        self.assertFalse(current_app is None)

    def test_app_is_testing(self):
        self.assertTrue(current_app.config['TESTING'])

    def test_homepage_and_product_search(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Y\xc3\xaau th\xc6\xb0\xc6\xa1ng', response.data)

        response = self.client.get('/san-pham?q=c%C3%A1%20h%E1%BB%93i&category=cho')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'H\xe1\xba\xa1t g\xe1\xba\xa1o l\xe1\xbb\xa9t c\xc3\xa1 h\xe1\xbb\x93i', response.data)

    def test_products_api_returns_json(self):
        response = self.client.get('/api/san-pham')

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.is_json)
        payload = response.get_json()
        self.assertEqual(payload['count'], len(PRODUCTS))
        self.assertEqual(len(payload['products']), len(PRODUCTS))
        self.assertEqual(
            set(payload['products'][0]),
            {
                'id',
                'slug',
                'name',
                'category',
                'description',
                'price',
                'old_price',
                'image',
                'badge',
                'rating',
                'stock',
                'featured',
            },
        )
        self.assertEqual(payload['products'][0]['slug'], 'hat-gao-lut-ca-hoi')

    def test_checkout_saves_order_and_updates_stock(self):
        self.login_customer()
        product = Product.query.filter_by(slug='hat-gao-lut-ca-hoi').first()
        initial_stock = product.stock
        self.client.post(
            '/gio-hang/them/{}'.format(product.id),
            data={'quantity': '2'},
        )

        response = self.client.post(
            '/thanh-toan',
            data={
                'name': 'Nguyen Minh Anh',
                'email': 'minhanh@example.com',
                'phone': '0912345678',
                'address': '12 Nguyen Trai, Quan 1, TP HCM',
                'note': '',
            },
        )
        self.assertEqual(response.status_code, 302)
        confirmation = self.client.get(response.location)
        self.assertEqual(confirmation.status_code, 200)
        self.assertIn(b'M\xc3\xa3 \xc4\x91\xc6\xa1n h\xc3\xa0ng', confirmation.data)

        order = Order.query.one()
        self.assertEqual(order.subtotal, product.price * 2)
        self.assertEqual(order.total, product.price * 2)
        self.assertEqual(order.items[0].quantity, 2)
        self.assertEqual(product.stock, initial_stock - 2)
        self.assertEqual(order.customer.email, 'minhanh@example.com')
        self.assertEqual(Customer.query.count(), 1)

    def test_empty_cart_does_not_allow_checkout(self):
        self.login_customer()
        response = self.client.get('/thanh-toan')
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith('/san-pham'))

    def test_admin_requires_login_and_manages_products(self):
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/dang-nhap', response.location)

        with self.client.session_transaction() as browser_session:
            browser_session['cart'] = {'1': 2}
        response = self.client.post(
            '/admin/dang-nhap',
            data={'username': 'shopadmin', 'password': 'correct horse battery staple'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith('/admin/'))
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session['cart'], {'1': 2})

        response = self.client.post(
            '/admin/san-pham/them',
            data={
                'name': 'Thức ăn ngon cá hồi',
                'category': 'Mèo',
                'description': 'Món ăn dinh dưỡng dành cho mèo.',
                'price': '1.250.000',
                'old_price': '1.500.000',
                'image': 'https://example.com/pet-food.jpg',
                'badge': '',
                'stock': '12',
                'rating': '4.8',
                'featured': 'y',
            },
        )
        self.assertEqual(response.status_code, 302)
        product = Product.query.filter_by(name='Thức ăn ngon cá hồi').one()
        self.assertEqual(product.price, 1250000)
        self.assertEqual(product.old_price, 1500000)
        self.assertEqual(product.slug, 'thuc-an-ngon-ca-hoi')
        self.assertTrue(product.featured)

        response = self.client.post('/admin/dang-xuat')
        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session['cart'], {'1': 2})

    def test_customer_registration_hashes_password_and_logs_in(self):
        response = self.client.post(
            '/dang-ky',
            data={
                'name': 'Nguyen Minh Anh',
                'email': 'new@example.com',
                'phone': '0912345678',
                'password': 'customer password',
                'confirm': 'customer password',
            },
        )
        self.assertEqual(response.status_code, 302)
        customer = Customer.query.filter_by(email='new@example.com').one()
        self.assertNotEqual(customer.password_hash, 'customer password')
        self.assertTrue(customer.check_password('customer password'))
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session['customer_id'], customer.id)

    def test_registration_rejects_duplicate_email_short_password_and_mismatch(self):
        customer = Customer(
            name='Existing Customer',
            email='existing@example.com',
            phone='0912345678',
            address='',
        )
        customer.set_password('customer password')
        db.session.add(customer)
        db.session.commit()

        base_data = {
            'name': 'New Customer',
            'email': 'existing@example.com',
            'phone': '0912345678',
            'password': 'customer password',
            'confirm': 'customer password',
        }
        response = self.client.post('/dang-ky', data=base_data)
        self.assertIn('Email này đã được đăng ký.'.encode(), response.data)
        self.assertEqual(Customer.query.count(), 1)

        base_data['email'] = 'another@example.com'
        base_data['password'] = 'short'
        base_data['confirm'] = 'short'
        response = self.client.post('/dang-ky', data=base_data)
        self.assertIn('Mật khẩu phải có ít nhất 8 ký tự.'.encode(), response.data)
        self.assertIsNone(Customer.query.filter_by(email='another@example.com').first())

        base_data['password'] = 'customer password'
        base_data['confirm'] = 'different password'
        response = self.client.post('/dang-ky', data=base_data)
        self.assertIn('Mật khẩu nhập lại chưa khớp.'.encode(), response.data)
        self.assertIsNone(Customer.query.filter_by(email='another@example.com').first())

    def test_registration_activates_existing_guest_customer(self):
        customer = Customer(
            name='Old Name',
            email='legacy@example.com',
            phone='0900000000',
            address='Old address',
        )
        db.session.add(customer)
        db.session.commit()

        response = self.client.post(
            '/dang-ky',
            data={
                'name': 'Updated Name',
                'email': 'legacy@example.com',
                'phone': '0912345678',
                'password': 'customer password',
                'confirm': 'customer password',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Customer.query.count(), 1)
        self.assertEqual(customer.id, Customer.query.filter_by(email='legacy@example.com').one().id)
        self.assertTrue(customer.is_registered)
        self.assertEqual(customer.address, 'Old address')

    def test_customer_login_message_next_and_cart_preservation(self):
        self.login_customer(email='login@example.com')
        with self.client.session_transaction() as browser_session:
            browser_session['cart'] = {'1': 2}

        response = self.client.post(
            '/dang-nhap?next=%2Fgio-hang',
            data={'email': 'missing@example.com', 'password': 'wrong password'},
        )
        self.assertIn('Email hoặc mật khẩu không đúng.'.encode(), response.data)
        self.assertNotIn('không tồn tại'.encode(), response.data)

        self.client.post('/dang-xuat')
        with self.client.session_transaction() as browser_session:
            self.assertNotIn('customer_id', browser_session)
            self.assertEqual(browser_session['cart'], {'1': 2})
        response = self.client.post(
            '/dang-nhap',
            data={
                'email': 'login@example.com',
                'password': 'customer password',
                'next': 'https://example.com/',
            },
        )
        self.assertTrue(response.location.endswith('/san-pham'))
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session['cart'], {'1': 2})

    def test_customer_required_redirects_to_login_and_returns_to_product(self):
        product = Product.query.filter_by(slug='hat-gao-lut-ca-hoi').one()
        response = self.client.post(
            '/gio-hang/them/{}'.format(product.id),
            data={'quantity': '1', 'next': '/san-pham?q=ca'},
        )
        self.assertEqual(
            parse_qs(urlsplit(response.location).query).get('next'),
            ['/san-pham?q=ca'],
        )
        self.assertEqual(self.client.get('/gio-hang').status_code, 200)

    def test_customer_checkout_prefills_profile_and_admin_login_keeps_customer(self):
        customer = self.login_customer(email='profile@example.com')
        product = Product.query.filter_by(slug='hat-gao-lut-ca-hoi').one()
        with self.client.session_transaction() as browser_session:
            browser_session['cart'] = {str(product.id): 1}

        response = self.client.get('/thanh-toan')
        self.assertIn(b'value="Nguyen Minh Anh"', response.data)
        self.assertIn(b'value="profile@example.com"', response.data)
        self.assertIn(b'value="0912345678"', response.data)

        self.client.post(
            '/admin/dang-nhap',
            data={'username': 'shopadmin', 'password': 'correct horse battery staple'},
        )
        with self.client.session_transaction() as browser_session:
            self.assertEqual(browser_session['customer_id'], customer.id)
            self.assertIn('admin_user_id', browser_session)

        self.client.post('/dang-xuat')
        with self.client.session_transaction() as browser_session:
            self.assertNotIn('customer_id', browser_session)
            self.assertIn('admin_user_id', browser_session)

    def test_admin_can_add_and_search_customers(self):
        self.client.post(
            '/admin/dang-nhap',
            data={'username': 'shopadmin', 'password': 'correct horse battery staple'},
        )
        response = self.client.post(
            '/admin/khach-hang/them',
            data={
                'name': 'Trần Minh Anh',
                'email': 'minhanh@example.com',
                'phone': '0912345678',
                'address': '12 Nguyễn Trãi, TP HCM',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Customer.query.filter_by(email='minhanh@example.com').count(), 1)

        response = self.client.get('/admin/khach-hang?q=Minh')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'minhanh@example.com', response.data)

    def test_create_admin_command_hashes_password(self):
        result = CliRunner().invoke(
            self.app.cli,
            ['create-admin'],
            input='newadmin\npass123\npass123\n',
        )
        self.assertEqual(result.exit_code, 0, result.output)
        admin = AdminUser.query.filter_by(username='newadmin').one()
        self.assertNotEqual(admin.password_hash, 'pass123')
        self.assertTrue(admin.check_password('pass123'))

    def test_product_price_accepts_vnd_grouping(self):
        form = ProductForm(
            data={
                'name': 'Thức ăn cá hồi',
                'category': 'Mèo',
                'description': 'Món ăn ngon.',
                'price': '1.250.000',
                'old_price': '1.500.000',
                'image': 'https://example.com/pet-food.jpg',
                'stock': 10,
                'rating': 4.5,
            }
        )
        self.assertTrue(form.validate(), form.errors)

        invalid_form = ProductForm(
            data={
                'name': 'Thức ăn cá hồi',
                'category': 'Mèo',
                'description': 'Món ăn ngon.',
                'price': '1,250,000',
                'image': 'javascript:alert(1)',
                'stock': 10,
                'rating': 4.5,
            }
        )
        self.assertFalse(invalid_form.validate())
