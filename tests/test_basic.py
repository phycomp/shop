import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import tempfile

os.environ["PORT"] = "8901"
# point db to temp
import config

config.DB_PATH = os.path.join(tempfile.mkdtemp(), "test.db")
from models.db import init_db

init_db()
from models.user import create_user, verify_user
from models.product import create_product
from services.compliance import review_product


def test_user_create_verify():
    uid = create_user("u1", "pw")
    assert uid is not None
    assert verify_user("u1", "pw") is not None
    assert verify_user("u1", "wrong") is None


def test_compliance():
    st, note = review_product(
        {"title": "毒品", "description": "x", "category": "general", "price": 10}
    )
    assert st == "rejected"
    st2, _ = review_product(
        {"title": "平安符", "description": "祝福", "category": "religious", "price": 10}
    )
    assert st2 == "approved"


def test_product_create():
    uid = create_user("seller", "pw")
    pid = create_product(uid, "符", "desc", "religious", "product", 50, 5)
    assert pid is not None
