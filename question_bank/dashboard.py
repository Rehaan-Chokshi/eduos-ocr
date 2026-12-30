"""Python 3.12 • pip install streamlit==1.45.1
From question_bank: python -m streamlit run dashboard.py --server.address localhost
Imports the CLI export once. Use this dashboard for subsequent decisions.
"""
import json
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
from bank import read, save, uid, norm, validate

st.set_page_config(page_title="EduOS • Review", layout="wide")
base = Path(__file__).resolve().parent
out = base / "run/dashboard"
out.mkdir(parents=True, exist_ok=True)
file = out / "candidates.json"
source = base / "run/reviewed_103/candidates.json"
if not file.exists() and not source.exists():
    st.error("Run PYTHONPATH=. python audit103/review103.py from question_bank first.")
    st.stop()

@st.cache_resource
def lock():
    return threading.Lock()

def persist(rows):
    approved = [x for x in rows if x["validation_status"] == "approved"]
    save(file, rows)
    save(out / "validated_question_bank.json", approved)
    save(out / "summary.json", {k: dict(Counter(str(x[k]) for x in rows))
          for k in ("validation_status","medium","subject","chapter","question_type","difficulty","marks")})

with lock():
    rows = read(file if file.exists() else source)
    if not rows or len(set(x["question_id"] for x in rows)) != len(rows):
        st.error("Empty input or repeated question IDs. Check the input file.")
        st.stop()
    if not file.exists():
        persist(rows)
version = uid(rows)
languages = {"eng":"English","hin":"Hindi","guj":"Gujarati"}
states = ["pending","approved","rejected"]
counts = Counter(x["validation_status"] for x in rows)
st.markdown("""<style>
.block-container{padding-top:3rem;max-width:1550px}
[data-testid=stMetric]{border:1px solid #8695ab44;border-radius:14px;padding:10px 18px}
[data-testid=stMetricValue]{font-weight:650}
[data-testid=stSidebar]{border-right:1px solid #8298ac44}
div[data-testid=stForm]{border-radius:16px}
button[kind=primaryFormSubmit]{background:#096b60;border-color:#096b60}
</style>""",unsafe_allow_html=True)
st.caption("EDUOS   /   QUESTION BANK                                     •   LOCAL REVIEW")
st.title("Question review")
for col,k in zip(st.columns(4),["total"]+states):
    col.metric(k.capitalize(), len(rows) if k=="total" else counts[k])
done = len(rows)-counts["pending"]
st.progress(done/len(rows),text=f"{done} of {len(rows)} reviewed")
if "notice" in st.session_state:
    st.success(st.session_state.pop("notice"))

with st.sidebar:
    st.header("EduOS")
    reviewer = st.text_input("Reviewer name")
    st.subheader("Review queue")
    status = st.selectbox("Status",states+["all"])
    search = st.text_input("Search questions",placeholder="Question or answer").strip().casefold()
    queue = [r for r in rows if status in ("all",r["validation_status"]) and
             search in (r["question"]+" "+r["answer"]).casefold()]
    for k,label in [("medium","Language"),("chapter","Chapter"),("subject","Subject"),
                    ("topic","Topic"),("difficulty","Difficulty"),("question_type","Type"),("marks","Marks")]:
        choice=st.selectbox(label,["All"]+sorted(set(r[k] for r in rows)),
                            format_func=lambda v:languages.get(v,str(v)))
        if choice!="All":
            queue=[r for r in queue if r[k]==choice]
    st.divider()
    st.caption("Exports include all chapters")
    for path,label in [("validated_question_bank.json","Approved bank"),("candidates.json","All drafts and decisions"),("summary.json","Summary")]:
        st.download_button(label,(out/path).read_bytes(),path,"application/json",use_container_width=True)

if not queue:
    st.info("No matching questions. Change the sidebar filters to continue.")
    st.stop()
def short(x):
    return f"#{x['audit_number']:03}   ·   {languages[x['medium']]}   ·   {x['question'][:84]}"
