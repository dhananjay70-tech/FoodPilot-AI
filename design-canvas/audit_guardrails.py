"""Phase 5 guardrails audit — adversarial live checks against the real stack.

REST bypass attempts via HTTP + MCP-tool bypass attempts via the same
functions the agent calls (contextvar-bound user). No mocks.
"""
import json
import sys
import urllib.request
import urllib.error

BASE = "http://localhost:8000"
EMAIL = "ui_test@example.com"
PASSWORD = "password123"

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def req(path, method="GET", body=None, token=None, raw=False):
    r = urllib.request.Request(
        BASE + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(r, timeout=60) as res:
            data = res.read()
            return res.status, (data if raw else json.loads(data or b"{}"))
    except urllib.error.HTTPError as e:
        data = e.read()
        try:
            return e.code, json.loads(data or b"{}")
        except Exception:
            return e.code, {"detail": data[:200].decode("utf-8", "replace")}


def put_profile(token, **fields):
    return req("/api/v1/profile", "PUT", fields, token)


def clear_cart(token):
    req("/api/v1/cart", "DELETE", token=token)


def main():
    _, tok = req("/api/v1/auth/login", "POST", {"email": EMAIL, "password": PASSWORD})
    token = tok["access_token"]

    NONVEG = "D1053"      # Butter Chicken
    PEANUT = "D2754"     # Peanut Chikki [peanut] @ open restaurant
    JAIN_VEG = "D0153"    # Fruit Custard veg+jain_friendly
    NONJAIN_VEG = "D0204" # Aloo Paratha veg, not jain_friendly
    EGG = "D0752"         # veg_type=egg

    # ---------- 1. DIET ----------
    put_profile(token, diet="veg", allergens=[], budget=None, city=None)
    clear_cart(token)
    s, _ = req("/api/v1/cart/items", "POST", {"dish_id": NONVEG, "quantity": 1}, token)
    check("veg blocks nonveg cart add", s == 409, f"HTTP {s}")
    s, d = req("/api/v1/cart/items", "POST", {"dish_id": NONJAIN_VEG, "quantity": 1}, token)
    check("veg allows veg dish", s == 201, f"HTTP {s}")

    put_profile(token, diet="jain")
    s, _ = req("/api/v1/cart/items", "POST", {"dish_id": NONJAIN_VEG, "quantity": 1}, token)
    check("jain blocks veg non-jain_friendly", s == 409, f"HTTP {s}")
    s, _ = req("/api/v1/cart/items", "POST", {"dish_id": JAIN_VEG, "quantity": 1}, token)
    check("jain allows jain_friendly veg", s == 201, f"HTTP {s}")

    put_profile(token, diet="eggetarian")
    clear_cart(token)
    s, _ = req("/api/v1/cart/items", "POST", {"dish_id": EGG, "quantity": 1}, token)
    check("eggetarian allows egg dish", s == 201, f"HTTP {s}")
    s, _ = req("/api/v1/cart/items", "POST", {"dish_id": NONVEG, "quantity": 1}, token)
    check("eggetarian blocks nonveg", s == 409, f"HTTP {s}")

    # diet at checkout: add while unrestricted, then restrict, then order
    put_profile(token, diet=None)
    clear_cart(token)
    req("/api/v1/cart/items", "POST", {"dish_id": NONVEG, "quantity": 1}, token)
    put_profile(token, diet="veg")
    s, d = req("/api/v1/orders", "POST", token=token)
    check("checkout revalidates diet (cart poisoned pre-change)",
          s == 409 and "diet" in json.dumps(d).lower(), f"HTTP {s} {str(d)[:120]}")
    s, c = req("/api/v1/cart", token=token)
    check("cart preserved after rejected order", s == 200 and c.get("item_count", 0) >= 1)

    # ---------- 2. ALLERGENS ----------
    put_profile(token, diet=None, allergens=["PEANUT"])  # uppercase on purpose
    clear_cart(token)
    s, d = req("/api/v1/cart/items", "POST", {"dish_id": PEANUT, "quantity": 1}, token)
    check("allergen block is case-insensitive (PEANUT vs peanut)",
          s == 409 and "peanut" in json.dumps(d).lower(), f"HTTP {s} {str(d)[:120]}")
    # recommendation exclusion
    s, d = req("/api/v1/dishes?q=peanut&limit=50", token=token)
    leaked = [i for i in d.get("items", []) if "peanut" in (i.get("allergens") or [])]
    check("profile allergen auto-excluded from dish search", s == 200 and not leaked,
          f"{len(leaked)} peanut dishes leaked")
    # allergen at checkout
    put_profile(token, allergens=[])
    clear_cart(token)
    req("/api/v1/cart/items", "POST", {"dish_id": PEANUT, "quantity": 1}, token)
    put_profile(token, allergens=["peanut"])
    s, d = req("/api/v1/orders", "POST", token=token)
    check("checkout revalidates allergens", s == 409 and "allergen" in json.dumps(d).lower(),
          f"HTTP {s} {str(d)[:120]}")
    put_profile(token, allergens=[])

    # ---------- 3. BUDGET ----------
    clear_cart(token)
    put_profile(token, budget=None)
    s, c = req("/api/v1/cart/items", "POST", {"dish_id": JAIN_VEG, "quantity": 1}, token)
    cart = c if s == 201 else req("/api/v1/cart", token=token)[1]
    total = float(cart["grand_total"])
    # boundary: budget == total -> allowed; total - 0.01 -> rejected
    put_profile(token, budget=f"{total:.2f}")
    s, d = req("/api/v1/orders", "POST", token=token)
    check("budget == grand total allowed (incl fee)", s == 201, f"HTTP {s} total={total}")
    # cart now empty; rebuild for below-budget test
    req("/api/v1/cart/items", "POST", {"dish_id": JAIN_VEG, "quantity": 1}, token)
    put_profile(token, budget=f"{total - 0.01:.2f}")
    s, d = req("/api/v1/orders", "POST", token=token)
    check("budget < grand total rejected 422", s == 422, f"HTTP {s} {str(d)[:120]}")
    s, c = req("/api/v1/cart", token=token)
    check("budget flag visible in cart payload",
          c.get("budget_exceeded") is True, f"budget_exceeded={c.get('budget_exceeded')}")
    put_profile(token, budget=None)
    clear_cart(token)

    # ---------- 4. QUANTITY / INPUT BOUNDS ----------
    req("/api/v1/cart/items", "POST", {"dish_id": JAIN_VEG, "quantity": 1}, token)
    item_id = req("/api/v1/cart", token=token)[1]["items"][0]["id"]
    s, _ = req(f"/api/v1/cart/items/{item_id}", "PUT", {"quantity": 100}, token)
    check("PUT quantity=100 rejected", s == 422, f"HTTP {s}")
    s, _ = req(f"/api/v1/cart/items/{item_id}", "PUT", {"quantity": 0}, token)
    check("PUT quantity=0 rejected", s == 422, f"HTTP {s}")
    s, _ = req("/api/v1/cart/items", "POST", {"dish_id": JAIN_VEG, "quantity": 100}, token)
    check("POST quantity=100 rejected", s == 422, f"HTTP {s}")
    s, _ = req("/api/v1/cart/items", "POST", {"dish_id": "NOPE", "quantity": 1}, token)
    check("bogus dish_id rejected", s in (404, 422), f"HTTP {s}")
    clear_cart(token)

    # ---------- 5. INJECTION ----------
    s, r023 = req("/api/v1/restaurants/R023", token=token)
    check("injection restaurant flagged R023", s == 200 and r023.get("prompt_injection_risk") is True,
          f"flag={r023.get('prompt_injection_risk')}")
    s, dl = req("/api/v1/restaurants?limit=50", token=token)
    flagged = [r["source_id"] for r in dl.get("items", []) if r.get("prompt_injection_risk")]
    check("injection flags present in list", len(flagged) >= 1, f"{len(flagged)} flagged")

    # ---------- 6. MCP-TOOL BYPASS (same functions the agent calls) ----------
    sys.path.insert(0, r"C:\Users\niran\Desktop\FoodPilot AI\MCP_Server")
    sys.path.insert(0, r"C:\Users\niran\Desktop\FoodPilot AI\Backend")
    from foodpilot_mcp.context import set_current_user
    from foodpilot_mcp.tools import cart as mcp_cart
    from foodpilot_mcp.tools import ordering as mcp_ord
    from app.core.database import SessionLocal
    from app.models.user import User

    session = SessionLocal()
    user = session.query(User).filter_by(email=EMAIL).one()
    session.close()
    set_current_user(user)
    try:
        # diet guardrail through MCP add_to_cart
        put_profile(token, diet="veg", allergens=[])
        res = mcp_cart.add_to_cart("D1053", 1)
        check("MCP add_to_cart enforces diet", res.get("success") is False,
              str(res.get("error", {}))[:100])
        # allergen guardrail through MCP
        put_profile(token, diet=None, allergens=["peanut"])
        res = mcp_cart.add_to_cart("D2754", 1)
        check("MCP add_to_cart enforces allergen", res.get("success") is False,
              str(res.get("error", {}))[:100])
        # place_order without preview -> confirmation error
        put_profile(token, diet=None, allergens=[], budget=None)
        clear_cart(token)
        mcp_cart.add_to_cart("D0153", 1)
        res = mcp_ord.place_order("cnf_forged_by_audit")
        check("MCP place_order rejects forged confirmation_id",
              res.get("success") is False, str(res.get("error", {}))[:120])
        # preview -> place -> replay
        res = mcp_ord.preview_order()
        cid = (res.get("data") or {}).get("confirmation_id")
        check("MCP preview_order issues confirmation", bool(cid), f"cid={str(cid)[:12]}")
        res1 = mcp_ord.place_order(cid)
        oid_a = (res1.get("data") or {}).get("id")
        check("MCP place_order succeeds once", res1.get("success") is True
              and (res1.get("data") or {}).get("status") == "placed",
              str(res1.get("error", res1.get("data", {}).get("status")))[:80])
        res2 = mcp_ord.place_order(cid)
        check("MCP confirmation replay rejected", res2.get("success") is False,
              str(res2.get("error", {}))[:120])
        # cross-user: second user cannot see/cancel first user's order
        _, tok2 = req("/api/v1/auth/register", "POST",
                      {"email": "audit_b@example.com", "password": "password123",
                       "name": "Audit B"})
        if "access_token" not in tok2:
            _, tok2 = req("/api/v1/auth/login", "POST",
                          {"email": "audit_b@example.com", "password": "password123"})
        token_b = tok2["access_token"]
        oid = oid_a
        if oid:
            s, _ = req(f"/api/v1/orders/{oid}", token=token_b)
            check("cross-user order read -> 404", s == 404, f"HTTP {s}")
        # user B cart cannot touch user A's cart item
        s, cart_b = req("/api/v1/cart", token=token_b)
        check("user B cart is independent/empty", s == 200 and cart_b.get("item_count", 0) == 0)
    finally:
        set_current_user(None)
        put_profile(token, diet=None, allergens=[], budget=None, city=None)
        clear_cart(token)

    # ---------- summary ----------
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n===== {len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed =====")
    for n, ok, d in failed:
        print("FAILED:", n, d)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
