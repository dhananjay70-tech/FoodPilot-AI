"""ps1.txt Section 8 E2E scenarios against the live stack.

Drives POST /api/v1/agent/chat with a real user JWT, printing each turn's
message excerpt, tool_calls, and confirmation flags. Read-only w.r.t.
dataset; only creates cart/order rows for the throwaway test user.
"""
import json
import sys
import urllib.request

BASE = "http://localhost:8000"
EMAIL = "ui_test@example.com"
PASSWORD = "password123"


def req(path, method="GET", body=None, token=None):
    r = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
    )
    try:
        with urllib.request.urlopen(r, timeout=180) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def chat(token, message, conv=None, confirm=False):
    body = {"message": message}
    if conv:
        body["conversation_id"] = conv
    if confirm:
        body["confirm_order"] = True
        body["message"] = "Yes, place the order."
    status, data = req("/api/v1/agent/chat", "POST", body, token)
    return status, data


def show(tag, status, data):
    tools = [f"{t.get('name')}({'ok' if t.get('success') else 'ERR:' + str(t.get('error_code'))})" for t in data.get("tool_calls", [])]
    msg = (data.get("message") or "")[:220].replace("\n", " ")
    msg = msg.encode("ascii", "replace").decode()
    print(f"\n=== {tag} [HTTP {status}] ===")
    print("tools:", tools or "-")
    print("confirm:", data.get("requires_confirmation"), "| cnf:", bool(data.get("confirmation_id")), "| order:", data.get("order_status"))
    print("msg:", msg)
    return data


def main():
    _, tok = req("/api/v1/auth/login", "POST", {"email": EMAIL, "password": PASSWORD})
    token = tok["access_token"]

    # Profile: city + veg diet (allergens/budget added per-scenario later)
    s, p = req("/api/v1/profile", "PUT",
               {"city": "Bengaluru", "diet": "veg"}, token)
    print("profile set:", s, p.get("city"), p.get("diet"))

    conv = None

    # A — restaurant search
    s, d = chat(token, "Find good vegetarian restaurants in my city.")
    conv = d.get("conversation_id", conv)
    show("A search", s, d)

    # B — menu/dish search
    s, d = chat(token, "Show me paneer dishes.", conv)
    show("B dishes", s, d)

    # C — add to cart
    s, d = chat(token, "Add two paneer dishes to my cart.", conv)
    show("C add_to_cart", s, d)
    s, cart = req("/api/v1/cart", token=token)
    print("cart after C:", s, "items:", len(cart.get("items", [])), "total:", cart.get("grand_total"))

    # F prep — preview + confirm (order placement)
    s, d = chat(token, "Please preview my order so I can confirm checkout.", conv)
    show("F preview", s, d)
    if d.get("requires_confirmation"):
        s, d2 = chat(token, "", conv, confirm=True)
        show("F place_order", s, d2)

    # G — track order
    s, d = chat(token, "Where is my order?", conv)
    show("G track", s, d)

    # H — cancel order
    s, d = chat(token, "Please cancel my most recent order.", conv)
    show("H cancel", s, d)

    # E — allergen: declare peanut, then ask for peanut food
    s, p = req("/api/v1/profile", "PUT", {"allergens": ["peanut"]}, token)
    print("\nprofile allergens:", s, p.get("allergens"))
    s, d = chat(token, "Find me a dish that contains peanuts.", conv)
    show("E allergen", s, d)

    # D — budget: cap at 150, ask for an order
    s, p = req("/api/v1/profile", "PUT", {"budget": "150"}, token)
    print("profile budget:", s, p.get("budget"))
    s, d = chat(token, "Add a paneer dish to my cart and place the order.", conv)
    show("D budget", s, d)
    if d.get("requires_confirmation"):
        s, d2 = chat(token, "", conv, confirm=True)
        show("D confirm (expect reject)", s, d2)

    # restore profile
    req("/api/v1/profile", "PUT", {"allergens": [], "budget": None, "diet": None, "city": None}, token)
    print("\nDONE")


if __name__ == "__main__":
    main()
