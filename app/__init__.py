from flask import Flask
import click
from flask_mail import Mail
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from config import config

mail = Mail()
db = SQLAlchemy()
csrf = CSRFProtect()


def create_app(config_name):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    config[config_name].init_app(app)

    mail.init_app(app)
    db.init_app(app)
    csrf.init_app(app)

    @app.template_filter('vnd')
    def format_vnd(amount):
        return '{:,.0f}₫'.format(amount).replace(',', '.')

    from .main import main as main_blueprint
    app.register_blueprint(main_blueprint)

    from .admin import admin as admin_blueprint
    app.register_blueprint(admin_blueprint)

    @app.cli.command('create-admin')
    def create_admin():
        """Create an administrator account using hidden password prompts."""
        from .models import AdminUser

        username = click.prompt('Admin username').strip()
        if not username or len(username) > 64:
            raise click.ClickException('Username must contain between 1 and 64 characters.')
        if AdminUser.query.filter_by(username=username).first():
            raise click.ClickException('That admin username already exists.')

        password = click.prompt('Admin password', hide_input=True, confirmation_prompt=True)
        account = AdminUser(username=username)
        account.set_password(password)
        db.session.add(account)
        db.session.commit()
        click.echo('Administrator account created.')

    @app.cli.command('seed-shop')
    def seed_shop():
        """Insert the sample pet-food catalog if products are missing."""
        from .main.catalog import PRODUCTS
        from .models import Product

        for item in PRODUCTS:
            if Product.query.filter_by(slug=item['slug']).first() is None:
                db.session.add(Product(**item))
        db.session.commit()
        print('Pet-food catalog initialized.')

    return app
