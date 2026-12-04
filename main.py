"""
main.py — Core API Entrypoint

Home & General:
GET     /                            — Hello World
GET     /terms                       — Terms & Conditions page (HTML)
GET     /privacy                     — Privacy Policy page (HTML)

Question Operations (Admin only):
GET     /get_question                — Get single question by ID
GET     /get_questions               — Get multiple questions (range)
POST    /add_question                — Add a single question
POST    /add_questions               — Bulk add questions
PATCH   /update_question             — Partial update a question
PATCH   /update_questions            — Bulk update questions
DELETE  /delete_question             — Delete a question
DELETE  /delete_questions            — Bulk delete questions
DELETE  /delete_a_question_from_test — Delete a question from a test
DELETE  /delete_questions_from_test  — Bulk delete questions from a test

Test & Attempt Operations:
GET     /test/{test_no}              — Serve test page (HTML)
GET     /test/{test_no}/attempt      — Serve pre-test attempt page (HTML)
GET     /test/{test_no}/result       — Serve test result page (HTML)
GET     /test/{test_no}/questions    — Get test questions (API)
POST    /test/{test_no}/submit       — Submit answers & save score (API)
GET     /test/{test_no}/result-data  — Get test questions + attempt submission details (API)
PATCH   /update_test_detail          — Admin endpoint to update question's test details
DELETE  /clear_test_response         — Clear test attempt for a user

General & Panels:
GET     /dashboard                   — User Dashboard panel (HTML)
GET     /get_dashboard_data          — Get User Dashboard Data (API)
GET     /login                       — Serve login page (HTML)
GET     /user/{user_id}              — Get user details (API)

Admin Operations:
GET     /admin/login                 — Serve Admin Login page (HTML)
GET     /admin                       — Serve Admin Dashboard page (HTML)
GET     /get_all_users               — Get all users
DELETE  /delete_user                 — Delete user
PATCH   /update_is_paid_info         — Update user paid info
GET     /get_user_attempts           — Get user test attempts
"""
import os
import time
import threading
import asyncio
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse, FileResponse
from fastapi.concurrency import run_in_threadpool
from contextlib import asynccontextmanager
from typing import Any
from pydantic import BaseModel, Field
from database import (
    make_db,

    get_a_question, get_questions, get_a_question_from_test, insert_a_question,
    insert_questions, update_a_question, update_questions, delete_a_question,
    delete_questions, delete_a_question_from_test, delete_questions_from_test,

    get_valid_test_no, get_test, get_ans_list, get_list_of_attempted_tests,
    get_attempted_test_info, save_update_test_attempt, clear_test_response,
    
    get_all_users, get_user_by_id, get_user_by_google_id, user_is_paid,
    update_user_is_paid, check_subscription_validity, delete_expired_subscriptions,
    delete_user,

    clear_outdated_refresh_token,

    get_admin_by_id,

    create_payment_order, get_payment_order, mark_payment_order_paid, get_all_payment_orders
)
from payment import create_order as rzp_create_order, verify_signature, verify_webhook_signature, RZP_API_KEY
from rate_limiter import setup_rate_limiter, limiter
from auth import router as auth_router, require_role
from r2_storage import backup_db, restore_db, IS_PROD
from db_state import db_state

from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

# ===========================================================================================
# Lifespan
# ===========================================================================================

def _run_daily_expiry():
    while True:
        try:
            count = delete_expired_subscriptions()
            print(f"🗑️  {count} subscriptions expired")
        except Exception as e:
            print(f"🗑️  Failed: {e}")
        time.sleep(86400)

def _run_daily_token_cleanup():
    while True:
        try:
            clear_outdated_refresh_token()
            print("🗑️  Expired refresh tokens cleared")
        except Exception as e:
            print(f"🗑️  Token cleanup failed: {e}")
        time.sleep(86400)

