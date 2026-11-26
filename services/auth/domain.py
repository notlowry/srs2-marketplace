from datetime import timedelta
import hashlib
import os
import secrets
import threading
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from psycopg.types.json import Jsonb
from shared.core import Context, Error, clean, decrypt, encrypt, event, now, require, uid
from shared.db import db, lock, one
from shared.rpc import call

passwords = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
hash_slots = threading.BoundedSemaphore(4)

def hash_password(value):
    with hash_slots: return passwords.hash(value)

def user_view(u):
    return {k:u[k] for k in ['id','email','role','status']}

def tokens(c, user):
    refresh = secrets.token_urlsafe(48)
    c.execute('INSERT INTO refresh_tokens VALUES(%s,%s,%s,%s,false,now())', (uid(), user['id'], hashlib.sha256(refresh.encode()).hexdigest(), now()+timedelta(days=30)))
    issued = now()
    access = jwt.encode(dict(sub=str(user['id']), role=user['role'], iss='marketplace-auth', aud='marketplace', iat=issued, exp=issued+timedelta(minutes=15), jti=uid()),os.environ['JWT_SECRET'],algorithm='HS256')
    return dict(access_token=access, refresh_token=refresh, token_type='bearer', user=user_view(user))

def provision(user_id, ctx):
    with db() as c:
        job = c.execute('SELECT * FROM registration_jobs WHERE user_id=%s AND NOT done', (user_id,)).fetchone()
    if not job: return
    call('merchant','provision', dict(job['payload'], user_id=str(user_id)), ctx)
    with db() as c:
        c.execute("UPDATE users SET status='active',updated_at=now() WHERE id=%s AND status='provisioning'",(user_id,))
        c.execute('UPDATE registration_jobs SET done=true WHERE user_id=%s',(user_id,))

def address_view(a):
    for k in ['street','house','apartment','postal_code']:
        if a[k] is not None: a[k] = decrypt(a[k])
    return a

def handle(op, p, ctx):
    if op in ('register','seed'):
        if op == 'seed': ctx.internal('seed')
        else: require(p['role'] in ['customer','merchant'],422,'Публичная регистрация admin запрещена')
        hashed=hash_password(p['password'])
        with db() as c:
            lock(c,p['email'].lower())
            existing = c.execute('SELECT * FROM users WHERE email=%s',(p['email'].lower(),)).fetchone()
            if existing:
                require(op == 'seed',409,'Email уже зарегистрирован')
                return user_view(existing)
            user_id = p.get('id') if op == 'seed' else uid()
            status = 'provisioning' if p['role']=='merchant' else 'active'
            row = c.execute('INSERT INTO users(id,email,password_hash,role,status,created_at) VALUES(%s,%s,%s,%s,%s,now()) RETURNING *',(user_id,p['email'].lower(),hashed,p['role'],status)).fetchone()
            if p['role']=='merchant':
                profile = {k:p[k] for k in ['store_name','legal_name','bin_iin']}
                c.execute('INSERT INTO registration_jobs VALUES(%s,%s,false)',(user_id,Jsonb(profile)))
            event(c,ctx,'auth.registered',user_id,{'role':p['role']})
        if p['role']=='merchant':
            provision(user_id,ctx)
            row['status']='active'
        return user_view(row)
    if op == 'login':
        with db() as c:
            user = c.execute('SELECT * FROM users WHERE email=%s',(p['email'].lower(),)).fetchone()
        require(user,401,'Неверные учётные данные')
        try:
            with hash_slots: passwords.verify(user['password_hash'],p['password'])
        except VerificationError: raise Error(401,'Неверные учётные данные')
        with db() as c:
            user=one(c,'SELECT * FROM users WHERE id=%s',(user['id'],))
            require(user['status']=='active',403,'Учётная запись неактивна')
            ctx.actor={'sub':str(user['id']),'role':user['role']}
            result=tokens(c,user)
            event(c,ctx,'auth.login',user['id'],{})
            return result
    if op == 'refresh':
        with db() as c:
            token = one(c,'SELECT * FROM refresh_tokens WHERE token_hash=%s FOR UPDATE',(hashlib.sha256(p['refresh_token'].encode()).hexdigest(),),401)
            require(not token['revoked'] and token['expires_at']>now(),401,'Refresh token истёк или отозван')
            user=one(c,'SELECT * FROM users WHERE id=%s',(token['user_id'],))
            require(user['status']=='active',403,'Пользователь заблокирован')
            c.execute('UPDATE refresh_tokens SET revoked=true WHERE id=%s',(token['id'],))
            ctx.actor={'sub':str(user['id']),'role':user['role']}
            event(c,ctx,'auth.refresh',user['id'],{})
            return tokens(c,user)
    if op == 'block':
        ctx.identity('admin')
        with db() as c:
            user=one(c,"UPDATE users SET status='blocked',blocked_reason=%s,updated_at=now() WHERE id=%s RETURNING *",(p['reason'],p['id']))
            c.execute('UPDATE refresh_tokens SET revoked=true WHERE user_id=%s',(p['id'],))
            event(c,ctx,'auth.blocked',p['id'],{})
            return user_view(user)
    who=ctx.identity()
    with db() as c:
        user=one(c,'SELECT * FROM users WHERE id=%s',(who,),401)
        require(user['status']=='active',403,'Пользователь заблокирован')
        if op == 'validate': return user_view(user)
        if op == 'addresses': return [address_view(a) for a in c.execute('SELECT * FROM user_addresses WHERE user_id=%s ORDER BY id',(who,)).fetchall()]
        if op == 'address':
            return address_view(one(c,'SELECT * FROM user_addresses WHERE id=%s AND user_id=%s',(p['id'],who)))
        if op == 'add_address':
            ctx.identity('customer')
            lock(c,who)
            if p.get('is_default',False): c.execute('UPDATE user_addresses SET is_default=false WHERE user_id=%s',(who,))
            values=[encrypt(p[k]) if p.get(k) is not None else None for k in ['street','house','apartment','postal_code']]
            row=c.execute('INSERT INTO user_addresses VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *',(uid(),who,p['city'],*values,p.get('is_default',False))).fetchone()
            event(c,ctx,'auth.address_created',row['id'],{})
            return address_view(row)
    raise Error(404,'Неизвестная операция Auth')

def tick():
    with db() as c:
        jobs=c.execute('SELECT user_id FROM registration_jobs WHERE NOT done LIMIT 10').fetchall()
    for j in jobs: provision(j['user_id'], Context(trace_id=uid()))
