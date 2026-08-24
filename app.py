import os, sqlite3, json, uuid
from datetime import datetime, date
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory, render_template, session, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-production")
BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "mandal.db")
UPLOAD = os.path.join(BASE, "uploads")
os.makedirs(UPLOAD, exist_ok=True)

ROLES = ["President","Treasurer","Secretary","Committee Member","General Member"]
FINANCIAL_ROLES = {"President","Treasurer"}
MEMBER_ROLES = {"President","Treasurer"}

def now(): return datetime.now().isoformat(timespec="seconds")
def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con=db(); c=con.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password_hash TEXT NOT NULL,
      full_name TEXT, role TEXT NOT NULL, member_id INTEGER, active INTEGER DEFAULT 1,
      must_change_password INTEGER DEFAULT 0, created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS members(
      id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER NOT NULL, member_code TEXT, full_name TEXT NOT NULL,
      profile_photo TEXT, mobile TEXT, address TEXT, area TEXT, occupation TEXT, role TEXT DEFAULT 'General Member',
      status TEXT DEFAULT 'Active', notes TEXT, is_public INTEGER DEFAULT 0, archived INTEGER DEFAULT 0,
      created_by TEXT, created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS contributions(
      id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER NOT NULL, receipt_no TEXT UNIQUE, member_name TEXT NOT NULL,
      amount REAL NOT NULL, payment_status TEXT DEFAULT 'Paid', payment_date TEXT, payment_type TEXT,
      transaction_id TEXT, notes TEXT, voided INTEGER DEFAULT 0, created_by TEXT, created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS expenditures(
      id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER NOT NULL, expense_no TEXT UNIQUE, expense_date TEXT,
      category TEXT, description TEXT, amount REAL NOT NULL, vendor TEXT, paid_by TEXT, payment_type TEXT,
      bill_no TEXT, transaction_id TEXT, notes TEXT, bill_file TEXT, voided INTEGER DEFAULT 0,
      created_by TEXT, created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, name TEXT, event_date TEXT,
      start_time TEXT, end_time TEXT, location TEXT, description TEXT, responsible TEXT, category TEXT, status TEXT,
      image TEXT, notes TEXT, deleted INTEGER DEFAULT 0, created_by TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS polls(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, question TEXT, description TEXT,
      options TEXT, start_date TEXT, end_date TEXT, status TEXT, deleted INTEGER DEFAULT 0, created_by TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS votes(id INTEGER PRIMARY KEY AUTOINCREMENT, poll_id INTEGER, user_id INTEGER, option_index INTEGER,
      created_at TEXT, UNIQUE(poll_id,user_id));
    CREATE TABLE IF NOT EXISTS gallery(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, title TEXT, caption TEXT,
      category TEXT, file_path TEXT, media_type TEXT, deleted INTEGER DEFAULT 0, uploaded_by TEXT, uploaded_at TEXT);
    CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, title TEXT, description TEXT,
      achievement TEXT, important_event TEXT, media TEXT, deleted INTEGER DEFAULT 0, created_by TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, title TEXT, description TEXT,
      announce_date TEXT, priority TEXT, attachment TEXT, deleted INTEGER DEFAULT 0, created_by TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS meetings(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, meeting_date TEXT, meeting_time TEXT,
      location TEXT, participants TEXT, agenda TEXT, discussion TEXT, decisions TEXT, notes TEXT, attachments TEXT,
      created_by TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS suggestions(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, title TEXT, description TEXT,
      status TEXT DEFAULT 'New', created_by TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS budgets(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, category TEXT, budget_amount REAL);
    CREATE TABLE IF NOT EXISTS vendors(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, name TEXT, category TEXT, mobile TEXT, address TEXT, notes TEXT);
    CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, title TEXT, category TEXT, file_path TEXT, uploaded_by TEXT, uploaded_at TEXT);
    CREATE TABLE IF NOT EXISTS audit_logs(id INTEGER PRIMARY KEY AUTOINCREMENT, year INTEGER, user_name TEXT, role TEXT, action TEXT,
      record_type TEXT, record_id TEXT, previous_value TEXT, new_value TEXT, reason TEXT, created_at TEXT);
    """)
    defaults={
      "mandal_name":"Hare Krishna Rocks (H.K.Rocks), Kekhale","short_name":"H.K.Rocks",
      "festival_date":"2026-09-14","target":"0","logo":"","address":"Kekhale","contact":"","email":""
    }
    for k,v in defaults.items(): c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)",(k,v))
    if not c.execute("SELECT 1 FROM users WHERE username='president'").fetchone():
      c.execute("INSERT INTO users(username,password_hash,full_name,role) VALUES(?,?,?,?)",
        ("president",'pbkdf2:sha256:1000000$2721f3e8db20603f92e2bb6995a73cd8$e805e4a01970a9019bafc8e48dc95427e7a219fb77418245192bf322fed105b0',"Mandal President","President"))
    con.commit(); con.close()

def setting(k, default=""):
    con=db(); r=con.execute("SELECT value FROM settings WHERE key=?",(k,)).fetchone(); con.close()
    return r["value"] if r else default


@app.context_processor
def inject_mandal_settings():
    """Make Mandal settings available in every Jinja template."""
    return {
        "settings": {
            "logo": setting("logo") or "",
            "mandal_name": setting("mandal_name") or "H.K.Rocks",
            "short_name": setting("short_name") or "H.K.Rocks",
            "festival_date": setting("festival_date") or "",
            "address": setting("address") or "",
            "contact": setting("contact") or "",
            "email": setting("email") or ""
        }
    }

def current_user():
    return session.get("user")

def audit(action, typ, rid="", previous=None, new=None, reason="", year=None):
    u=current_user() or {"full_name":"System","role":"System"}
    con=db(); con.execute("""INSERT INTO audit_logs(year,user_name,role,action,record_type,record_id,previous_value,new_value,reason,created_at)
      VALUES(?,?,?,?,?,?,?,?,?,?)""",(year or selected_year(),u.get("full_name"),u.get("role"),action,typ,str(rid),
      json.dumps(previous,default=str) if previous is not None else None,json.dumps(new,default=str) if new is not None else None,reason,now()))
    con.commit(); con.close()

def selected_year():
    try: return int(request.values.get("year") or session.get("year") or datetime.now().year)
    except: return datetime.now().year

def login_required(fn):
    @wraps(fn)
    def w(*a,**kw):
        if not current_user(): return redirect(url_for("login"))
        return fn(*a,**kw)
    return w

def api_login(fn):
    @wraps(fn)
    def w(*a,**kw):
        if not current_user(): return jsonify(error="Authentication required"),401
        return fn(*a,**kw)
    return w

def require_roles(*roles):
    def deco(fn):
      @wraps(fn)
      def w(*a,**kw):
        u=current_user()
        if not u or u.get("role") not in roles:
          msg="Only the President or Treasurer can modify official financial records." if set(roles)==FINANCIAL_ROLES else "Only the President or Treasurer can modify Member Directory records."
          return jsonify(error="Access Restricted",message=msg),403
        return fn(*a,**kw)
      return w
    return deco

def rowdicts(rows): return [dict(x) for x in rows]

def upload_file(field):
    f=request.files.get(field)
    if not f or not f.filename: return None
    name=f"{uuid.uuid4().hex}_{secure_filename(f.filename)}"
    f.save(os.path.join(UPLOAD,name)); return name

@app.route("/")
def home():
    y=selected_year(); con=db()
    members=rowdicts(con.execute("SELECT * FROM members WHERE year=? AND archived=0 AND is_public=1",(y,)).fetchall())
    events=rowdicts(con.execute("SELECT * FROM events WHERE year=? AND deleted=0 ORDER BY event_date LIMIT 6",(y,)).fetchall())
    gallery=rowdicts(con.execute("SELECT * FROM gallery WHERE year=? AND deleted=0 ORDER BY id DESC LIMIT 8",(y,)).fetchall())
    history=rowdicts(con.execute("SELECT * FROM history WHERE deleted=0 ORDER BY year DESC LIMIT 6").fetchall())
    announcements=rowdicts(con.execute("SELECT * FROM announcements WHERE year=? AND deleted=0 ORDER BY id DESC LIMIT 5",(y,)).fetchall())
    summary=summary_for(y,con); con.close()
    return render_template("home.html", year=y, members=members, events=events, gallery=gallery, history=history, announcements=announcements, summary=summary, settings={k:setting(k) for k in ["mandal_name","short_name","festival_date","logo","address","contact","email"]})

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
      username=request.form.get("username","").strip(); password=request.form.get("password","")
      con=db(); r=con.execute("SELECT * FROM users WHERE username=? AND active=1",(username,)).fetchone(); con.close()
      if r and check_password_hash(r["password_hash"],password):
        session["user"]={"id":r["id"],"username":r["username"],"full_name":r["full_name"],"role":r["role"]}
        return redirect(url_for("dashboard"))
      flash("Invalid username or password","error")
    return render_template("login.html")

@app.route("/logout")
def logout(): session.clear(); return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard(): return render_template("dashboard.html", user=current_user(), year=selected_year())

@app.route("/uploads/<path:name>")
def uploads(name): return send_from_directory(UPLOAD,name)

@app.route("/api/year",methods=["POST"])
@api_login
def set_year():
    session["year"]=int(request.json.get("year",datetime.now().year)); return jsonify(ok=True,year=session["year"])

def summary_for(y,con=None):
    own=False
    if con is None: con=db(); own=True
    members=con.execute("SELECT COUNT(*) n FROM members WHERE year=? AND archived=0",(y,)).fetchone()["n"]
    income=con.execute("SELECT COALESCE(SUM(amount),0) n FROM contributions WHERE year=? AND voided=0 AND payment_status!='Pending'",(y,)).fetchone()["n"]
    pending=con.execute("SELECT COALESCE(SUM(amount),0) n FROM contributions WHERE year=? AND voided=0 AND payment_status='Pending'",(y,)).fetchone()["n"]
    expense=con.execute("SELECT COALESCE(SUM(amount),0) n FROM expenditures WHERE year=? AND voided=0",(y,)).fetchone()["n"]
    contributors=con.execute("SELECT COUNT(DISTINCT member_name) n FROM contributions WHERE year=? AND voided=0",(y,)).fetchone()["n"]
    exp_count=con.execute("SELECT COUNT(*) n FROM expenditures WHERE year=? AND voided=0",(y,)).fetchone()["n"]
    target=float(setting("target","0") or 0)
    out={"members":members,"contribution":income,"pending":pending,"expenditure":expense,"balance":income-expense,"contributors":contributors,"expense_records":exp_count,"target":target,"progress":(income/target*100 if target else 0)}
    if own: con.close()
    return out

@app.route("/api/dashboard")
@api_login
def api_dashboard():
    y=selected_year(); con=db(); s=summary_for(y,con)
    pay=rowdicts(con.execute("SELECT payment_type label, COALESCE(SUM(amount),0) value FROM contributions WHERE year=? AND voided=0 GROUP BY payment_type",(y,)).fetchall())
    cat=rowdicts(con.execute("SELECT category label, COALESCE(SUM(amount),0) value FROM expenditures WHERE year=? AND voided=0 GROUP BY category",(y,)).fetchall())
    recent=rowdicts(con.execute("SELECT expense_date,category,description,amount,paid_by FROM expenditures WHERE year=? AND voided=0 ORDER BY id DESC LIMIT 5",(y,)).fetchall()); con.close()
    return jsonify(summary=s,payment=pay,categories=cat,recent=recent)

def list_table(table, where="", params=()):
    con=db(); rows=rowdicts(con.execute(f"SELECT * FROM {table} {where}",params).fetchall()); con.close(); return jsonify(rows)

@app.route("/api/members",methods=["GET","POST"])
@api_login
def members_api():
    y=selected_year()
    if request.method=="GET": return list_table("members","WHERE year=? AND archived=0 ORDER BY id DESC",(y,))
    if current_user()["role"] not in MEMBER_ROLES: return jsonify(error="Access Restricted",message="Only the President or Treasurer can modify Member Directory records."),403
    d=request.form.to_dict(); photo=upload_file("profile_photo")
    con=db(); cur=con.execute("""INSERT INTO members(year,member_code,full_name,profile_photo,mobile,address,area,occupation,role,status,notes,is_public,created_by,created_at)
      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(y,d.get("member_code"),d["full_name"],photo,d.get("mobile"),d.get("address"),d.get("area"),d.get("occupation"),d.get("role","General Member"),d.get("status","Active"),d.get("notes"),int(d.get("is_public")=="1"),current_user()["full_name"],now()))
    con.commit(); rid=cur.lastrowid; con.close(); audit("CREATE","Member",rid,new=d,year=y); return jsonify(ok=True,id=rid)

@app.route("/api/members/<int:rid>",methods=["PUT","DELETE"])
@api_login
@require_roles("President","Treasurer")
def member_item(rid):
    con=db(); old=con.execute("SELECT * FROM members WHERE id=?",(rid,)).fetchone()
    if not old: con.close(); return jsonify(error="Not found"),404
    old=dict(old)
    if request.method=="DELETE":
      con.execute("UPDATE members SET archived=1 WHERE id=?",(rid,)); con.commit(); con.close(); audit("ARCHIVE","Member",rid,previous=old,year=old["year"]); return jsonify(ok=True)
    d=request.form.to_dict(); photo=upload_file("profile_photo") or old["profile_photo"]
    fields=["member_code","full_name","mobile","address","area","occupation","role","status","notes"]
    vals=[d.get(f,old[f]) for f in fields]
    con.execute("""UPDATE members SET member_code=?,full_name=?,profile_photo=?,mobile=?,address=?,area=?,occupation=?,role=?,status=?,notes=?,is_public=? WHERE id=?""",
      [vals[0],vals[1],photo,*vals[2:],int(d.get("is_public",str(old["is_public"]))=="1"),rid])
    con.commit(); con.close(); audit("UPDATE","Member",rid,previous=old,new=d,reason=d.get("reason",""),year=old["year"]); return jsonify(ok=True)

def next_no(prefix,y,table,column):
    con=db(); n=con.execute(f"SELECT COUNT(*) n FROM {table} WHERE year=?",(y,)).fetchone()["n"]+1; con.close(); return f"{prefix}-{y}-{n:03d}"

@app.route("/api/contributions",methods=["GET","POST"])
@api_login
def contributions_api():
    y=selected_year()
    if request.method=="GET":
      q=request.args.get("payment_type"); sql="SELECT * FROM contributions WHERE year=?"; p=[y]
      if q: sql+=" AND payment_type=?"; p.append(q)
      sql+=" ORDER BY id DESC"; return list_table("contributions",sql.replace("SELECT * FROM contributions ",""),tuple(p))
    if current_user()["role"] not in FINANCIAL_ROLES: return jsonify(error="Access Restricted",message="Only the President or Treasurer can modify official financial records."),403
    d=request.form.to_dict(); con=db()
    dup=con.execute("SELECT id FROM contributions WHERE year=? AND voided=0 AND (receipt_no=? OR (transaction_id!='' AND transaction_id=?))",(y,d.get("receipt_no",""),d.get("transaction_id",""))).fetchone()
    if dup: con.close(); return jsonify(error="Possible duplicate record detected. Please verify before saving."),409
    rec=d.get("receipt_no") or next_no("GM",y,"contributions","receipt_no")
    cur=con.execute("""INSERT INTO contributions(year,receipt_no,member_name,amount,payment_status,payment_date,payment_type,transaction_id,notes,created_by,created_at)
      VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(y,rec,d["member_name"],float(d["amount"]),d.get("payment_status","Paid"),d.get("payment_date"),d.get("payment_type"),d.get("transaction_id"),d.get("notes"),current_user()["full_name"],now()))
    con.commit(); rid=cur.lastrowid; con.close(); audit("CREATE","Contribution",rid,new={**d,"receipt_no":rec},year=y); return jsonify(ok=True,id=rid,receipt_no=rec)

@app.route("/api/contributions/<int:rid>",methods=["PUT","DELETE"])
@api_login
@require_roles("President","Treasurer")
def contribution_item(rid):
    con=db(); r=con.execute("SELECT * FROM contributions WHERE id=?",(rid,)).fetchone()
    if not r: con.close(); return jsonify(error="Not found"),404
    old=dict(r); d=request.form.to_dict(); reason=d.get("reason","").strip()
    if not reason: con.close(); return jsonify(error="Reason for Change is required."),400
    if request.method=="DELETE":
      con.execute("UPDATE contributions SET voided=1 WHERE id=?",(rid,)); con.commit(); con.close(); audit("VOID","Contribution",rid,previous=old,reason=reason,year=old["year"]); return jsonify(ok=True)
    con.execute("""UPDATE contributions SET member_name=?,amount=?,payment_status=?,payment_date=?,payment_type=?,transaction_id=?,notes=? WHERE id=?""",
      (d.get("member_name",old["member_name"]),float(d.get("amount",old["amount"])),d.get("payment_status",old["payment_status"]),d.get("payment_date",old["payment_date"]),d.get("payment_type",old["payment_type"]),d.get("transaction_id",old["transaction_id"]),d.get("notes",old["notes"]),rid))
    con.commit(); con.close(); audit("UPDATE","Contribution",rid,previous=old,new=d,reason=reason,year=old["year"]); return jsonify(ok=True)

@app.route("/api/expenditures",methods=["GET","POST"])
@api_login
def expenditures_api():
    y=selected_year()
    if request.method=="GET": return list_table("expenditures","WHERE year=? ORDER BY id DESC",(y,))
    if current_user()["role"] not in FINANCIAL_ROLES: return jsonify(error="Access Restricted",message="Only the President or Treasurer can modify official financial records."),403
    d=request.form.to_dict(); bill=upload_file("bill_file"); con=db()
    if d.get("bill_no"):
      if con.execute("SELECT id FROM expenditures WHERE year=? AND bill_no=? AND voided=0",(y,d["bill_no"])).fetchone(): con.close(); return jsonify(error="Possible duplicate record detected. Please verify before saving."),409
    no=next_no("EXP",y,"expenditures","expense_no")
    cur=con.execute("""INSERT INTO expenditures(year,expense_no,expense_date,category,description,amount,vendor,paid_by,payment_type,bill_no,transaction_id,notes,bill_file,created_by,created_at)
      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(y,no,d.get("expense_date"),d.get("category"),d.get("description"),float(d["amount"]),d.get("vendor"),d.get("paid_by"),d.get("payment_type"),d.get("bill_no"),d.get("transaction_id"),d.get("notes"),bill,current_user()["full_name"],now()))
    con.commit(); rid=cur.lastrowid; con.close(); audit("CREATE","Expenditure",rid,new={**d,"expense_no":no},year=y); return jsonify(ok=True,id=rid,expense_no=no)

@app.route("/api/expenditures/<int:rid>",methods=["PUT","DELETE"])
@api_login
@require_roles("President","Treasurer")
def expenditure_item(rid):
    con=db(); r=con.execute("SELECT * FROM expenditures WHERE id=?",(rid,)).fetchone()
    if not r: con.close(); return jsonify(error="Not found"),404
    old=dict(r); d=request.form.to_dict(); reason=d.get("reason","").strip()
    if not reason: con.close(); return jsonify(error="Reason for Change is required."),400
    if request.method=="DELETE":
      con.execute("UPDATE expenditures SET voided=1 WHERE id=?",(rid,)); con.commit(); con.close(); audit("VOID","Expenditure",rid,previous=old,reason=reason,year=old["year"]); return jsonify(ok=True)
    bill=upload_file("bill_file") or old["bill_file"]
    con.execute("""UPDATE expenditures SET expense_date=?,category=?,description=?,amount=?,vendor=?,paid_by=?,payment_type=?,bill_no=?,transaction_id=?,notes=?,bill_file=? WHERE id=?""",
      (d.get("expense_date",old["expense_date"]),d.get("category",old["category"]),d.get("description",old["description"]),float(d.get("amount",old["amount"])),d.get("vendor",old["vendor"]),d.get("paid_by",old["paid_by"]),d.get("payment_type",old["payment_type"]),d.get("bill_no",old["bill_no"]),d.get("transaction_id",old["transaction_id"]),d.get("notes",old["notes"]),bill,rid))
    con.commit(); con.close(); audit("UPDATE","Expenditure",rid,previous=old,new=d,reason=reason,year=old["year"]); return jsonify(ok=True)

# Generic CRUD for festival modules
MODULES={"events":"events","announcements":"announcements","meetings":"meetings","suggestions":"suggestions","history":"history","polls":"polls","gallery":"gallery","vendors":"vendors","documents":"documents","budgets":"budgets"}
WRITE_ROLES={"events":ROLES[:3],"announcements":ROLES[:3],"meetings":ROLES[:3],"suggestions":ROLES,"history":ROLES[:3],"polls":ROLES[:3],"gallery":ROLES[:3],"vendors":list(FINANCIAL_ROLES),"documents":list(FINANCIAL_ROLES),"budgets":list(FINANCIAL_ROLES)}

@app.route("/api/<module>",methods=["GET","POST"])
@api_login
def generic_module(module):
    if module not in MODULES: return jsonify(error="Unknown module"),404
    table=MODULES[module]; y=selected_year()
    if request.method=="GET":
      where="WHERE year=?"; 
      if module in ["events","announcements","history","polls","gallery"]: where+=" AND deleted=0"
      return list_table(table,where+" ORDER BY id DESC",(y,))
    if current_user()["role"] not in WRITE_ROLES[module]: return jsonify(error="Access Restricted"),403
    d=request.form.to_dict(); file=upload_file("file") or upload_file("image") or upload_file("media")
    con=db()
    cols=[x[1] for x in con.execute(f"PRAGMA table_info({table})").fetchall() if x[1] not in ["id","created_at","uploaded_at","uploaded_by","created_by","deleted"]]
    values=[]
    for col in cols:
      if col=="year": values.append(y)
      elif col in ["image","attachment","file_path","media","attachments"]: values.append(file)
      elif col=="options": values.append(d.get(col,"[]"))
      else: values.append(d.get(col))
    extra_cols=[]; extra_vals=[]
    if "created_by" in [x[1] for x in con.execute(f"PRAGMA table_info({table})").fetchall()]: extra_cols.append("created_by"); extra_vals.append(current_user()["full_name"])
    if "uploaded_by" in [x[1] for x in con.execute(f"PRAGMA table_info({table})").fetchall()]: extra_cols.append("uploaded_by"); extra_vals.append(current_user()["full_name"])
    if "created_at" in [x[1] for x in con.execute(f"PRAGMA table_info({table})").fetchall()]: extra_cols.append("created_at"); extra_vals.append(now())
    if "uploaded_at" in [x[1] for x in con.execute(f"PRAGMA table_info({table})").fetchall()]: extra_cols.append("uploaded_at"); extra_vals.append(now())
    allcols=cols+extra_cols
    cur=con.execute(f"INSERT INTO {table}({','.join(allcols)}) VALUES({','.join('?'*len(allcols))})",values+extra_vals); con.commit(); rid=cur.lastrowid; con.close()
    audit("CREATE",module,rid,new=d,year=y); return jsonify(ok=True,id=rid)

@app.route("/api/<module>/<int:rid>",methods=["PUT","DELETE"])
@api_login
def generic_item(module,rid):
    if module not in MODULES: return jsonify(error="Unknown module"),404
    if current_user()["role"] not in WRITE_ROLES[module]: return jsonify(error="Access Restricted"),403
    table=MODULES[module]; con=db(); r=con.execute(f"SELECT * FROM {table} WHERE id=?",(rid,)).fetchone()
    if not r: con.close(); return jsonify(error="Not found"),404
    old=dict(r); y=old.get("year")
    if request.method=="DELETE":
      cols=[x[1] for x in con.execute(f"PRAGMA table_info({table})").fetchall()]
      if "deleted" in cols: con.execute(f"UPDATE {table} SET deleted=1 WHERE id=?",(rid,))
      else: con.execute(f"DELETE FROM {table} WHERE id=?",(rid,))
      con.commit(); con.close(); audit("DELETE",module,rid,previous=old,year=y); return jsonify(ok=True)
    d=request.form.to_dict(); file=upload_file("file") or upload_file("image") or upload_file("media")
    allowed=[x[1] for x in con.execute(f"PRAGMA table_info({table})").fetchall()]
    sets=[]; vals=[]
    for k,v in d.items():
      if k in allowed and k not in ["id","year","created_by","uploaded_by","created_at","uploaded_at"]: sets.append(f"{k}=?"); vals.append(v)
    for k in ["image","attachment","file_path","media","attachments"]:
      if file and k in allowed: sets.append(f"{k}=?"); vals.append(file)
    if sets: con.execute(f"UPDATE {table} SET {','.join(sets)} WHERE id=?",vals+[rid])
    con.commit(); con.close(); audit("UPDATE",module,rid,previous=old,new=d,year=y); return jsonify(ok=True)

@app.route("/api/polls/<int:rid>/vote",methods=["POST"])
@api_login
def vote(rid):
    d=request.get_json() or {}; idx=int(d.get("option_index",0)); u=current_user(); con=db()
    try:
      con.execute("INSERT INTO votes(poll_id,user_id,option_index,created_at) VALUES(?,?,?,?)",(rid,u["id"],idx,now())); con.commit()
    except sqlite3.IntegrityError: con.close(); return jsonify(error="You have already voted."),409
    con.close(); audit("VOTE","Poll",rid,new={"option_index":idx}); return jsonify(ok=True)

@app.route("/api/polls/<int:rid>/results")
@api_login
def poll_results(rid):
    con=db(); rows=rowdicts(con.execute("SELECT option_index,COUNT(*) votes FROM votes WHERE poll_id=? GROUP BY option_index",(rid,)).fetchall()); con.close(); return jsonify(rows)

@app.route("/api/audit")
@api_login
def audits():
    if current_user()["role"] not in ["President","Treasurer","Secretary"]: return jsonify(error="Access Restricted"),403
    return list_table("audit_logs","WHERE year=? ORDER BY id DESC LIMIT 200",(selected_year(),))

@app.route("/api/settings",methods=["GET","POST"])
@api_login
def settings_api():
    if request.method=="GET":
      keys=["mandal_name","short_name","festival_date","target","logo","address","contact","email"]
      return jsonify({k:setting(k) for k in keys})
    if current_user()["role"]!="President": return jsonify(error="Access Restricted"),403
    d=request.form.to_dict(); logo=upload_file("logo")
    con=db()
    for k in ["mandal_name","short_name","festival_date","target","address","contact","email"]:
      if k in d: con.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(k,d[k]))
    if logo: con.execute("INSERT INTO settings(key,value) VALUES('logo',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(logo,))
    con.commit(); con.close(); audit("UPDATE","Settings",new=d); return jsonify(ok=True)


# ===== ACCOUNT MANAGEMENT, PASSWORDS AND RECEIPTS =====
def ensure_user_columns():
    con=db()
    for col, definition in [("must_change_password","INTEGER DEFAULT 0"),("created_at","TEXT")]:
        try: con.execute(f"ALTER TABLE users ADD COLUMN {col} {definition}")
        except sqlite3.OperationalError: pass
    con.commit(); con.close()

def president_only(fn):
    @wraps(fn)
    def wrapped(*a,**kw):
        if not current_user() or current_user().get("role")!="President":
            return jsonify(error="Access Restricted",message="Only the President can manage login accounts."),403
        return fn(*a,**kw)
    return wrapped

@app.route("/api/users",methods=["GET","POST"])
@api_login
@president_only
def account_management():
    con=db()
    if request.method=="GET":
        rows=rowdicts(con.execute("SELECT id,username,full_name,role,active FROM users ORDER BY id DESC").fetchall())
        con.close(); return jsonify(rows)
    d=request.get_json() or {}
    if not all(d.get(k) for k in ["full_name","username","password"]):
        con.close(); return jsonify(error="Full name, username and password are required."),400
    if len(d["password"])<6:
        con.close(); return jsonify(error="Password must have at least 6 characters."),400
    try:
        cur=con.execute("INSERT INTO users(username,password_hash,full_name,role,active,must_change_password,created_at) VALUES(?,?,?,?,?,?,?)",
        (d["username"].strip(),generate_password_hash(d["password"]),d["full_name"].strip(),d.get("role","General Member"),1,1,now()))
        con.commit(); uid=cur.lastrowid
    except sqlite3.IntegrityError:
        con.close(); return jsonify(error="Username already exists."),409
    con.close(); audit("CREATE","Login Account",uid,new={"username":d["username"],"role":d.get("role")})
    return jsonify(ok=True,id=uid)

@app.route("/api/change-password",methods=["POST"])
@api_login
def change_own_password():
    d=request.get_json() or {}
    if d.get("new_password")!=d.get("confirm_password"): return jsonify(error="New passwords do not match."),400
    if len(d.get("new_password",""))<6: return jsonify(error="Password must have at least 6 characters."),400
    con=db(); u=con.execute("SELECT * FROM users WHERE id=?",(current_user()["id"],)).fetchone()
    if not check_password_hash(u["password_hash"],d.get("old_password","")):
        con.close(); return jsonify(error="Current password is incorrect."),400
    con.execute("UPDATE users SET password_hash=?,must_change_password=0 WHERE id=?",(generate_password_hash(d["new_password"]),u["id"]))
    con.commit(); con.close(); audit("CHANGE PASSWORD","Login Account",u["id"])
    return jsonify(ok=True)

@app.route("/api/receipt/<int:rid>")
@api_login
def contribution_receipt(rid):
    con=db(); r=con.execute("SELECT * FROM contributions WHERE id=?",(rid,)).fetchone(); con.close()
    if not r: return "Receipt not found",404
    return render_template("receipt.html",r=dict(r),mandal=setting("mandal_name"),address=setting("address"))

# Initialize the database before the application starts serving requests.
init_db()
ensure_user_columns()

if __name__=="__main__":
    app.run(debug=True,host="127.0.0.1",port=5000)
