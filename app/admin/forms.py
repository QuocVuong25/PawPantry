import re

from flask_wtf import FlaskForm
from wtforms import BooleanField, FloatField, IntegerField, PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Regexp, ValidationError


class AdminLoginForm(FlaskForm):
    username = StringField('Tên đăng nhập', validators=[DataRequired(), Length(max=64)])
    password = PasswordField('Mật khẩu', validators=[DataRequired(), Length(max=256)])
    submit = SubmitField('Đăng nhập')


class ProductForm(FlaskForm):
    name = StringField('Tên sản phẩm', validators=[DataRequired(), Length(max=120)])
    category = SelectField(
        'Danh mục',
        choices=[('Chó', 'Đồ ăn cho chó'), ('Mèo', 'Đồ ăn cho mèo')],
        validators=[DataRequired()],
    )
    description = TextAreaField(
        'Mô tả',
        validators=[DataRequired(), Length(max=5000)],
    )
    price = StringField(
        'Giá bán (VND)',
        validators=[DataRequired(), Length(max=16)],
        render_kw={'inputmode': 'numeric', 'placeholder': 'Ví dụ: 289000'},
    )
    old_price = StringField(
        'Giá cũ (VND, không bắt buộc)',
        validators=[Length(max=16)],
        render_kw={'inputmode': 'numeric', 'placeholder': 'Ví dụ: 329000'},
    )
    image = StringField(
        'Đường dẫn hình ảnh',
        validators=[
            DataRequired(),
            Length(max=500),
            Regexp(r'^https?://\S+$', message='Hình ảnh phải có đường dẫn http:// hoặc https://.'),
        ],
        render_kw={'type': 'url', 'placeholder': 'https://example.com/hinh-anh.jpg'},
    )
    badge = StringField('Nhãn sản phẩm', validators=[Length(max=40)])
    stock = IntegerField(
        'Số lượng tồn kho',
        validators=[DataRequired(), NumberRange(min=0, max=1000000)],
        render_kw={'min': 0, 'step': 1},
    )
    rating = FloatField(
        'Đánh giá (0–5 sao)',
        validators=[DataRequired(), NumberRange(min=0, max=5)],
        default=5,
        render_kw={'min': 0, 'max': 5, 'step': 0.1},
    )
    featured = BooleanField('Hiển thị nổi bật trên trang chủ')
    submit = SubmitField('Lưu sản phẩm')

    def validate_price(self, field):
        if not _is_vnd_amount(field.data):
            raise ValidationError('Nhập số tiền VND nguyên, ví dụ 289000 hoặc 289.000.')

    def validate_old_price(self, field):
        if field.data and not _is_vnd_amount(field.data):
            raise ValidationError('Giá cũ phải là số VND nguyên.')


def _is_vnd_amount(value):
    if not value:
        return False
    amount = value.strip()
    if not re.fullmatch(r'(?:\d{1,3}(?:\.\d{3})+|\d+)', amount):
        return False
    return 0 < int(amount.replace('.', '')) <= 1000000000


def parse_vnd_amount(value):
    return int(value.strip().replace('.', ''))


class OrderStatusForm(FlaskForm):
    status = SelectField(
        'Trạng thái',
        choices=[
            ('pending', 'Chờ xác nhận'),
            ('confirmed', 'Đã xác nhận'),
            ('shipped', 'Đang giao'),
            ('completed', 'Hoàn tất'),
            ('cancelled', 'Đã hủy'),
        ],
        validators=[DataRequired()],
    )
    submit = SubmitField('Cập nhật')
