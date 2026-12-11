import os, time, json, secrets, hashlib
from threading import Lock
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
import httpx

app = FastAPI(title="InterviewReady AI")
url=os.getenv("DATABASE_URL","sqlite:///./learning.db")
if url.startswith("postgres://"):url=url.replace("postgres://","postgresql+psycopg://",1)
if url.startswith("postgresql://"):url=url.replace("postgresql://","postgresql+psycopg://",1)
db=create_engine(url,pool_pre_ping=True,connect_args={"check_same_thread":False} if url.startswith("sqlite") else {})
with db.begin() as c:
    c.execute(text("CREATE TABLE IF NOT EXISTS users(id VARCHAR(100) PRIMARY KEY, password TEXT NOT NULL)"))
    c.execute(text("CREATE TABLE IF NOT EXISTS sessions(token VARCHAR(64) PRIMARY KEY, uid VARCHAR(100), expires BIGINT)"))
    c.execute(text("CREATE TABLE IF NOT EXISTS progress(uid VARCHAR(100) PRIMARY KEY, payload TEXT NOT NULL)"))
    c.execute(text("CREATE TABLE IF NOT EXISTS attempts(id VARCHAR(48) PRIMARY KEY, uid VARCHAR(100), kind TEXT, topic TEXT, started BIGINT, deadline BIGINT, status TEXT, events TEXT, answers TEXT, feedback TEXT)"))
keys={}; mutex=Lock()
TOPICS={"Python Fundamentals":["Variables and naming","Numbers and operators","Strings and slicing","Lists and tuples","Sets and dictionaries","Conditions and loops","Comprehensions","Functions and scope","Arguments args and kwargs","Mutable vs immutable","Shallow and deep copy","Exception handling","File handling and context managers","Modules and packages","Virtual environments and pip"],"Advanced Python":["OOP and inheritance","Polymorphism and abstraction","Dunder methods","Iterators and generators","Decorators and closures","Context managers","Garbage collection and references","GIL and threading","Multiprocessing","Asyncio and event loop","Type hints and dataclasses","Logging and debugging","Unit testing and pytest","Performance profiling","Memory optimization"],"DSA Basics":["Time and space complexity","Arrays and strings","Hash maps and sets","Two pointers","Sliding window","Prefix sums","Recursion and backtracking","Stacks and queues","Linked lists","Binary search","Sorting stability and trade-offs","Bit manipulation"],"Sorting & Searching":["Bubble sort","Selection sort","Insertion sort","Merge sort","Quick sort","Heap sort","Counting sort","Linear search","Binary search edge cases","Search in rotated array","Find second largest distinct","First non-repeating character","Remove duplicates preserving order"],"Advanced DSA":["Binary trees and traversals","Binary search trees","Heaps and priority queues","Tries","Graph BFS and DFS","Topological sort","Dijkstra shortest path","Union find","Greedy algorithms","Dynamic programming basics","Knapsack and subset sum","Longest common subsequence","Intervals and merging","Monotonic stack"],"SQL & Databases":["SQL filtering and ordering","Inner left right and full joins","Group by and having","Subqueries and CTEs","Window functions","Rank dense_rank row_number","Indexes and query plans","Transactions and ACID","Isolation levels","Locks and deadlocks","Normalization","PostgreSQL JSONB","SQLAlchemy ORM","Redis and caching","Schema design for chat apps"],"Backend & FastAPI":["REST and HTTP status codes","FastAPI routing","Pydantic validation","Dependency injection","Authentication and JWT","Cookies and session security","CORS and CSRF","SQLAlchemy sessions","Database migrations","Pagination and filtering","Async vs sync endpoints","Background jobs and Celery","RabbitMQ and Kafka","Idempotency and retries","API testing and OpenAPI"],"System Design":["Requirements gathering","Functional vs nonfunctional requirements","High-level and low-level design","Load balancing and horizontal scaling","Caching and CDNs","Databases and sharding","Replication and consistency","Message queues and event-driven systems","Rate limiting","Fault tolerance and circuit breakers","CAP theorem and trade-offs","WhatsApp chat system design","Netflix streaming system design","Instagram feed design","Uber ride matching design","URL shortener design","Notification system design","Monitoring platform design"],"Design Patterns":["SOLID principles","Singleton pattern","Factory pattern","Abstract Factory pattern","Builder pattern","Prototype pattern","Adapter pattern","Facade pattern","Proxy pattern","Decorator pattern","Observer pattern","Strategy pattern","Command pattern","Repository pattern","Dependency injection pattern"],"SDLC & DevOps":["SDLC phases","Agile Scrum and Kanban","User stories and acceptance criteria","Unit integration and E2E tests","Git branching and pull requests","CI/CD pipelines","Docker basics","Docker Compose","Kubernetes basics","Secrets and environment variables","Blue-green and rolling deployment","Rollback and incident response","Production debugging","Observability and SLOs"],"AWS & Monitoring":["IAM and least privilege","EC2 and auto scaling","S3 storage","VPC and networking","RDS database","Load balancers","Lambda functions","CloudWatch metrics","CloudWatch Logs and Logs Insights","CloudWatch alarms","CloudWatch dashboards","CloudTrail audit logs","AWS X-Ray tracing","SNS notifications"],"Azure & Monitoring":["Azure VMs and App Service","Azure Storage","Azure Functions","Virtual networks","Microsoft Entra ID and RBAC","Azure Monitor","Log Analytics workspaces","KQL query basics","Application Insights","Alerts and action groups","Azure dashboards and workbooks","Activity Log and Service Health"],"PySpark":["Spark driver and executors","RDD vs DataFrame","Lazy evaluation","select and withColumn","filter and drop","groupBy and aggregations","Joins and null handling","Window rank dense_rank row_number","partitionBy latest device status","Shuffle and partitioning","Broadcast joins","Skew handling","Caching and persistence","Explain execution plans","Parquet and Delta formats","Structured Streaming","PySpark ETL pipeline"],"Machine Learning":["ML workflow","Data cleaning and EDA","Train validation test splits","Cross validation","Linear regression","Ridge and Lasso regression","Logistic regression","Decision trees","Random forests","Feature engineering","Class imbalance","Confusion matrix","Precision recall and F1","ROC AUC and PR curves","KMeans clustering","PCA dimensionality reduction","Hyperparameter tuning","Model serialization with joblib"],"Deep Learning":["Neural network architecture","Weights biases and activations","Loss functions","Gradient descent","Backpropagation","PyTorch tensors","Training loops","CNN layers and pooling","Overfitting and regularization","Transfer learning","Transformers and attention"],"GenAI, LLM & RAG":["Tokens and context windows","Prompt engineering","LLM API calls","Structured JSON outputs","Embeddings and similarity","Chunking and overlap","Vector databases and FAISS","RAG retrieval pipeline","RAG evaluation and hallucinations","LangChain chains and tools","LangGraph states and routing","AI agent tool calling","Conversation memory","FastAPI RAG deployment","LLM latency and cost monitoring"],"Projects & Mock Interviews":["Resume project walkthrough","Python live coding round","DSA timed assessment","System design whiteboard","WhatsApp architecture interview","Netflix architecture interview","Infraon monitoring scenario","Groq based AI interview","Behavioral STAR questions","Debugging production incidents"]}
@app.get("/api/health")
def health():
    with db.connect() as c:c.execute(text("SELECT 1"))
    return {"status":"ok"}
