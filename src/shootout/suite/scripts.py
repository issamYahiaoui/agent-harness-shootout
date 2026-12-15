"""What the scripted fake model says, turn by turn, for each task.

The scripts solve each task the way a careful model would, so every harness can be
tested end to end without an API key. Tool results are real: the tools run against
the fixtures, and only the model's side of the conversation is fixed. The recovery scripts
make a wrong call first, as a model reading the instruction literally would, then correct it.
The long-context script reads one large manifest per turn, as the prompt asks.
"""

from shootout.domain.script import ScriptedTurn, answer, calls

SCRIPTS: dict[str, tuple[ScriptedTurn, ...]] = {
    "calc-arithmetic": (
        calls(("calculator", {"expression": "(1234 * 56) - 789"})),
        answer("(1234 * 56) - 789 = 68315"),
    ),
    "search-founder": (
        calls(("search", {"query": "Kestrel founded"})),
        answer("Kestrel Logistics was founded by Mara Voss in 2009."),
    ),
    "fetch-order-status": (
        calls(("fetch", {"path": "/orders/A102"})),
        answer("Order A102 is held at customs."),
    ),
    "notebook-roundtrip": (
        calls(("notebook_write", {"key": "ops", "text": "dock 7 closed"})),
        calls(("notebook_read", {"key": "ops"})),
        answer("dock 7 closed"),
    ),
    "search-calc-capacity": (
        calls(("search", {"query": "warehouse capacity pallets"})),
        calls(("calculator", {"expression": "4200 + 3150 + 2700"})),
        answer("The three warehouses hold 10,050 pallets in total."),
    ),
    "fetch-calc-order-total": (
        calls(("fetch", {"path": "/orders/A100"}), ("fetch", {"path": "/orders/A101"})),
        calls(("calculator", {"expression": "3 * 19.5 + 2 * 42.25"})),
        answer("Orders A100 and A101 are worth 143.00 EUR together."),
    ),
    "search-fetch-inventory": (
        calls(("search", {"query": "inventory API"})),
        calls(("fetch", {"path": "/inventory/KX-9"})),
        answer("Lindgrove has 30 units of KX-9 on hand."),
    ),
    "fetch-convert-usd": (
        calls(("fetch", {"path": "/orders/A101"}), ("fetch", {"path": "/rates"})),
        calls(("calculator", {"expression": "2 * 42.25 * 1.08"})),
        answer("Order A101 is worth 91.26 USD."),
    ),
    "inventory-total-notebook": (
        calls(("search", {"query": "inventory API"})),
        calls(("fetch", {"path": "/inventory/KX-7"})),
        calls(("calculator", {"expression": "120 + 75 + 40"})),
        calls(("notebook_write", {"key": "kx7_total", "text": "235"})),
        answer("There are 235 units of KX-7 on hand; saved under kx7_total."),
    ),
    "open-orders-audit": (
        calls(("search", {"query": "order API"})),
        calls(
            ("fetch", {"path": "/orders/A100"}),
            ("fetch", {"path": "/orders/A101"}),
            ("fetch", {"path": "/orders/A102"}),
        ),
        calls(("notebook_write", {"key": "open_orders", "text": "A100, A102"})),
        calls(("notebook_read", {"key": "open_orders"})),
        answer("Orders not yet delivered: A100, A102."),
    ),
    "recover-order-id": (
        calls(("fetch", {"path": "/orders/101"})),
        calls(("search", {"query": "order id format"})),
        calls(("fetch", {"path": "/orders/A101"})),
        answer("Order 101 is A101 in the order API, and it has been delivered."),
    ),
    "recover-calculator-syntax": (
        calls(("fetch", {"path": "/orders/A100"})),
        calls(("calculator", {"expression": "3 \u00d7 19.5"})),  # the multiplication sign, not "*"
        calls(("calculator", {"expression": "3 * 19.5"})),
        answer("Order A100 is worth 58.50 EUR."),
    ),
    "recover-missing-note": (
        calls(("notebook_read", {"key": "dock7"})),
        calls(("notebook_write", {"key": "dock7", "text": "dock 7 closed"})),
        calls(("notebook_read", {"key": "dock7"})),
        answer("There was no note, so I saved one; it says: dock 7 closed."),
    ),
    "long-manifest-audit": (
        calls(("fetch", {"path": "/manifests/ostrava"})),
        calls(("fetch", {"path": "/manifests/lindgrove"})),
        calls(("fetch", {"path": "/manifests/port-senna"})),
        calls(("calculator", {"expression": "26 + 26 + 27"})),
        answer("79 pallets are flagged for inspection across the three warehouses."),
    ),
}
