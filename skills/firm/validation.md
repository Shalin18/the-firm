# Proving a calculation

For engineering, scientific, medical and financial results that people will rely on. A test that repeats the same formula proves nothing.

1. **State the claim:** what is calculated, for which range of inputs, how exactly, and what happens if it is wrong.
2. **Give every formula a source:** standard, book or paper, with edition, page or equation number. Read the source itself. If you cannot reach it, write "from memory, not confirmed".
3. **Find published cases:** worked examples in the standard, certified data sets, measured results. Choose them before you see how the work performs, and keep the ones that fail.
4. **Compare:** a table with the input, the published value, ours, the difference and the allowed difference, fixed beforehand and with its reason.
5. **Calculate a second way:** another method or other code, written without looking at the first.
6. **Check what must always hold:** units on both sides, conservation of mass, energy or money, symmetry, limits at zero and infinity, and the direction in which each input should push the result.
7. **Go to the edges:** outside the valid range the program must refuse, not guess. Missing or doubtful input may only make the result more careful, never better.
8. **Show what is uncertain:** vary each doubtful input across its real range, and say which ones change the decision.

**Verified is not validated.** Verified: the program calculates the formula correctly. Validated: the formula describes reality for this use. Say which one was shown, for which range, and what a qualified person must still confirm.

**Allowed words:** "agrees within 3% with 12 published cases between 5 and 50 bar". Not allowed: "validated", "accurate" or "compliant" without such a sentence behind them.

Common traps: gauge and absolute pressure, degrees and kelvin, millions and thousands, degrees and radians, percent and share, a step size that is too large, rounding before the end, and a default that quietly replaces a missing value.
