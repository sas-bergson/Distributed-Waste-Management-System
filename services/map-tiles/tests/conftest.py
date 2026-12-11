import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


TOKEN_A = "token-a"
TOKEN_B = "token-b"
BASE_TILE = (14, 8531, 6123)