lookup={x["question_id"]:x for x in queue}
picked=st.selectbox(f"Queue · {len(queue)} questions",list(lookup),format_func=lambda k:short(lookup[k]))
x=lookup[picked]
ref=x["source_references"][0]
left,right=st.columns([1.1,1],gap="large")
with right:
    st.subheader("Source passage")
    st.caption(f"{ref['source_filename']}   •   PDF page {ref['page']}")
    with st.container(height=320):
        st.text(x["source_text"])
    st.caption("AUDIT NOTE")
    st.write(x.get("audit_note",""))
    if x.get("review_flags"):
        st.warning(" · ".join(x["review_flags"]))
    with st.expander("Earlier checks and review history"):
        st.json({k:x.get(k) for k in ("original_review_flags","previous_checks","review","history","source_references")})
with left:
    st.subheader(f"#{x['audit_number']:03} · {x['chapter']}")
    st.caption(f"{languages[x['medium']]}   /   {x['question_type']}   /   {x['validation_status'].upper()}")
    with st.form(uid(x)):
        y=dict(x)
        for k in ["question","answer","explanation","solution","evidence"]:
            y[k]=st.text_area(k.capitalize(),value=x[k],height=95).strip()
            if k=="question" and x["question_type"]=="mcq":
                y["options"]=[st.text_input(f"Option {i}",v).strip() for i,v in enumerate(x["options"],1)]
                st.caption("Answer must match one option exactly.")
        if x["question_type"]=="true_false":
            st.caption("Use true or false for the answer.")
        with st.expander("Classification and syllabus",expanded=True):
            l,r=st.columns(2)
            y["board"]=l.text_input("Board",x["board"]).strip()
            y["standard"]=r.number_input("Standard",9,12,x["standard"])
            y["subject"]=st.text_input("Subject",x["subject"]).strip()
            y["chapter"]=st.text_input("Chapter",x["chapter"]).strip()
            y["topic"]=st.text_input("Topic",x["topic"]).strip()
            levels=["easy","medium","hard"]
            y["difficulty"]=l.selectbox("Difficulty level",levels,levels.index(x["difficulty"]))
            y["marks"]=r.number_input("Question marks",1,10,x["marks"])
        note=st.text_input("Decision note",placeholder="Reason for decision or correction")
        confirmed=st.checkbox("I verified the PDF, syllabus, answer, language and uniqueness.")
        st.caption("Save edits before changing filters or questions. Saving a draft returns it to pending.")
        a,b,c=st.columns(3)
        draft=a.form_submit_button("Save draft",use_container_width=True)
        approve=b.form_submit_button("Approve",type="primary",use_container_width=True)
        reject=c.form_submit_button("Reject",use_container_width=True)
    if draft or approve or reject:
        errors=[]
        if not reviewer.strip(): errors.append("Enter your name in the sidebar.")
        if not draft and not note.strip(): errors.append("Add a decision note.")
        if approve:
            if not confirmed: errors.append("Confirm verification before approval.")
            if not all(y[k] for k in ("subject","chapter","topic","board")) or y["board"].casefold() in ("unknown","unverified","n/a") or "provisional" in y["board"].casefold():
                errors.append("Confirm board and syllabus metadata.")
            errors.extend(validate(y,dict(text=x["source_text"],medium=x["medium"])))
            if any(z["question_id"]!=picked and z["medium"]==y["medium"] and z["validation_status"]=="approved"
                   and norm(z["question"])==norm(y["question"]) for z in rows):
                errors.append("An identical question is already approved.")
        if errors:
            st.error(" • ".join(errors))
        else:
            y["validation_status"]="approved" if approve else "rejected" if reject else "pending"
            changes={k:x[k] for k in x if y[k]!=x[k]}
            event=dict(reviewer=reviewer.strip(),status=y["validation_status"],note=note.strip(),
                       at=datetime.now(timezone.utc).isoformat(),previous_values=changes,
                       verified=bool(approve and confirmed))
            y["history"]=x.get("history",[])+[event]
            y["review"]={k:v for k,v in event.items() if k!="previous_values"}
            with lock():
                if uid(read(file))!=version:
                    st.error("Another session saved changes. Reload before saving.")
                    st.stop()
                rows[rows.index(x)]=y
                persist(rows)
            st.session_state.notice=f"Saved #{x['audit_number']} · {y['validation_status']}"
            st.rerun()
