# payment-ledger
# Payment Ledger API

A small API for moving money between accounts safely.

Moving money sounds simple: you subtract from one account, add to another. But what if the network drops and the app retries? Or what if two payments try to spend the same balance at once? I built this project to work through those problems.

## What it does

- Creates accounts with an opening balance
- Transfers money between accounts
- Charges only once when a request is retried with the same key
- Refuses transfers that would overdraw an account
- Records a debit and a matching credit for every transfer

Built with Python, FastAPI, SQLite and pytest.

## Running it

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Then open `/docs` on port 8000 to try it in your browser.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/accounts` | Create an account |
| GET | `/accounts/{id}` | Check a balance |
| POST | `/transfers` | Move money (needs an `Idempotency-Key` header) |

Amounts are in **cents**, so `1050` actually means $10.50.

```bash
curl -X POST http://localhost:8000/transfers \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: rent-january" \
  -d '{"from_id": 1, "to_id": 2, "amount": 1050}'
```

## Design decisions

**Whole cents, not decimals.** Floating-point numbers tend to introduce tiny rounding errors, which is unacceptable with money.

**Idempotency keys.** The client labels each payment. If the same label arrives again, the API returns the original transfer. Otherwise, if the details differ, it returns an error, keeping a simple structure for the system.

**One writer at a time.** `BEGIN IMMEDIATE` takes SQLite's write lock before reading anything, which ensure that two transfers can't both spend the same money.

## Tests

```bash
python -m pytest -v
```

The tests cover retries, reused keys, insufficient funds, as well as 50 concurrent transfers from one account.

## Current Limitations

- No authentication process, so it isn't safe for real use
- SQLite allows only one writer which in turn limits throughput
- Opening balances aren't recorded as ledger entries
- Balance reads also take the write lock which maintains simplicity, but is a bit slow

## How I'd move this forward

My next step would be to move to PostgreSQL with row-level locking, record opening balances as entries, and add authentication.