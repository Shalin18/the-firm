"""Example data for screens.py: every list has something in it, and some work is waiting."""
import test_hidden as H


def fill(t):
    for n, name in enumerate(("Lindqvist Marine AB", "Oasis Trading LLC", "A long customer name that a real company could have, W" + "w" * 24 + " and Sons Ltd")):
        t.make(t.u("chris"), n, name)
    t.send("invoices", H.HEAD + "".join(f"INV-{n:05},{n % 3 + 1},EUR,{n * 137 + 50}.40,2026-11-0{n % 9 + 1},2026-1{n % 2 + 1}-28\n" for n in range(1, 25)))
    ids = t.bank(*[(f"{n * 137 + 50}.40", f"Payment inv {n}", f"E2E-{n}", f"2026-11-1{n % 10}") for n in range(1, 13)], ("500.00", "INV-13 INV-14 part payment", "", "2026-11-20"), ("-12.50", "Bank charge November", "", "2026-11-21"))
    t.al(ids[5], ("00006", "872.40")); t.off("00002", "40.00"); t.off("00003", "60.00")