def user(r):
    token=r.cookies.get("ir_session","")
    if not token:raise HTTPException(401,"Please sign in")
    with db.connect() as c:row=c.execute(text("SELECT uid FROM sessions WHERE token=:t AND expires>:n"),{"t":hashlib.sha256(token.encode()).hexdigest(),"n":int(time.time())}).first()
    if not row:raise HTTPException(401,"Session expired")
    return row[0]
class Credentials(BaseModel):
    username:str=Field(min_length=3,max_length=80)
    password:str=Field(min_length=8,max_length=200)
@app.post("/api/auth/{mode}")
def auth(mode:str,p:Credentials,response:Response):
    if mode not in ("login","register"):raise HTTPException(404)
    uid=p.username.strip().lower()
    with db.begin() as c:
        row=c.execute(text("SELECT password FROM users WHERE id=:u"),{"u":uid}).first()
        if mode=="register":
            if row:raise HTTPException(409,"Account exists")
            salt=secrets.token_hex(16); digest=hashlib.scrypt(p.password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
            c.execute(text("INSERT INTO users VALUES (:u,:p)"),{"u":uid,"p":salt+":"+digest})
        else:
            if not row:raise HTTPException(401,"Invalid credentials")
            salt,digest=row[0].split(":")
            attempt=hashlib.scrypt(p.password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
            if not secrets.compare_digest(digest,attempt):raise HTTPException(401,"Invalid credentials")
        token=secrets.token_urlsafe(32)
        c.execute(text("INSERT INTO sessions VALUES (:t,:u,:e)"),{"t":hashlib.sha256(token.encode()).hexdigest(),"u":uid,"e":int(time.time())+604800})
    response.set_cookie("ir_session",token,httponly=True,secure=os.getenv("COOKIE_SECURE")=="1",samesite="lax",max_age=604800)
    return {"user":uid}
@app.post("/api/logout")
def logout(r:Request,response:Response):
    uid=user(r);token=r.cookies.get("ir_session")
    with db.begin() as c:c.execute(text("DELETE FROM sessions WHERE token=:t"),{"t":hashlib.sha256(token.encode()).hexdigest()})
    with mutex:keys.pop(uid,None)
    response.delete_cookie("ir_session");return {"ok":True}
@app.get("/api/me")
def me(r:Request):return {"user":user(r)}
@app.get("/api/topics")
def topics(r:Request):user(r);return TOPICS
@app.get("/api/progress")
def progress(r:Request):
    uid=user(r)
    with db.connect() as c:row=c.execute(text("SELECT payload FROM progress WHERE uid=:u"),{"u":uid}).first()
    return json.loads(row[0]) if row else {"done":[],"assignments":[],"history":[]}
@app.put("/api/progress")
async def save(r:Request):
    uid=user(r);raw=await r.body()
    if len(raw)>300000:raise HTTPException(413)
    data=json.loads(raw)
    if not isinstance(data,dict):raise HTTPException(400)
    with db.begin() as c:
        c.execute(text("DELETE FROM progress WHERE uid=:u"),{"u":uid})
        c.execute(text("INSERT INTO progress VALUES (:u,:p)"),{"u":uid,"p":json.dumps(data)})
    return {"ok":True}
class Key(BaseModel):
    key:str=Field(min_length=8,max_length=512)
    model:str="openai/gpt-oss-20b"
async def groq(key,model,messages):
    async with httpx.AsyncClient(timeout=40) as client:
        try:res=await client.post("https://api.groq.com/openai/v1/chat/completions",headers={"Authorization":"Bearer "+key},json={"model":model,"messages":messages,"temperature":0.3})
        except httpx.HTTPError:raise HTTPException(502,"Groq is unreachable")
    if res.status_code!=200:raise HTTPException(502,"Groq: "+res.text[:350])
    return res.json()["choices"][0]["message"]["content"]
@app.get("/api/ai/status")
def ai_status(r:Request):
    uid=user(r)
    with mutex:cfg=keys.get(uid)
    return {"connected":bool(cfg),"model":cfg["model"] if cfg else None}
@app.post("/api/ai/connect")
async def connect(r:Request,p:Key):
    uid=user(r)
    await groq(p.key,p.model,[{"role":"user","content":"Reply OK"}])
    with mutex:keys[uid]={"key":p.key,"model":p.model}
    return {"connected":True,"model":p.model}
@app.delete("/api/ai/connect")
def disconnect(r:Request):
    uid=user(r)
    with mutex:keys.pop(uid,None)
    return {"connected":False}
class Query(BaseModel):
    topic:str=Field(max_length=200)
    answer:str=Field(max_length=20000,default="")
    question:str=Field(max_length=2000,default="")
    mode:str=Field(default="interview")
@app.post("/api/ai/coach")
async def coach(r:Request,p:Query):
    uid=user(r)
    with mutex:cfg=keys.get(uid)
    if not cfg:raise HTTPException(409,"Configure your Groq key in AI Settings")
    mode=p.mode.lower().strip()
    if mode in ("learn","explain","tutor","learning"):
        system=("You are a patient senior software architect teaching a junior Python developer. "
                "The following user message is a REQUEST FOR EXPLANATION, NOT an interview answer. "
                "Respond directly to the user's actual question. Explain from basics in simple language "
                "using a relatable example and short step-by-step sections. Use Markdown headings, bullets, "
                "and Python examples when appropriate. Explain any jargon. End with at most one quick check "
                "question only if useful. Never grade, score, criticize grammar, or describe the request as a submission.")
        prompt="Topic: "+p.topic+"\nLearner's question: "+(p.answer or "Explain this topic simply with an example.")
    elif mode in ("ask question","question","interview question"):
        system=("You are a senior software engineer conducting a supportive technical interview. "
                "Ask exactly ONE concise question at a time about the requested topic. Do not grade "
                "anything unless an actual answer to a previous question is provided. Use readable Markdown.")
        prompt="Topic: "+p.topic+"\nRequest: "+(p.answer or "Ask me a practical interview question.")
    elif mode in ("evaluate answer","evaluation","code review"):
        system=("You are a constructive senior interviewer evaluating a learner's ACTUAL answer. "
                "Never claim to have executed code or tests. Explain what is correct, what is missing, "
                "give actionable improvements and a clearer example answer. A score is optional and should "
                "only be given when there is a genuine answer to assess. Use clean Markdown formatting.")
        if not p.answer.strip():
            raise HTTPException(422,"Enter your answer before requesting an evaluation")
        prompt="Topic: "+p.topic+"\nInterview question: "+p.question+"\nLearner's answer/code: "+p.answer
    else:
        system=("You are a patient senior software architect and technical interviewer. "
                "Answer the user request appropriately. If it asks for teaching, explain without grading. "
                "If it asks an interview question, ask just one. Only evaluate actual submitted answers. "
                "Use clear Markdown.")
        prompt="Topic: "+p.topic+"\nMode: "+p.mode+"\nPrevious question/context: "+p.question+"\nUser input: "+p.answer
    reply=await groq(cfg["key"],cfg["model"],[{"role":"system","content":system},{"role":"user","content":prompt}])
    return {"reply":reply}
class Start(BaseModel):
    topic:str=Field(max_length=200)
    kind:str="interview"
    minutes:int=Field(default=30,ge=1,le=180)
@app.post("/api/assessments")
def start(r:Request,p:Start):
    uid=user(r);aid=secrets.token_hex(12);n=int(time.time())
    with db.begin() as c:c.execute(text("INSERT INTO attempts VALUES (:id,:u,:k,:t,:s,:d,'active','[]','[]','')"),{"id":aid,"u":uid,"k":p.kind,"t":p.topic,"s":n,"d":n+p.minutes*60})
    return {"id":aid,"deadline":n+p.minutes*60,"status":"active"}
def assessment(r,aid):
    uid=user(r)
    with db.connect() as c:row=c.execute(text("SELECT id,uid,kind,topic,started,deadline,status,events,answers,feedback FROM attempts WHERE id=:a AND uid=:u"),{"a":aid,"u":uid}).first()
    if not row:raise HTTPException(404)
    v=dict(zip(["id","uid","kind","topic","started","deadline","status","events","answers","feedback"],row))
    v["events"]=json.loads(v["events"]);v["answers"]=json.loads(v["answers"])
    if v["status"]=="active" and time.time()>v["deadline"]:
        with db.begin() as c:c.execute(text("UPDATE attempts SET status='expired' WHERE id=:a"),{"a":aid})
        v["status"]="expired"
    return v
@app.get("/api/assessments")
def history(r:Request):
    uid=user(r)
    with db.connect() as c:rows=c.execute(text("SELECT id,kind,topic,started,status FROM attempts WHERE uid=:u ORDER BY started DESC LIMIT 100"),{"u":uid}).all()
    return [{"id":a,"kind":b,"topic":c,"started":d,"status":e} for a,b,c,d,e in rows]
@app.get("/api/assessments/{aid}")
def detail(r:Request,aid:str):return assessment(r,aid)
class SaveAttempt(BaseModel):
    question:str=Field(max_length=2500,default="")
    answer:str=Field(max_length=20000,default="")
@app.post("/api/assessments/{aid}/answer")
def answer(r:Request,aid:str,p:SaveAttempt):
    v=assessment(r,aid)
    if v["status"]!="active":raise HTTPException(409,"Assessment ended")
    v["answers"].append(p.model_dump())
    with db.begin() as c:c.execute(text("UPDATE attempts SET answers=:a WHERE id=:id"),{"a":json.dumps(v["answers"]),"id":aid})
    return {"saved":True,"count":len(v["answers"])}
class Violation(BaseModel):
    reason:str=Field(max_length=100)
@app.post("/api/assessments/{aid}/violation")
def violation(r:Request,aid:str,p:Violation):
    v=assessment(r,aid)
    if v["status"]!="active":return {"status":v["status"],"violations":len(v["events"])}
    v["events"].append({"reason":p.reason,"at":int(time.time())})
    status="terminated" if len(v["events"])>=3 else "active"
    with db.begin() as c:c.execute(text("UPDATE attempts SET events=:e,status=:s WHERE id=:id"),{"e":json.dumps(v["events"]),"s":status,"id":aid})
    return {"status":status,"violations":len(v["events"])}
@app.post("/api/assessments/{aid}/finish")
def finish(r:Request,aid:str):
    v=assessment(r,aid)
    if v["status"]=="active":
        with db.begin() as c:c.execute(text("UPDATE attempts SET status='submitted' WHERE id=:id"),{"id":aid})
    return {"status":"submitted","answers":len(v["answers"])}
@app.get("/")
def homepage():return FileResponse("static/index.html")
app.mount("/static",StaticFiles(directory="static"),name="static")
