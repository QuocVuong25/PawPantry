import os
from flask_migrate import Migrate
from app import create_app, db
from app.models import AdminUser, Customer, User, Role, Product, Order, OrderItem

app = create_app(os.getenv('FLASK_CONFIG') or 'default')
migrate = Migrate(app, db)


@app.shell_context_processor
def make_shell_context():
    return dict(
        db=db,
        User=User,
        Role=Role,
        Product=Product,
        AdminUser=AdminUser,
        Customer=Customer,
        Order=Order,
        OrderItem=OrderItem,
    )


@app.cli.command()
def test():
    """Run the unit tests."""
    import unittest
    tests = unittest.TestLoader().discover('tests')
    result = unittest.TextTestRunner(verbosity=2).run(tests)
    if not result.wasSuccessful():
        raise SystemExit(1)
