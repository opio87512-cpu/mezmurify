import hashlib,hmac,json,time
from urllib.parse import parse_qsl
from fastapi import Header,HTTPException
from app.config import settings
def admin(tid): return tid in settings.admins
def telegram_identity(x_telegram_init_data:str=Header(default="")):
    if not settings.bot_token or not x_telegram_init_data: raise HTTPException(401,"Telegram Web App authentication required")
    d=dict(parse_qsl(x_telegram_init_data,keep_blank_values=True)); received=d.pop("hash","")
    try: age=time.time()-int(d.get("auth_date","0"))
    except ValueError: age=999999
    secret=hmac.new(b"WebAppData",settings.bot_token.encode(),hashlib.sha256).digest()
    check="\n".join(f"{k}={v}" for k,v in sorted(d.items()))
    expected=hmac.new(secret,check.encode(),hashlib.sha256).hexdigest()
    if not received or age < -60 or age>86400 or not hmac.compare_digest(expected,received): raise HTTPException(401,"Invalid or expired Telegram identity")
    try: return json.loads(d["user"])
    except Exception: raise HTTPException(401,"Telegram user data missing")
def dashboard_auth(authorization:str=Header(default="")):
    import base64
    if not settings.admin_dashboard_password: raise HTTPException(503,"Set ADMIN_DASHBOARD_PASSWORD")
    try: scheme,token=authorization.split(" ",1); user,pw=base64.b64decode(token).decode().split(":",1)
    except Exception: raise HTTPException(401,detail="Login required",headers={"WWW-Authenticate":"Basic"})
    if scheme.lower()!="basic" or user!="admin" or not hmac.compare_digest(pw,settings.admin_dashboard_password): raise HTTPException(401,detail="Invalid login",headers={"WWW-Authenticate":"Basic"})
    return True
