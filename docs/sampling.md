# Sampling configuration

Every request sends these explicitly. Defaults live in `src/cartographer/config.py`
and every one is overridable by environment variable.

| field | default | variable | why this value |
|---|---|---|---|
| `temperature` | 0.0 | `CARTOGRAPHER_TEMPERATURE` | greedy decoding; the least variance available from a parameter |
| `top_p` | 1.0 | `CARTOGRAPHER_TOP_P` | no nucleus truncation, so temperature is the only knob in play |
| `max_tokens` | 2048 | `CARTOGRAPHER_MAX_TOKENS` | enough for a file report; truncation reads as malformed JSON |
| `seed` | unset | `CARTOGRAPHER_SEED` | omitted from the request entirely when unset |
| `reasoning` | off | `CARTOGRAPHER_REASONING` (`1` = on) | a reasoning model's thinking counts against `max_tokens` |

## Why reasoning is off

The default model is a reasoning model: it writes hidden reasoning before the answer, and
those tokens come out of the same `max_tokens` budget. With reasoning left at the
provider's default, describing `src/cartographer/budget.py` spent all 2048 tokens thinking
and returned an empty answer (`finish_reason=length`), which the repair loop could only
report as "not JSON". With `reasoning: {"enabled": false}` the same request finishes in
under a thousand tokens. Asking for low reasoning effort made no difference on this model.

## Why there is no `min_p`

Min-p keeps only tokens whose probability is at least a fraction of the top token's, so its
cut-off adapts to how confident the model is. That makes it a better truncation knob than a
fixed `top_p` when you want a high temperature, for brainstorming or other open-ended text
([Roush and Mahajani on min-p](https://www.thoughtworks.com/en-in/insights/blog/generative-ai/Min-p-sampling-for-LLMs)).
Cartographer does not send it, for two reasons: at temperature 0 the top token always wins,
so a filter on unlikely tokens changes nothing; and the default model does not list `min_p`
among its supported parameters on OpenRouter, so it could be ignored without notice. If a
future day raises the temperature on a model that supports it, move `min_p` instead of
`top_p`, not both.

## What temperature 0 does and does not buy

It makes token selection greedy: given identical logits, the same token wins every
time. It does not make the logits identical. Batched inference, floating-point
non-associativity and a router that may place two identical requests on two different
backends all sit upstream of the sampler.

So `temperature=0` is a variance reduction, not determinism, and the repo does not
claim otherwise.

## Measured agreement

`python -m cartographer.repeat FILE [RUNS]` runs the same analysis N times and reports
how many distinct symbol names appeared in every run.

| file | model | temperature | seed | runs | agreement |
|---|---|---|---|---|---|
| `src/cartographer/budget.py` | `nvidia/nemotron-3.5-super-vl:free` | 0.0 | unset | 3 | 100% |
| `src/cartographer/budget.py` | `nvidia/nemotron-3.5-super-vl:free` | 0.0 | unset | 5 | 100% |
| `src/cartographer/budget.py` | `nvidia/nemotron-3.5-super-vl:free` | 1.0 | unset | 3 | 92% |
| `src/cartographer/budget.py` | `nvidia/nemotron-3.5-super-vl:free` | 1.0 | unset | 5 | 100% |
| `src/cartographer/budget.py` | `nvidia/nemotron-3.5-super-vl:free` | 0.0 | 42 | 3 | 100% |

Measured on 27 November 2026, with reasoning off. At temperature 1.0 one run of three
left out `Meter.__str__`; the next five runs all agreed. One small file, one model, one
day: 100% here is not a determinism guarantee, and the next request may be served by a
different backend.

The metric compares names only. Two runs can agree here and still disagree on every
line number, which is why the eval set later in the series scores content instead.
