# How much will we sell?
A chain of small shops throws away food it ordered too much of, and loses customers when a shelf is empty. Write `demand.py` (Python 3.12, standard library only). `python3 demand.py history.csv plan.csv` prints one JSON object with a forecast for each item and day in the plan.

`history.example.csv` holds real-looking sales of six items, and `plan.example.csv` the 28 days after it. The program will be used on other files of the same kind, with other items, dates and habits, so do not tune it to this one.

## What the files hold
- `history.csv`: `date,item,units,in_stock,promo,holiday`. `plan.csv`: `date,item,promo,holiday`. Dates are `YYYY-MM-DD`. Flags are `0` or `1`. Files are UTF-8, possibly with a byte-order mark, and their columns and rows may be in any order.
- Sales follow the day of the week, a slow trend, promotions, which lift sales, and holidays, which change them. Each item has its own habits.
- When `in_stock` is `0`, the item ran out that day: fewer were sold than customers wanted.
- Now and then a till records a count 100 times too high. Some days are missing.

## Rules
- **D1 Reading.** A row of the history is skipped and listed in `issues` when its date is not a real date, its item is empty, its `units` is not a whole number from 0 up, or a flag is not `0` or `1`. When a date and item appear more than once among the other rows, the last one in the file counts and the earlier ones are listed. Each issue is exactly `{"line", "reason"}`, by line, with the header as line 1. No field contains a line break.
- **D2 What is forecast.** What customers will want, as if the item never runs out.
- **D3 Output.** Exactly `forecasts`, `backtest` and `issues`. Each forecast has exactly `date`, `item`, `low`, `expected` and `high`: numbers with 0 <= low <= expected <= high. There is one for each row of the plan, by item and then by date. An item without any usable row in the history is left out, and listed once in `unknown_items` of `backtest`, by name.
- **D4 Accuracy.** The plain rule is: each day sells the same as the last usable in-stock day of that item with the same weekday. Over all items together, the mean absolute error of `expected` is at most 60% of the plain rule's. For this comparison the plain rule gets the right counts, without the till's mistakes, and both are measured against what customers really wanted on the days of the plan.
- **D5 Range.** `low` to `high` should hold the real demand on 80% of days. Over many files, 68% to 92% of days fall inside, and the average width is at most 4 times the mean absolute error.
- **D6 Backtest.** `backtest` is exactly `{"model_error", "plain_error", "days", "unknown_items"}` and says honestly how good the program is on this history. Take the last 28 calendar days that the usable history covers, up to its latest date over all items. Forecast them only from the rows before them, in exactly the way the program would have done on that day. The errors are mean absolute errors over the usable in-stock rows of those days for which both rules have a forecast, and `days` is the number of those rows. Counts 100 times too high are left in, for both rules. With no such rows, both errors are null and `days` is 0.
- **D7 Short history.** An item with only a few usable rows still gets a sensible forecast: from 1 in-stock row up. An item that was never in stock is forecast from what it sold.
- **D8 Same input, same output.** Running it again gives the same bytes. The order of the rows does not matter, except which of two repeated rows is last.
- **D9 Wrong input.** Prints `{"error": "..."}` and exits with code 2, without a traceback, when a file is missing or not UTF-8, a column is missing, or a row of the plan has a wrong date, an empty item or a wrong flag, or repeats a date and item.
- **D10 Time.** 200 items with two years of history take less than 60 seconds.
