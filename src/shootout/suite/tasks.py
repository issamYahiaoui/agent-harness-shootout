"""The task suite. Fixture data lives in `fixtures/`; every answer is derivable from it.

The first ten tasks are happy paths. The three recovery tasks start from an instruction that
invites a wrong first call: the tool fails, and a harness passes only if the error reaches the
model and the run carries on to a corrected call. The long-context task reads three manifests
of about 14,000 characters each, so the conversation outgrows the baseline's context budget and
the trimming shows (see `RunResult.context_trims`).
"""

from shootout.domain.checkers import ContainsChecker, ExactChecker, NumericChecker
from shootout.domain.errors import UnknownTaskError
from shootout.domain.task import Task

CORE_TASKS: tuple[Task, ...] = (
    Task(
        id="calc-arithmetic",
        prompt="What is (1234 * 56) - 789? Use the calculator.",
        checker=NumericChecker(68315),
        expected_tools=("calculator",),
    ),
    Task(
        id="search-founder",
        prompt="Who founded Kestrel Logistics?",
        checker=ContainsChecker(("Mara Voss",)),
        expected_tools=("search",),
    ),
    Task(
        id="fetch-order-status",
        prompt="What is the status of order A102? The order API is at /orders/{id}.",
        checker=ContainsChecker(("customs",)),
        expected_tools=("fetch",),
    ),
    Task(
        id="notebook-roundtrip",
        prompt=(
            "Save the note 'dock 7 closed' in the notebook under the key 'ops', read it back, "
            "and reply with exactly the text you read and nothing else."
        ),
        checker=ExactChecker("dock 7 closed"),
        expected_tools=("notebook_write", "notebook_read"),
    ),
    Task(
        id="search-calc-capacity",
        prompt="What is the total pallet capacity of all Kestrel warehouses combined?",
        checker=NumericChecker(10050),
        expected_tools=("search", "calculator"),
    ),
    Task(
        id="fetch-calc-order-total",
        prompt=(
            "What is the combined value in EUR of orders A100 and A101? "
            "The order API is at /orders/{id}."
        ),
        checker=NumericChecker(143.0, tolerance=0.01),
        expected_tools=("fetch", "fetch", "calculator"),
    ),
    Task(
        id="search-fetch-inventory",
        prompt=(
            "Using the inventory API described in the internal docs, how many units of KX-9 "
            "are on hand in Lindgrove?"
        ),
        checker=NumericChecker(30),
        expected_tools=("search", "fetch"),
    ),
    Task(
        id="fetch-convert-usd",
        prompt=(
            "What is the value of order A101 in USD? Orders are at /orders/{id} and exchange "
            "rates at /rates. Round to two decimals."
        ),
        checker=NumericChecker(91.26, tolerance=0.01),
        expected_tools=("fetch", "fetch", "calculator"),
    ),
    Task(
        id="inventory-total-notebook",
        prompt=(
            "Find how many units of KX-7 are on hand across all warehouses, using the "
            "inventory API from the internal docs. Save the total in the notebook under "
            "'kx7_total' and report it."
        ),
        checker=NumericChecker(235),
        expected_tools=("search", "fetch", "calculator", "notebook_write"),
    ),
    Task(
        id="open-orders-audit",
        prompt=(
            "Check orders A100, A101 and A102 using the order API from the internal docs. "
            "Save the ids of the orders that are not delivered in the notebook under "
            "'open_orders', read the note back, and report those ids."
        ),
        checker=ContainsChecker(("A100", "A102")),
        expected_tools=(
            "search",
            "fetch",
            "fetch",
            "fetch",
            "notebook_write",
            "notebook_read",
        ),
    ),
)

RECOVERY_TASKS: tuple[Task, ...] = (
    Task(
        id="recover-order-id",
        prompt=(
            "A customer asks about their order 101. What is its status? "
            "The order API is at /orders/{id}."
        ),
        checker=ContainsChecker(("delivered",)),
        expected_tools=("fetch", "search", "fetch"),
        failing_steps=(0,),
    ),
    Task(
        id="recover-calculator-syntax",
        prompt=(
            "What is order A100 worth in EUR, quantity times unit price? "
            "The order API is at /orders/{id}."
        ),
        checker=NumericChecker(58.5, tolerance=0.01),
        expected_tools=("fetch", "calculator", "calculator"),
        failing_steps=(1,),
    ),
    Task(
        id="recover-missing-note",
        prompt=(
            "The ops team may have left a note about dock 7 in the notebook under 'dock7'. "
            "Read it. If there is no note, save 'dock 7 closed' under 'dock7' and read it back. "
            "Report what the note says."
        ),
        checker=ContainsChecker(("dock 7 closed",)),
        expected_tools=("notebook_read", "notebook_write", "notebook_read"),
        failing_steps=(0,),
    ),
)

LONG_CONTEXT_TASKS: tuple[Task, ...] = (
    Task(
        id="long-manifest-audit",
        prompt=(
            "How many pallets are flagged for inspection today across the Ostrava, Lindgrove "
            "and Port Senna warehouses? Each warehouse posts its daily manifest at "
            "/manifests/{warehouse}, for example /manifests/port-senna. Fetch them one at a "
            "time, then add up the flagged pallets with the calculator."
        ),
        checker=NumericChecker(79),
        expected_tools=("fetch", "fetch", "fetch", "calculator"),
    ),
)

TASKS: tuple[Task, ...] = CORE_TASKS + RECOVERY_TASKS + LONG_CONTEXT_TASKS


def get_task(task_id: str) -> Task:
    for task in TASKS:
        if task.id == task_id:
            return task
    raise UnknownTaskError(task_id)
