# Cost

cartographer uses a free model. It refuses any other, unless you name it **and** set a limit in US dollars.

    uv run python -m cartographer.spending

saves the public price list of OpenRouter and shows your settings. It needs no key and sends none.

| Setting | Meaning |
|---|---|
| `CARTOGRAPHER_MODEL` | the model that writes the map, and explores if nothing else is set |
| `CARTOGRAPHER_EXPLORE_MODEL` | another model for exploring |
| `CARTOGRAPHER_COST_LIMIT` | the most this process may spend, in US dollars. Not set means: no paid model |

Nothing in this project chooses a model by its price.

## What counts as free

The name must end in `:free`, **and** the saved list must not show another price. Everything else is paid, also if its price is unknown.

A price of zero is not enough. On 31 December 2026 the public list had four models with a price of zero and no `:free` in the name, three of them for
music. It also had nine entries with a price of **-1**. Most are routers, which pick a model for you, so their price is not known before. A check like
`price <= 0` would call them free.

## When a request is refused

Before each request, not after it:

1. A paid model without a limit is refused. An empty limit, zero, a negative one, `inf` or a word are no limit.
2. A paid model whose price is missing, below zero or not a number is refused.
3. The most that the request can cost is added to what is spent: one token for each byte that is sent, and the whole reply cap. If that passes the
   limit, it is not sent.

The first bound is far too high on purpose. It is replaced by the real cost when the answer reports one. If the answer has no cost, or never comes, the high
number stays.

If a free model reports a cost, the run stops.

**What it does not do.** The limit is for one process. Two scans at the same time have two limits. It trusts the price list on your disk, which can be old. The
last line of defence is a limit on the key itself, on the site of the provider.

## An empty setting

Before Day 27, `CARTOGRAPHER_MODEL=""` was sent as an empty model name. OpenRouter documents that a request *without* a model uses the default of your account,
which may be a paid one. What it does with an empty name was not tested. Now an empty setting is the same as none, and the free model is named in every
request.

## One free scan, and one that was refused

31 December 2026, click `8.5.0`, planned before the first request, one run each, 17 requests, all with a cost of 0.

**Everything on our model.** 16 requests, 595,344 tokens in. It stopped at the question and was not answered. The map scores 0.84 with the
program of `docs/evals.md`: all 22 names and lines are right, 7 of the 10 most used names, half of their files.

| Part | Requests | Tokens in | Tokens out | Seconds |
|---|---|---|---|---|
| Exploring | 15 | 523,824 | 4,877 | 85 |
| Writing the map | 1 | 71,520 | 2,829 | 30 |

**Exploring on a second free model: refused.** The model was `prime-intellect/intellect-4:free`. It was chosen by a written rule from the public list: free, from another
maker, with tools, at least 1,000,000 tokens, added last. The first request came back with status 400 in 0.1 seconds. It was not tried again.

The likely reason: the list marks reasoning as **mandatory** for this model, and cartographer always sends `reasoning: {"enabled": false}`. The documentation says that such a
model rejects this. It is not proven, because the code kept the status and not the text of the answer. It keeps the text now, and `cartographer.spending` warns about
such a model before a scan.

So there is no result about two models, and nothing here says that a cheaper model would have saved anything.

## What the scans would cost

**This is arithmetic, not a bill.** Real token counts of free scans, times the list price of the paid version of the same model, `nvidia/nemotron-3.5-super-vl`, on
31 December 2026: $0.15 for a million tokens in, $0.47 for a million out.

| Scan of click | Requests | Tokens in | Tokens out | At list price |
|---|---|---|---|---|
| Day 23 | 11 | 133,493 | 7,266 | $0.02 |
| Day 16 | 16 | 423,238 | 9,052 | $0.07 |
| Day 22, no memory | 22 | 533,882 | 13,174 | $0.09 |
| Day 27 | 16 | 595,344 | 7,706 | $0.09 |
| Day 24, one agent, 24 turns | 20 | 1,929,192 | 41,145 | $0.31 |
| Day 20 | 20 | 2,836,001 | 35,257 | $0.44 |

The paid version may answer differently, and use another number of tokens. Discounts for repeated text are not counted.
