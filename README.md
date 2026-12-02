# Structured Output Reliability Toolkit

Validate model responses against JSON Schema and optionally retry after a categorized failure.
Validation rejects duplicate properties, nonstandard numbers, invalid syntax and schema errors.
Optional formatting repair unwraps a single complete Markdown code fence. It preserves the JSON
inside that fence and never guesses missing values or accepts a partial object.

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python benchmark.py --size 100 --seed 42
```

For real evaluations, pass an operator-configured callable as the provider. It receives the previous
failure category, or `None`, and returns response text. It owns credentials, timeouts and any request
cost controls. The toolkit accepts self-contained Draft 2020-12 schemas, at most four attempts and
responses up to 100,000 UTF-8 bytes. Failure results contain categories and no raw response text.

The benchmark replays the same seeded fixture pairs across both strategies. Timing measures the
local validation and replay path. It provides no estimate of remote model latency or cost.
