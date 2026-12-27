from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin  # noqa: F401
from app.models.cart import Cart, CartItem  # noqa: F401
from app.models.order import Order, OrderConfirmation, OrderItem  # noqa: F401
from app.models.restaurant import Dish, Restaurant  # noqa: F401
from app.models.user import User, UserProfile  # noqa: F401
from app.models.account import Favorite, UserAddress  # noqa: F401
from app.models.offer import CartCoupon, Coupon, CouponRedemption  # noqa: F401
<<<<<<< Updated upstream
from app.models.tracking import OrderRider, OrderTracking  # noqa: F401
from app.models.email_otp import EmailOtp  # noqa: F401
=======
>>>>>>> Stashed changes
