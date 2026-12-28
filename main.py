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