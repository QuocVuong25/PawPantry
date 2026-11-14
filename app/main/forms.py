from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Regexp


class CheckoutForm(FlaskForm):
    name = StringField(
        'Họ và tên',
        validators=[DataRequired(), Length(max=100)],
        render_kw={'autocomplete': 'name', 'placeholder': 'Nguyễn Minh Anh'},
    )
    email = StringField(
        'Email',
        validators=[
            DataRequired(),
            Length(max=120),
            Regexp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', message='Email chưa đúng định dạng.'),
        ],
        render_kw={'autocomplete': 'email', 'placeholder': 'ban@email.com'},
    )
    phone = StringField(
        'Số điện thoại',
        validators=[
            DataRequired(),
            Regexp(
                r'^[0-9+() .-]{9,20}$',
                message='Vui lòng nhập số điện thoại hợp lệ.',
            ),
        ],
        render_kw={'autocomplete': 'tel', 'placeholder': '0912 345 678'},
    )
    address = StringField(
        'Địa chỉ nhận hàng',
        validators=[DataRequired(), Length(max=250)],
        render_kw={
            'autocomplete': 'street-address',
            'placeholder': 'Số nhà, đường, phường/xã, quận/huyện, tỉnh/thành',
        },
    )
    note = TextAreaField(
        'Ghi chú cho cửa hàng',
        validators=[Length(max=500)],
        render_kw={'placeholder': 'Thời gian nhận hàng hoặc lưu ý cho thú cưng'},
    )
    submit = SubmitField('Đặt hàng')


class CustomerForm(FlaskForm):
    name = StringField('Họ và tên', validators=[DataRequired(), Length(max=100)])
    email = StringField(
        'Email',
        validators=[
            DataRequired(),
            Length(max=120),
            Regexp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', message='Email chưa đúng định dạng.'),
        ],
    )
    phone = StringField(
        'Số điện thoại',
        validators=[
            DataRequired(),
            Regexp(r'^[0-9+() .-]{9,20}$', message='Số điện thoại chưa hợp lệ.'),
        ],
    )
    address = StringField('Địa chỉ', validators=[DataRequired(), Length(max=250)])
    submit = SubmitField('Lưu khách hàng')
