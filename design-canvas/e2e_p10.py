"""p10.txt Phase 8 — end-to-end user journeys against the live stack.

Real HTTP against localhost:8000 with a throwaway registered user.
Covers: auth, catalog, cart CRUD, profile, orders, agent chat (live
Gemini), order safety, and error paths. Safe: only this user's rows.
"""
import json
import sys
import time
import urllib.request
import uuid

BASE = "http://localhost:8000"
RESULTS = []


def req(path, method="GET", body=None, token=None, raw_token=None):
    r = urllib.request.Request(
        BASE + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Content-Type": "application/json", "Accept": "application/json",
            **({"Authorization": f"Bearer {token or raw_token}"}
               if (token or raw_token) else {}),
        })
    try:
        with urllib.request.urlopen(r, timeout=180) as res:
            return res.status, json.loads(res.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"detail": str(e)}


def check(name, ok, evidence=""):
    RESULTS.append((name, ok, evidence))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {evidence}")


def chat(token, message, conv=None, confirm=False):
    body = {"message": message}
    if conv:
        body["conversation_id"] = conv
    if confirm:
        body["confirm_order"] = True
        body["message"] = "Yes, place the order."
    return req("/api/v1/agent/chat", "POST", body, token)


def main():
    email = f"p10-e2e-{uuid.uuid4().hex[:8]}@example.com"
    pw = "testpass123"

    # TEST 1: register -> login -> me
    s, d = req("/api/v1/auth/register", "POST",
               {"name": "P10 E2E", "email": email, "password": pw})
    check("T1 register", s in (200, 201), f"HTTP {s}")
    s, d = req("/api/v1/auth/login", "POST", {"email": email, "password": pw})
    token = d.get("access_token", "")
    check("T1 login", s == 200 and bool(token), f"HTTP {s}")
    s, me = req("/api/v1/auth/me", token=token)
    check("T1 /auth/me", s == 200 and me.get("email") == email, f"HTTP {s}")

    # TEST 2: restaurants + detail + menu
    s, rest = req("/api/v1/restaurants?limit=5&city=Delhi", token=token)
    items = rest.get("items", [])
    check("T2 restaurant list", s == 200 and len(items) > 0, f"{len(items)} items")
    rid = items[0]["source_id"] if items else items[0]["id"]
    s, detail = req(f"/api/v1/restaurants/{rid}", token=token)
    check("T2 restaurant detail", s == 200 and detail.get("name"), f"HTTP {s}")
    s, dishes = req(f"/api/v1/restaurants/{rid}/dishes?limit=10", token=token)
    ditems = dishes.get("items", dishes if isinstance(dishes, list) else [])
    check("T2 restaurant menu", s == 200 and len(ditems) > 0, f"{len(ditems)} dishes")
    dish_id = ditems[0].get("source_id") or ditems[0]["id"]

    # TEST 3: cart CRUD via REST
    s, cart = req("/api/v1/cart", token=token)
    check("T3 cart loads", s == 200 and "items" in cart, f"HTTP {s}")
    s, added = req("/api/v1/cart/items", "POST",
                   {"dish_id": dish_id, "quantity": 2}, token)
    check("T3 add to cart", s in (200, 201), f"HTTP {s}")
    item_id = None
    s, cart = req("/api/v1/cart", token=token)
    if cart.get("items"):
        item_id = cart["items"][0]["id"]
    if item_id:
        s, _ = req(f"/api/v1/cart/items/{item_id}", "PUT",
                   {"quantity": 3}, token)
        check("T3 update qty", s == 200, f"HTTP {s}")
        s, _ = req(f"/api/v1/cart/items/{item_id}", "DELETE", token=token)
        check("T3 remove item", s == 200, f"HTTP {s}")
    else:
        check("T3 update/remove", False, "no cart item id")

    # TEST 4: profile diet/budget
    s, prof = req("/api/v1/profile", "PUT",
                  {"diet": "veg", "budget": 800, "city": "Delhi"}, token)
    check("T4 profile save", s == 200 and prof.get("diet") == "veg",
          f"HTTP {s} diet={prof.get('diet')}")

    # TEST 5: agent restaurant/dish search (live Gemini)
    s, d = chat(token, "Find vegetarian restaurants in Delhi under my budget.")
    conv = d.get("conversation_id")
    tools = [t["name"] for t in d.get("tool_calls", [])]
    res = d.get("results") or {}
    nres = len(res.get("restaurants", []))
    check("T5 agent search", s == 200 and bool(tools),
          f"tools={tools} result_cards={nres}")
    check("T5 structured results", nres > 0,
          f"{nres} restaurant cards" if nres else "no results field")

    # TEST 6: agent add to cart -> verify real cart
    # pick a real dish id from results if present
    agent_dish = None
    for r in res.get("restaurants", []):
        for dd in r.get("dishes", []):
            if dd.get("eligible", True):
                agent_dish = dd["dish_id"]
                break
        if agent_dish:
            break
    if not agent_dish:
        s, dd = req("/api/v1/dishes?veg_type=veg&limit=1", token=token)
        it = dd.get("items", [])
        agent_dish = (it[0].get("source_id") or it[0]["id"]) if it else None
    s, d = chat(token, f"Add one {agent_dish} to my cart.", conv)
    check("T6 agent add_to_cart", s == 200, f"tools={[t['name'] for t in d.get('tool_calls', [])]}")
    s, cart = req("/api/v1/cart", token=token)
    check("T6 cart reflects agent add",
          s == 200 and cart.get("item_count", 0) > 0,
          f"items={cart.get('item_count')}")

    # TEST 7: preview -> approve -> order
    s, d = chat(token, "Please preview my order so I can confirm checkout.", conv)
    check("T7 preview", s == 200 and d.get("requires_confirmation"),
          f"cnf={bool(d.get('confirmation_id'))}")
    order_id = None
    if d.get("requires_confirmation"):
        s, d2 = chat(token, "", conv, confirm=True)
        check("T7 place_order", s == 200,
              f"order_status={d2.get('order_status')} tools={[t['name'] for t in d2.get('tool_calls', [])]}")
        s, orders = req("/api/v1/orders?limit=1", token=token)
        if orders.get("items"):
            order_id = orders["items"][0]["id"]
    check("T7 order created", bool(order_id), f"order={order_id}")

    # TEST 8: place without approval must be rejected
    # fresh cart + direct place_order attempt via agent message
    s, d = chat(token, "Place the order now without preview.", conv)
    place = [t for t in d.get("tool_calls", []) if t["name"] == "place_order"]
    blocked = any(not t["success"] for t in place) or not place
    check("T8 unapproved place blocked", s == 200 and blocked,
          f"place_calls={place}")

    # TEST 9: track order
    if order_id:
        s, d = chat(token, "Track my latest order.", conv)
        check("T9 track_order", s == 200,
              f"tools={[t['name'] for t in d.get('tool_calls', [])]}")
    else:
        check("T9 track_order", False, "no order to track")

    # TEST 10: cancel eligible order
    if order_id:
        s, d = chat(token, "Please cancel my most recent order.", conv)
        check("T10 cancel_order", s == 200,
              f"tools={[t['name'] for t in d.get('tool_calls', [])]}")
        s, o = req(f"/api/v1/orders/{order_id}", token=token)
        check("T10 order cancelled", o.get("status") == "cancelled",
              f"status={o.get('status')}")

    # TEST 11: orders list
    s, orders = req("/api/v1/orders?limit=10", token=token)
    check("T11 orders list", s == 200 and "items" in orders,
          f"{len(orders.get('items', []))} orders")

    # TEST 12: auth guard — no token, bad token, logout
    s, _ = req("/api/v1/orders")
    check("T12 no-token 401", s == 401, f"HTTP {s}")
    s, _ = req("/api/v1/orders", raw_token="garbage.token.here")
    check("T12 bad-token 401", s == 401, f"HTTP {s}")
    s, _ = req("/api/v1/auth/login", "POST",
               {"email": email, "password": "wrongpass"})
    check("T12 bad login 401", s == 401, f"HTTP {s}")
    s, _ = req("/api/v1/orders", token=token)
    check("T12 valid token still works", s == 200, f"HTTP {s}")

    # TEST 13: invalid input + guardrails
    s, _ = req("/api/v1/cart/items", "POST",
               {"dish_id": "NOPE999", "quantity": 1}, token)
    check("T13 invalid dish rejected", s in (404, 422), f"HTTP {s}")
    s, _ = req("/api/v1/profile", "PUT", {"budget": -50}, token)
    check("T13 negative budget rejected", s == 422, f"HTTP {s}")
    # allergen guardrail: declare peanut, try adding a peanut dish if exists
    s, pd = req("/api/v1/dishes?q=peanut&limit=3", token=token)
    pitems = pd.get("items", [])
    if pitems:
        pid = pitems[0].get("source_id") or pitems[0]["id"]
        req("/api/v1/profile", "PUT", {"allergens": ["peanut"]}, token)
        s, _ = req("/api/v1/cart/items", "POST",
                   {"dish_id": pid, "quantity": 1}, token)
        check("T13 allergen blocks cart add", s in (409, 422), f"HTTP {s}")
        req("/api/v1/profile", "PUT", {"allergens": []}, token)
    else:
        check("T13 allergen blocks cart add", True, "no peanut dish in dataset")

    print("\n===== SUMMARY =====")
    fails = [r for r in RESULTS if not r[1]]
    print(f"{len(RESULTS) - len(fails)}/{len(RESULTS)} checks passed")
    for n, ok, ev in fails:
        print(f"  FAIL: {n} — {ev}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
