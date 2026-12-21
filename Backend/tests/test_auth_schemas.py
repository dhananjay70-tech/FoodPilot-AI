"""Offline schema-validation tests for auth/profile/eval payloads (no DB)."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.auth import (
    LoginRequest,
    ProfileUpdate,
    RegisterRequest,
)
from app.schemas.eval_token import EvalTokenRequest

VALID_PASSWORD = "Str0ng!Passw0rd"


class TestRegisterRequest:
    def test_valid(self):
        req = RegisterRequest(name="Test User", email="a@b.com", password=VALID_PASSWORD)
        assert req.email == "a@b.com"

    def test_mixed_case_email_accepted(self):
        # EmailStr normalizes the domain; the service lowercases the rest
        req = RegisterRequest(name="T", email="User@Example.COM", password=VALID_PASSWORD)
        assert req.email.lower() == "user@example.com"

    @pytest.mark.parametrize("email", ["not-an-email", "a@", "@b.com", "plainaddress"])
    def test_invalid_email(self, email):
        with pytest.raises(ValidationError):
            RegisterRequest(name="T", email=email, password=VALID_PASSWORD)

    @pytest.mark.parametrize("pw", ["", "short", "1234567", "x" * 129])
    def test_weak_or_invalid_password(self, pw):
        # min_length=8; "1234567" is 7 chars; empty/short fail; >128 fails
        with pytest.raises(ValidationError):
            RegisterRequest(name="T", email="a@b.com", password=pw)

    @pytest.mark.parametrize("pw", ["12345678", "aaaaaaaa", VALID_PASSWORD])
    def test_password_min_length_boundary(self, pw):
        req = RegisterRequest(name="T", email="a@b.com", password=pw)
        assert req.password == pw

    @pytest.mark.parametrize("name", ["", "   ", "x" * 121])
    def test_invalid_name(self, name):
        with pytest.raises(ValidationError):
            RegisterRequest(name=name, email="a@b.com", password=VALID_PASSWORD)


class TestLoginRequest:
    def test_valid(self):
        req = LoginRequest(email="a@b.com", password="whatever")
        assert req.email == "a@b.com"

    @pytest.mark.parametrize("email", ["bad", "a@b"])
    def test_invalid_email(self, email):
        with pytest.raises(ValidationError):
            LoginRequest(email=email, password="x")

    def test_empty_password_rejected(self):
        with pytest.raises(ValidationError):
            LoginRequest(email="a@b.com", password="")


class TestProfileUpdate:
    @pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
    def test_valid_diets(self, diet):
        req = ProfileUpdate(diet=diet)
        assert req.diet == diet

    @pytest.mark.parametrize("diet", ["vegan", "VEG", "vegetarian", "", "non-veg"])
    def test_invalid_diet(self, diet):
        with pytest.raises(ValidationError):
            ProfileUpdate(diet=diet)

    def test_valid_budget(self):
        req = ProfileUpdate(budget=Decimal("500.50"))
        assert req.budget == Decimal("500.50")

    @pytest.mark.parametrize("budget", [0, -10, -0.01])
    def test_invalid_budget_nonpositive(self, budget):
        with pytest.raises(ValidationError):
            ProfileUpdate(budget=budget)

    def test_valid_allergens(self):
        req = ProfileUpdate(allergens=["nuts", "dairy"])
        assert req.allergens == ["nuts", "dairy"]

    @pytest.mark.parametrize("allergens", [[""], ["  "], ["nuts", ""], [None]])
    def test_invalid_allergens(self, allergens):
        with pytest.raises(ValidationError):
            ProfileUpdate(allergens=allergens)

    def test_partial_update_fields(self):
        req = ProfileUpdate(city="Pune")
        dumped = req.model_dump(exclude_unset=True)
        assert dumped == {"city": "Pune"}

    def test_no_user_id_field(self):
        # user_id must not be settable through the update payload
        assert "user_id" not in ProfileUpdate.model_fields


class TestEvalTokenRequest:
    @pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
    def test_valid_diets(self, diet):
        req = EvalTokenRequest(diet=diet, city="Mumbai")
        assert req.diet == diet

    @pytest.mark.parametrize("diet", ["vegan", "", "VEG", None])
    def test_invalid_or_missing_diet(self, diet):
        with pytest.raises(ValidationError):
            EvalTokenRequest(diet=diet, city="Mumbai")

    @pytest.mark.parametrize("city", ["", "   ", "x" * 101])
    def test_invalid_city(self, city):
        with pytest.raises(ValidationError):
            EvalTokenRequest(diet="veg", city=city)

    def test_missing_city_rejected(self):
        with pytest.raises(ValidationError):
            EvalTokenRequest(diet="veg")

    def test_missing_diet_rejected(self):
        with pytest.raises(ValidationError):
            EvalTokenRequest(city="Pune")

    def test_defaults(self):
        req = EvalTokenRequest(diet="jain", city="Delhi")
        assert req.allergens == []
        assert req.budget is None

    def test_valid_budget(self):
        req = EvalTokenRequest(diet="veg", city="Goa", budget=1000.0)
        assert req.budget == 1000.0

    @pytest.mark.parametrize("budget", [0, -5])
    def test_invalid_budget(self, budget):
        with pytest.raises(ValidationError):
            EvalTokenRequest(diet="veg", city="Goa", budget=budget)

    def test_allergens_normalized(self):
        req = EvalTokenRequest(diet="veg", city="Goa", allergens=[" nuts ", "dairy"])
        assert req.allergens == ["nuts", "dairy"]

    @pytest.mark.parametrize("allergens", [[""], ["   "], [None]])
    def test_invalid_allergens(self, allergens):
        with pytest.raises(ValidationError):
            EvalTokenRequest(diet="veg", city="Goa", allergens=allergens)
