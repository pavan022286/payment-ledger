"""This file represents the payment ledger REST API"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from db import init_db, transaction

@asynccontextmanager
async def lifespan(app):
    init_db()  #runs once when the server starts
    yield

app = FastAPI(title="Payment Ledger", lifespan=lifespan)

class NewAccount(BaseModel):
    name: str = Field(min_length=1)
    opening_balance: int = Field(default=0, ge=0, le=10**12)  #cents


@app.post("/accounts", status_code=201)
def create_account(body: NewAccount):
    with transaction() as db:
        #the "?" placeholders protect against SQL injection
        cur = db.execute("INSERT INTO accounts (name, balance) VALUES (?, ?)",
                         (body.name, body.opening_balance))
        return {"id": cur.lastrowid, "name": body.name, "balance": body.opening_balance}


@app.get("/accounts/{account_id}")
def get_account(account_id: int):
    with transaction() as db:
        row = db.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Account not found")
        return dict(row)


class NewTransfer(BaseModel):
    from_id: int
    to_id: int
    amount: int = Field(gt=0, le=10**12)  #cents

@app.post("/transfers", status_code=201)
def create_transfer(body: NewTransfer, idempotency_key: str = Header(min_length=1)):
    if body.from_id == body.to_id:
        raise HTTPException(400, "The accounts must differ")

    with transaction() as db:
        #if we've seen this key before we know it's a retry so don't charge again
        old = db.execute("SELECT * FROM transfers WHERE idempotency_key = ?",
                         (idempotency_key,)).fetchone()
        if old:
            if (old["from_id"], old["to_id"], old["amount"]) != (body.from_id, body.to_id, body.amount):
                raise HTTPException(409, "Key already used for a different transfer")
            return dict(old)

        found = db.execute("SELECT COUNT(*) FROM accounts WHERE id IN (?, ?)",
                           (body.from_id, body.to_id)).fetchone()[0]
        if found != 2:
            raise HTTPException(404, "Account not found")

        #by checking the balance inside the UPDATE, this makes the check and debit one step
        debit = db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ? AND balance >= ?",
                           (body.amount, body.from_id, body.amount))
        if debit.rowcount == 0:
            raise HTTPException(422, "Insufficient funds")
        db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?",
                   (body.amount, body.to_id))

        #records the transfer and both sides of it
        cur = db.execute(
            "INSERT INTO transfers (idempotency_key, from_id, to_id, amount) VALUES (?, ?, ?, ?)",
            (idempotency_key, body.from_id, body.to_id, body.amount))
        db.executemany("INSERT INTO entries (transfer_id, account_id, amount) VALUES (?, ?, ?)",
                       [(cur.lastrowid, body.from_id, -body.amount),
                        (cur.lastrowid, body.to_id, body.amount)])
        return {"id": cur.lastrowid, "idempotency_key": idempotency_key, **body.model_dump()}