async def periodic_backup_loop():
    while True:
        await asyncio.sleep(600)
        if db_state.is_dirty():
            try:
                backup_db()
                db_state.clear_dirty()
            except Exception as e:
                print(f"Backup failed, will retry next cycle: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    restore_db()

    make_db()
    t = threading.Thread(target=_run_daily_expiry, daemon=True)
    t.start()

    t2 = threading.Thread(target=_run_daily_token_cleanup, daemon=True)
    t2.start()

    backup_task = None
    if IS_PROD:
        backup_task = asyncio.create_task(periodic_backup_loop())

    yield

    if IS_PROD and db_state.is_dirty():
        backup_db()
    if backup_task:
        backup_task.cancel()

def static_v(path: str) -> str:
    full_path = os.path.join("static", path)
    if os.path.exists(full_path):
        return str(int(os.path.getmtime(full_path)))
    return "1"

app = FastAPI(lifespan = lifespan)
setup_rate_limiter(app)
app.include_router(auth_router, tags=["auth"])

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

templates.env.globals["static_v"] = static_v

# ===========================================================================================
# Home
# ===========================================================================================

@app.get("/")
def read_root(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.get("/terms")
def terms_page(request: Request):
    return templates.TemplateResponse(request=request, name="terms.html")

@app.get("/privacy")
def privacy_page(request: Request):
    return templates.TemplateResponse(request=request, name="privacy.html")

# ===========================================================================================
# UTILITY ROUTES
# ===========================================================================================

@app.api_route("/ping", methods=["GET", "HEAD"])
def ping():
    return {"status": "ok"}

@app.get("/google67ff8e4e4bb9c2ef.html")
def verify():
    return FileResponse("Public_HTML/google67ff8e4e4bb9c2ef.html")

# ===========================================================================================
# Pydentic Model
# ===========================================================================================

class Question(BaseModel):
    id : int | None = None
    question : str
    option_A : str
    option_B : str
    option_C : str
    option_D : str
    answer : str
    explanation : str | None = None
    chapter : int | None = None
    test_no : int | None = None
    question_no_in_test : int | None = None

class QuestionPut(BaseModel):
    id : int
    question : str
    option_A : str
    option_B : str
    option_C : str
    option_D : str
    answer : str
    explanation : str | None = None
    chapter : int | None = None
    test_no : int | None = None
    question_no_in_test : int | None = None

class QuestionPatch(BaseModel):
    id : int
    question : str | None = None
    option_A : str | None = None
    option_B : str | None = None
    option_C : str | None = None
    option_D : str | None = None
    answer : str | None = None
    explanation : str | None = None
    chapter : int | None = None
    test_no : int | None = None
    question_no_in_test : int | None = None

class TestDetails(BaseModel):
    id : int
    test_no : int | None = None
    question_no_in_test : int | None = None

class VerifyPayment(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str

# ===========================================================================================
# Question operations
# ===========================================================================================

@app.get("/get_question")
def api_get_question(request:Request, response: Response, id: int) -> dict[str, Any] | None:
    payload = require_role(request, ["admin"], response=response)
    if not get_a_question(id):
        return {"message": "Question not found"}
    return get_a_question(id)

@app.get("/get_questions")
def api_get_questions(request:Request, response: Response, start_id: int = 1, end_id: int | None = None, chapter: int | None = None, test_no: int | None = None) -> list[dict[str, Any]]:
    payload = require_role(request, ["admin"], response=response)
    return get_questions(start_id, end_id, chapter, test_no)

@app.post("/add_question")
def api_add_question(request:Request, response: Response, question: Question) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    insert_a_question(question.question, question.option_A, question.option_B, question.option_C, question.option_D, question.answer, question.explanation, question.chapter, question.test_no, question.question_no_in_test)
    return {"message": "Question added successfully"}

@app.post("/add_questions")
def api_add_questions(request:Request, response: Response, questions: list[Question]) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    rows = []
    for question in questions:
        rows.append((question.question, question.option_A, question.option_B, question.option_C, question.option_D, question.answer, question.explanation, question.chapter, question.test_no or None, question.question_no_in_test or None))
    insert_questions(rows)
    return {"message": f"{len(rows)} Questions added successfully"}

@app.patch("/update_question")
def api_update_question(request:Request, response: Response, question: QuestionPatch) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    data = question.model_dump(exclude={"id"}, exclude_none=True)
    if not data:
        return {"message": "No fields to update"}
    update_a_question(question.id, data)
    return {"message": "Question updated successfully"}

@app.patch("/update_questions")
def api_update_questions(request:Request, response: Response, questions: list[QuestionPatch]) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    rows = [q.model_dump(exclude_none=True) for q in questions]
    update_questions(rows)
    return {"message": "Questions updated successfully"}

@app.delete("/delete_question")
def api_delete_question(request:Request, response: Response, id: int) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    if not get_a_question(id):
        return {"message": "Question not found"}
    delete_a_question(id)
    return {"message": "Question deleted successfully"}

@app.delete("/delete_questions")
def api_delete_questions(request:Request, response: Response, ids: list[int]) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    questions = [id for id in ids if get_a_question(id) is not None]
    if not questions:
        return {"message": "No Questions Found"}
    delete_questions(questions)
    return {"message": f"{len(questions)} Questions deleted successfully"}

@app.delete("/delete_a_question_from_test")
def api_delete_a_question_from_test(request:Request, response: Response, test_no: int, question_no_in_test: int) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    if not get_test(test_no):
        return {"message": "Test not found"}
    if not get_a_question_from_test(test_no, question_no_in_test):
        return {"message": "Question not found"}
    delete_a_question_from_test(test_no, question_no_in_test)
    return {"message": "Question deleted successfully"}

@app.delete("/delete_questions_from_test")
def api_delete_questions_from_test(request:Request, response: Response, test_no: int, question_no_in_test: list[int]) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    if not get_test(test_no):
        return {"message": "Test not found"}
    questions = [q for q in question_no_in_test if get_a_question_from_test(test_no, q) is not None]
    if not questions:
        return {"message": "No Questions Found"}
    delete_questions_from_test(test_no, questions)
    return {"message": f"{len(questions)} Questions deleted successfully"}

@app.patch("/update_test_detail")
def api_update_test_detail(request:Request, response: Response, test_detail: TestDetails) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    data = test_detail.model_dump(exclude={"id"}, exclude_none=True)
    if not data:
        return {"message": "No fields to update"}
    update_a_question(test_detail.id, data)
    return {"message": "Test detail updated successfully"}

# ===========================================================================================
# Test-details operations
# ===========================================================================================

@app.get("/test/{test_no}/questions")
def get_test_details(request: Request, response: Response, test_no: int) -> Any:
    payload = require_role(request, ["user", "admin"], response=response)
    test_details = get_test(test_no)
    if not test_details:
        raise HTTPException(status_code=404, detail="Test not found")

    if payload["role"] == "user":
        if not user_is_paid(payload["user_id"]):
            raise HTTPException(status_code=402, detail="Subscription required")

        for question in test_details:
            question.pop("answer", None)
            question.pop("explanation", None)

    return {"test_details": test_details}

@app.post("/test/{test_no}/submit")
def submit_test(request: Request, response: Response, test_no: int, answers: list[str | None]) -> Any:
    payload = require_role(request, ["user"], response=response)

    if not user_is_paid(payload["user_id"]):
        raise HTTPException(status_code=402, detail="Subscription required")

    test_details = get_test(test_no)
    if not test_details:
        raise HTTPException(status_code=404, detail="Test not found")

    if len(answers) != len(test_details):
        raise HTTPException(status_code=400, detail="Answer count doesn't match question count")

    score = 0.0
    for question, submitted in zip(test_details, answers):
        if not submitted:
            continue
        elif submitted == question["answer"]:
            score += 1
        else:
            score -= 0.25

    save_update_test_attempt(payload["user_id"], test_no, score, answers)
    return {"total": score}

@app.get("/test/{test_no}/result-data")
def get_test_result(request: Request, response: Response, test_no: int) -> Any:
    payload = require_role(request, ["user", "admin"], response=response)

    attempt = get_attempted_test_info(payload.get("user_id"), test_no) if payload["role"] == "user" else None
    if payload["role"] == "user" and not attempt:
        raise HTTPException(status_code=403, detail="Test not yet submitted")

    test_details = get_test(test_no)
    if not test_details:
        raise HTTPException(status_code=404, detail="Test not found")

    return {
        "test_details": test_details,
        "attempt": attempt
    }

@app.get("/test/{test_no}")
def test_entry_page(request: Request, response: Response, test_no: int):
    payload = require_role(request, ["user"], response=response)
    if not user_is_paid(payload["user_id"]):
        raise HTTPException(status_code=402, detail="Subscription required")
    if not get_test(test_no):
        raise HTTPException(status_code=404, detail="Test not found")
    return templates.TemplateResponse(request=request, name="test_entry.html", context={"test_no": test_no})

@app.get("/test/{test_no}/attempt")
def test_attempt_page(request: Request, response: Response, test_no: int):
    payload = require_role(request, ["user"], response=response)
    if not user_is_paid(payload["user_id"]):
        raise HTTPException(status_code=402, detail="Subscription required")
    return templates.TemplateResponse(request=request, name="test_attempt.html", context={"test_no": test_no})

@app.get("/test/{test_no}/result")
def test_result_page(request: Request, response: Response, test_no: int):
    payload = require_role(request, ["user", "admin"], response=response)
    return templates.TemplateResponse(request=request, name="test_result.html", context={"test_no": test_no})

# ===========================================================================================
# Endpoints
# ===========================================================================================

@app.get("/get_dashboard_data")
def api_get_dashboard_data(request: Request, response: Response) -> Any:
    payload = require_role(request, ["user"], response=response)
    user = get_user_by_id(payload["user_id"])
    valid_tests = get_valid_test_no()
    attempted_test_nos = get_list_of_attempted_tests(payload["user_id"]) or []

    tests = []
    for test_no in valid_tests:
        if test_no in attempted_test_nos:
            info = get_attempted_test_info(payload["user_id"], test_no)
            tests.append({"test_no": test_no, "attempted": True, "score": info["score"] if info else None})
        else:
            tests.append({"test_no": test_no, "attempted": False, "score": None})

    return {
        "user": {
            "name": user["name"],
            "email": user["email"],
            "is_paid": bool(user["is_paid"]),
            "subscription_end_date": user["subscription_end_date"],
        },
        "tests": tests,
    }

@app.delete("/clear_test_response")
def api_clear_test_response(request: Request, response: Response, test_no: int) -> dict[str, str]:
    payload = require_role(request, ["user"], response=response)
    clear_test_response(payload["user_id"], test_no)
    return {"message": "Response cleared successfully"}

@app.get("/dashboard")
def api_dashboard(request: Request, response: Response):
    try:
        payload = require_role(request, ["user"], response=response)
        resp = templates.TemplateResponse(request=request, name="dashboard.html")
        resp.headers["Cache-Control"] = "no-store"
        return resp
    except HTTPException:
        resp = RedirectResponse(url="/login")
        resp.headers["Cache-Control"] = "no-store"
        return resp

@app.get("/login")
def api_login(request: Request):
    try:
        response = RedirectResponse(url="/dashboard")
        require_role(request, ["user"], response=response)
        return response
    except HTTPException:
        return templates.TemplateResponse(request=request, name="login.html")

@app.get("/user/{user_id}")
def api_user_details(request: Request, response: Response, user_id: int) -> dict[str, Any] | None:
    payload = require_role(request, ["user", "admin"], response=response)
    if payload["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="You are not authorized to view this user")
    return get_user_by_id(user_id)

# ===========================================================================================
# Admin routes
# ===========================================================================================

@app.get("/admin/login")
def admin_login_page(request: Request):
    try:
        response = RedirectResponse(url="/admin")
        require_role(request, ["admin"], response=response)
        return response
    except HTTPException:
        return templates.TemplateResponse(request=request, name="admin_login.html")

@app.get("/admin")
def api_admin_panel(request: Request, response: Response):
    try:
        payload = require_role(request, ["admin"], response=response)
        admin = get_admin_by_id(payload["admin_id"])
        resp = templates.TemplateResponse(
            request=request,
            name="admin_panel.html",
            context={"admin_name": admin["name"] if admin else "Admin"}
        )
        resp.headers["Cache-Control"] = "no-store"
        return resp
    except HTTPException:
        resp = RedirectResponse(url="/admin/login")
        resp.headers["Cache-Control"] = "no-store"
        return resp

@app.get("/get_all_users")
def api_get_all_users(request: Request, response: Response) -> Any:
    payload = require_role(request, ["admin"], response=response)
    return {"users": get_all_users()}

@app.delete("/delete_user")
def api_delete_user(request: Request, response: Response, user_id: int) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    if not get_user_by_id(user_id):
        return {"message": "User not found"}
    delete_user(user_id)
    return {"message": "User deleted successfully"}

@app.patch("/update_is_paid_info")
def api_update_is_paid_info(request: Request, response: Response, user_id: int, is_paid: bool) -> dict[str, str]:
    payload = require_role(request, ["admin"], response=response)
    if not get_user_by_id(user_id):
        return {"message": "User not found"}
    update_user_is_paid(user_id, is_paid)
    return {"message": "User is_paid info updated successfully"}

@app.get("/get_user_attempts")
def api_get_user_attempts(request: Request, response: Response, user_id: int) -> dict[str, Any]:
    payload = require_role(request, ["admin"], response=response)
    return {"attempted_tests": get_list_of_attempted_tests(user_id) or []}

# ===========================================================================================
# Payment operations
# ===========================================================================================

@app.post("/create-order")
def api_create_order(request: Request, response: Response) -> dict[str, Any]:
    payload = require_role(request, ["user"], response=response)

    order = rzp_create_order(payload["user_id"])
    create_payment_order(payload["user_id"], order["id"], order["amount"])

    return {
        "order_id": order["id"],
        "amount": order["amount"],
        "currency": order["currency"],
        "key_id": RZP_API_KEY,
    }

def mark_order_paid_and_activate(order_id: str, payment_id: str) -> bool:
    """True agar is call ne order paid kiya, False agar pehle se paid tha."""
    with get_conn() as conn:                     # ek transaction: dono ya koi nahi
        cur = conn.execute(
            "UPDATE payment_orders SET status='paid', payment_id=? "
            "WHERE razorpay_order_id=? AND status!='paid'",
            (payment_id, order_id),
        )
        if cur.rowcount == 0:
            return False
        conn.execute(
            "UPDATE users SET is_paid=1 WHERE id="
            "(SELECT user_id FROM payment_orders WHERE razorpay_order_id=?)",
            (order_id,),
        )
        return True

@app.post("/verify-payment")
def api_verify_payment(request: Request, response: Response, body: VerifyPayment) -> dict[str, str]:
    payload = require_role(request, ["user"], response=response)

    order = get_payment_order(body.razorpay_order_id)
    if not order or order["user_id"] != payload["user_id"]:
        raise HTTPException(status_code=400, detail="Invalid order")

    # Idempotency: if this order was already marked paid (e.g. webhook beat us
    # to it, or this route got called twice), don't re-verify or re-activate.
    if order["status"] == "paid":
        return {"status": "already_paid"}

    if not verify_signature(body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature):
        raise HTTPException(status_code=400, detail="Signature verification failed")

    mark_order_paid_and_activate(body.razorpay_order_id, body.razorpay_payment_id)
    
    return {"status": "ok"}

@app.post("/payment/webhook")
async def api_payment_webhook(request: Request) -> dict[str, str]:
    raw_body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature", "")

    if not verify_webhook_signature(raw_body, signature):
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    event = await request.json()
    event_type = event.get("event")

    if event_type == "payment.captured":
        payment_entity = event["payload"]["payment"]["entity"]
        order_id = payment_entity["order_id"]
        payment_id = payment_entity["id"]

        await run_in_threadpool(mark_order_paid_and_activate, order_id, payment_id)

    return {"status": "ok"}

@app.get("/get_all_payment_orders")
def api_get_all_payment_orders(request: Request, response: Response) -> dict[str, Any]:
    payload = require_role(request, ["admin"], response=response)
    return {"payment_orders": get_all_payment_orders()}