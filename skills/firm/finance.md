# Financial models

How to build models that someone can check, change and defend. `assets/finance.py` has the calculations in plain Python, tested against published values: ratios, three linked statements, WACC, DCF, LBO, distributions, regression, Monte Carlo, risk measures and forecasts. Copy it into the project instead of writing these again.

## Before any formula

- **The decision:** what will be decided with this, by whom, and which result would change it? That sets the level of detail.
- **The basis of every number:** currency, thousands or millions, nominal or real, before or after tax, date, and source. Never mix them.
- **Three kinds of input, kept apart:** reported figures with their source, assumptions with their reason, and calculated values. Nothing typed into the middle of a formula.
- **Rates as shares:** 8% is 0.08. The kit refuses the most obvious slips, not all of them.
- **Missing data stays missing.** Ask, or make a marked assumption. Never fill in a plausible number.

## Which method

| Question | Method | It fails when |
|---|---|---|
| Is the business healthy? | Ratios over three to five years and against similar companies | One year alone, or companies with other accounting rules |
| Can it pay its bills and debts? | Three linked statements, monthly if cash is tight | Growth without its working capital |
| What is it worth? | DCF, checked against multiples of similar companies | The terminal value is most of the result and nobody says so |
| What can a buyer with debt pay? | LBO with sources and uses, debt schedule and exit | The exit multiple is higher than the entry multiple without a reason |
| What drives a result? | Regression | Few observations, variables that move together, trends in both series |
| How wide is the range of outcomes? | Monte Carlo with stated distributions and correlations | Inputs are treated as independent when they fall together |
| How much can be lost? | Value at risk with expected shortfall, plus named stress cases | Calm years only, or a normal distribution for fat tails |
| Will a loan be repaid? | Probability of default x exposure x loss, cover ratios, Altman Z for listed manufacturers | A score is used outside the kind of company it was built for |
| What comes next? | Forecast that beats the plain rule in a walk-forward test | It was tuned on the period it is judged on |

## Ratios

Profitability: gross, EBITDA, EBIT and net margin, return on assets, equity and invested capital. Equity: return split into margin, turnover and leverage, earnings per share, price to earnings and to book. Debt: debt to equity, net debt to EBITDA, interest cover. Liquidity: current, quick, cash. Efficiency: days of receivables, inventory and payables. Say what moved and why, not only the number. Negative equity or earnings, now or in the year it is averaged with, makes some ratios meaningless: show "not meaningful", never a number.

## Checks that every model must pass

- The balance sheet balances in every period, and the change in cash equals the cash flow statement.
- Net income, depreciation, debt and equity tie across the statements. Uses equal sources in an LBO, and its gain adds up from earnings, multiple, debt paid back and fees.
- Growth for ever stays below the discount rate and near long-term growth of the economy. State the terminal value's share of the total, and the multiple it implies.
- Market values in the WACC, and a discount rate that matches the cash flow: to the firm with WACC, to equity with the cost of equity.
- An IRR also gets the multiple of money, and net present value where flows change sign more than once.
- Rebuild the most important result a second way, by hand or with other code. Differences are explained, not rounded away.

## Statistics that can be trusted

- **Regression:** draw the data first. Report coefficients with intervals, the number of observations and the residuals. Two series with trends seem related when they are not: use changes. A good fit is not a cause.
- **Distributions:** compare several with `fit_distance`, and look at the tails. Market returns have fatter tails than the normal distribution. For an expert's estimate use low, most likely and high.
- **Monte Carlo:** fix the seed, state distributions and correlations, show the median and the 5 to 95% range, the chance of a loss, and which inputs drive the spread. More runs make the average more exact, never the assumptions.
- **Risk:** give the level, the period and the amount. Test the limit against the past with `var_backtest`. Add stress cases, because correlations rise in a crisis.
- **Forecasts:** test by walking forward, and compare with the last value or last season. Choose the method on earlier tests and judge it on later ones: the winner of a contest always looks better than it is. If it does not beat the plain rule there, use the plain rule and say so. Always give a range, and do not read a small gain as proof: on pure chance the kit still sees one in about a quarter of the cases.
- **Trading strategies:** use only what was known at the time, include costs and companies that failed, and keep a last period untouched until the end.

## What the reader gets

One page first: the answer, its range, the three assumptions that matter most and what would change the conclusion. Then low, middle and high cases, a sensitivity table, and the checks with their results. A workbook has separate sheets for inputs, calculations, results and checks, with live formulas (see `files.md`).

## Limits

This is analysis, not investment, tax or legal advice. Say so in the result, and name what a licensed adviser, auditor or accountant must confirm. Never place, change or approve a trade or payment: propose it, and leave the decision to the user. Never send client figures to an outside service without approval.
