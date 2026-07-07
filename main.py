from fastapi import FastAPI
from pydantic import BaseModel, Field
from database import (
    get_test, get_ans_list, insert_a_question, make_db, insert_test_details,
    update_a_question, update_questions, delete_a_question, delete_questions,
    delete_a_question_from_test, delete_questions_from_test
)

app = FastAPI()

class Question(BaseModel):
    id : int | None = Field(default = None)
    question : str
    option_a : str
    option_b : str
    option_c : str
    option_d : str
    answer : str
    explanation : str | None = Field(default = None)
    chapter : int | None = Field(default = None)
    test_no : int | None = Field(default = None)
    question_no_in_test : int | None = Field(default = None)

class Test(BaseModel):
    test_id : int
    test_name : str
    questions : list[Question]

@app.post("/add_question")
def api_add_question(question: Question):
    insert_a_question(question.question, question.option_a, question.option_b, question.option_c, question.option_d, question.answer, question.explanation, question.chapter, question.test_no, question.question_no_in_test)
    return {"message": "Question added successfully"}

@app.post("/add_questions")
def api_add_questions(questions: list[Question]):
    rows = []
    for question in questions:
        rows.append((question.question, question.option_a, question.option_b, question.option_c, question.option_d, question.answer, question.explanation, question.chapter))
    insert_questions(rows)
    return {"message": "Questions added successfully"}

@app.put("/update_question")
def api_update_question(question: Question):
    update_a_question(
        question.id, question.question, question.option_a, question.option_b, 
        question.option_c, question.option_d, question.answer, question.explanation, 
        question.chapter, question.test_no, question.question_no_in_test
    )
    return {"message": "Question updated successfully"}

@app.put("/update_questions")
def api_update_questions(questions: list[Question]):
    rows = []
    for question in questions:
        rows.append((
            question.question, question.option_a, question.option_b, question.option_c,
            question.option_d, question.answer, question.explanation, question.chapter,
            question.test_no, question.question_no_in_test, question.id
        ))
    update_questions(rows)
    return {"message": "Questions updated successfully"}

@app.delete("/delete_question")
def api_delete_question(id: int):
    delete_a_question(id)
    return {"message": "Question deleted successfully"}

@app.delete("/delete_questions")
def api_delete_questions(ids: list[int]):
    delete_questions(ids)
    return {"message": "Questions deleted successfully"}

@app.delete("/delete_a_question_from_test")
def api_delete_a_question_from_test(test_no: int, question_no_in_test: int):
    delete_a_question_from_test(test_no, question_no_in_test)
    return {"message": "Question deleted successfully"}

@app.delete("/delete_questions_from_test")
def api_delete_questions_from_test(test_no: int, question_no_in_test: list[int]):
    delete_questions_from_test(test_no, question_no_in_test)
    return {"message": "Questions deleted successfully"}

@app.post("/add_test")
def api_add_test(test: Test):
    return {"message": "Test added successfully"}

@app.post("/add_test_details")
def api_add_test_details(test_no: int, question_no_in_test: int, id: int):
    try:
        insert_test_details(test_no, question_no_in_test, id)
        return {"message": "Test details added successfully"}
    except Exception as e:
        return {"message": "Slot Already Filled"}




@app.get("/")
def read_root():
    return {"message": "Hello World"}

@app.get("/get_test")
def api_get_test(test_no: int):
    return get_test(test_no)

@app.get("/check_test")
def api_check_test(test: Test):
    return {"message": "Hello World"}