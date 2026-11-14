import unittest
from flask import current_app
from click.testing import CliRunner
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

    def test_checkout_saves_order_and_updates_stock(self):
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
