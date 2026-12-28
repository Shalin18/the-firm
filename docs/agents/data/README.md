# Data and AI Specialist (Lola)

**Makes data and AI useful, and measures whether they really work.**

Checks the data first, locks away a test set, and keeps a model only if it beats a plain rule.

| | |
|---|---|
| Role | Data and AI Specialist |
| Nickname | Lola |
| Agent name | `the-firm:firm-data` |
| Tools | Read, edit and write files, run commands, search the web |

## What to ask for

| Area | Example tasks |
|---|---|
| Data quality | Find missing, repeated and impossible values, and say what they do to the result |
| Document extraction | Read fields from invoices, drawings or forms, with precision and recall for each field |
| Prediction | Predict failures, demand or churn, compared with a simple rule |
| Simulation | Calibrate a model on measurements, and test it on others |
| AI features | Compare models for quality, cost and time on the same examples |
| Search and assistants | Test whether answers are supported by the documents |
| In use | Notice when new data no longer looks like the data it was built on |
| Experiments | Compare groups, fit a curve and make the figure, with a record that lets others repeat it |

These are examples, not limits.

## How to ask

Use the role or the nickname:

```text
/firm mid have the Data and AI Specialist measure how well this extraction works on new documents
/firm ask Lola whether we have enough data to predict machine failures
```

## What you get back

The measured result against the plain rule, how it was tested, the largest remaining kind of error, and what is not proven.

## Not the right choice for

Reports in words, or financial models: ask the Analyst or the Financial Analyst.

[Back to the team](../../../README.md#the-team)
