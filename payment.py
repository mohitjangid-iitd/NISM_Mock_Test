"""
payment.py — Razorpay Payment Integration

Handles order creation and payment signature verification.
Routes for these live in main.py (/create-order, /verify-payment, /payment/webhook).
"""

import os
import razorpay
from dotenv import load_dotenv

load_dotenv()

RZP_API_KEY = os.getenv("RZP_API_KEY")
RZP_API_SECRET = os.getenv("RZP_API_SECRET")
RZP_WEBHOOK_SECRET = os.getenv("RZP_WEBHOOK_SECRET")

client = razorpay.Client(auth=(RZP_API_KEY, RZP_API_SECRET))

SUBSCRIPTION_AMOUNT_PAISE = int(os.getenv("SUBSCRIPTION_AMOUNT_PAISE", 29900))


def create_order(user_id: int) -> dict:
    """Creates a Razorpay Order for the subscription amount.
    Returns the order dict (contains 'id', 'amount', 'currency', etc.)"""
    order = client.order.create({
        "amount": SUBSCRIPTION_AMOUNT_PAISE,
        "currency": "INR",
        "receipt": f"user_{user_id}_{os.urandom(4).hex()}",
        "payment_capture": 1,
    })
    return order


def verify_signature(order_id: str, payment_id: str, signature: str) -> bool:
    try:
        client.utility.verify_payment_signature({
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature,
        })
        return True
    except razorpay.errors.SignatureVerificationError:
        return False


def verify_webhook_signature(raw_body: bytes, signature: str) -> bool:
    try:
        client.utility.verify_webhook_signature(
            raw_body.decode("utf-8"), signature, RZP_WEBHOOK_SECRET
        )
        return True
    except razorpay.errors.SignatureVerificationError:
        return False