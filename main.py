from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI()

@app.get("/")
def read_root():
    return {"message": "Hello World"}

dic = {1:'a',2:'b', 3:'c', 4:'d', 5:'a', 6:'b', 7:'c', 8:'d', 9:'a', 10:'b', 11:'c', 12:'d', 13:'a', 14:'b', 15:'c', 16:'d'}

class Question(BaseModel):
    Question_no : int
    Answer : str | None = Field(default = None)

class Test(BaseModel):
    test_id : int
    test_name : str
    questions : list[Question]

@app.post("/check")
def check(test : Test):
    Total = 0
    for question in test.questions:
        if question.Answer == None:
            pass
        elif dic[question.Question_no] == question.Answer:
            Total += 1
        else:
            Total -= 0.25
    return Total