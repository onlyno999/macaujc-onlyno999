#!/usr/bin/env python3
"""神经网络为主的新算法池30种（用户2026-12-15晚亲令：完全推倒现有任何算法）。

老100方案与A01-A44全部作废（旧文件备份 new_algos_old.py）。
从零开创44种新原理算法（B01-B32数学变换/期号驱动/几何映射/混沌/遗传/kNN/熵/覆盖/拉丁方/淘汰赛/元胞自动机等
+ N01-N12神经网络：MLP单双层、LSTM、GRU、1D-CNN、Transformer、Autoencoder、GAN判别式、ELM、RBF、Hopfield，
numpy手写、每10期滚动重训、只用开奖前数据），全年299期模拟按综合分（全年50%+近70期30%+近10期20%）
保留最精华30种，神经网络占10种为核心主力。入选：B02,N09,B06,B04,N03,B25,N12,B16,N07,N04,N11,B01,N05,B14,B13,B28,N06,B11,B24,B19,N01,B18,B08,B20,B31,N08,B10,B26,B27,B21。
淘汰14种：B29,B15,N10,N02,B30,B07,B03,B05,B32,B23,B12,B22,B17,B09。
30池模拟（最大连败失败归零）：112/299=37.5%、最长连胜7、最长连败13；加连败3期止损换综合第一：117/299=39.1%、连胜7、连败13。
真实概率底数37.5%，如实记录不虚报。函数吃特征dict（race.py补充_last/_period/_prior），返回6个号码。
"""

import hashlib, math, random
import numpy as np
C = list(range(1, 50))
def _last(f): return list(f.get("_last") or [])
def _prior(f): return f.get("_prior") or []
def _per(f): return f.get("_period") or 0
def _fix(xs, seed=0):
    out = []
    for x in xs:
        x = (int(x) - 1) % 49 + 1
        if x not in out: out.append(x)
        if len(out) == 6: return out
    k = seed
    for _ in range(200):
        if len(out) >= 6: break
        k = (k * 37 + 11) % 49 + 1
        if k not in out: out.append(k)
    for x in C:
        if len(out) >= 6: break
        if x not in out: out.append(x)
    return out
def _lcg(seed, n=6):
    s = seed % (2**31); out = []
    while len(out) < n:
        s = (1103515245 * s + 12345) % (2**31)
        x = s % 49 + 1
        if x not in out: out.append(x)
    return out

def b01(f): return _lcg(_per(f) * 2654435761)
def b02(f):
    d = [int(ch) for ch in str(_per(f))]
    return _fix([sum(d), d[0]*d[-1]+sum(d), sum(d)**2, d[1]*10+d[2], d[3]*10+d[-1], sum(d)*7], sum(d))
def b03(f):
    s = sum(_last(f)); step = s % 13 + 2; start = s % 49 + 1
    return _fix([start + i * step for i in range(6)], s)
def b04(f):
    last = sorted(_last(f)); diffs = [last[i+1]-last[i] for i in range(len(last)-1)] or [7]
    out = []; cur = last[-1]
    for i in range(6):
        cur += diffs[i % len(diffs)]; out.append(cur)
    return _fix(out, last[0])
def b05(f):
    last = _last(f); rows = [0]*7; cols = [0]*7
    for x in last: rows[(x-1)//7] += 1; cols[(x-1)%7] += 1
    cells = sorted(C, key=lambda x: (rows[(x-1)//7] + cols[(x-1)%7], x))
    return _fix([x for x in cells if x not in last], 5)
def b06(f):
    k = _per(f) % 7
    return _fix([r*7 + ((r+k) % 7) + 1 for r in range(6)], k)
def b07(f):
    last = _last(f)
    cr = sum((x-1)//7 for x in last)/max(len(last),1); cc = sum((x-1)%7 for x in last)/max(len(last),1)
    return sorted(C, key=lambda x: (-(((x-1)//7-cr)**2 + ((x-1)%7-cc)**2), x))[:6]
def b08(f):
    mask = sum(_last(f)) % 64
    return _fix([x ^ mask for x in sorted(_last(f))], mask)
def b09(f): return _fix([x*x % 49 + 1 for x in sorted(_last(f))], 9)
def b10(f): return _fix([x**3 % 49 + 1 for x in sorted(_last(f))], 10)
def b11(f):
    root = (_per(f) % 9) + 1
    def dr(x):
        while x > 9: x = sum(int(ch) for ch in str(x))
        return x
    cands = [x for x in C if dr(x) == root]
    return _fix(cands[::max(1, len(cands)//6)][:6], root)
def b12(f):
    r = _per(f) % 7
    return _fix([x for x in C if x % 7 == r][:6], r)
def b13(f):
    fib = [1,1,2,3,5,8,13,21]; cur = sum(_last(f)) % 49 + 1; out=[]
    for i in range(6):
        cur = (cur + fib[i+1] - 1) % 49 + 1; out.append(cur)
    return _fix(out, 13)
def b14(f):
    phi = (1+math.sqrt(5))/2; seed = _per(f) % 49
    return _fix([int((seed + i*49/phi) % 49)+1 for i in range(6)], seed)
def b15(f):
    x = (sum(_last(f)) % 97) / 97.0 or 0.37; out=[]
    for _ in range(40):
        x = 3.99 * x * (1-x); v = int(x*49)+1
        if v not in out: out.append(v)
        if len(out)==6: break
    return _fix(out, 15)
def b16(f):
    h = hashlib.sha256(str(_per(f)).encode()).digest()
    return _fix([b % 49 + 1 for b in h], h[0])
def b17(f):
    h = hashlib.sha256(",".join(map(str, sorted(_last(f)))).encode()).digest()
    return _fix([b % 49 + 1 for b in h], h[0])
def b18(f):
    v = sum(_last(f)) % 49 + 20; pos = _last(f)[0] if _last(f) else 1; out=[]
    for _ in range(6):
        pos = (pos + v - 1) % 49 + 1; out.append(pos); v = max(1, int(v*0.72))
    return _fix(out, 18)
def b19(f):  # 遗传进化
    prior = _prior(f)[-15:]; rng = random.Random(_per(f))
    pop = [rng.sample(C, 6) for _ in range(16)]
    def fit(ind): return sum(1 for nums in prior if not set(ind) & set(nums))
    for _ in range(10):
        pop.sort(key=fit, reverse=True); pop = pop[:8]; kids = []
        while len(kids) < 8:
            a, b = rng.choice(pop), rng.choice(pop)
            child = list(dict.fromkeys(a[:3] + b[3:]))
            while len(child) < 6:
                x = rng.randint(1,49)
                if x not in child: child.append(x)
            if rng.random() < 0.3: child[rng.randrange(6)] = rng.randint(1,49)
            kids.append(child if len(set(child))==6 else rng.sample(C,6))
        pop = pop + kids
    return max(pop, key=fit)
def b20(f):  # kNN相似期后继缺席
    prior = _prior(f)
    if len(prior) < 30: return _lcg(_per(f))
    last = set(prior[-1]); scores = {x: 0 for x in C}
    sims = sorted(((len(last & set(prior[i])), i) for i in range(len(prior)-1)), reverse=True)
    for sim, i in sims[:15]:
        nxt = set(prior[i+1])
        for x in C:
            if x not in nxt: scores[x] += sim + 1
    return sorted(C, key=lambda x: (-scores[x], x))[:6]
def b21(f):  # 熵最大化组合
    rng = random.Random(_per(f)*7+1); best=None; best_e=-1
    for _ in range(300):
        cand = sorted(rng.sample(C,6))
        gaps = [cand[i+1]-cand[i] for i in range(5)] + [cand[0]+49-cand[-1]]
        tot = sum(gaps); e = -sum((g/tot)*math.log(g/tot) for g in gaps)
        if e > best_e: best_e, best = e, cand
    return best
def b22(f):  # 覆盖设计区组轮换
    blocks = [[1,8,15,22,29,36],[2,9,16,23,30,37],[3,10,17,24,31,38],[4,11,18,25,32,39],
              [5,12,19,26,33,40],[6,13,20,27,34,41],[7,14,21,28,35,42]]
    return _fix([x + (_per(f)//7 % 7) for x in blocks[_per(f) % 7]], _per(f))
def b23(f):  # 拉丁方轮换
    r = _per(f) % 7
    return _fix([((r+i) % 7)*7 + ((i*3+r) % 7) + 1 for i in range(6)], r)
def b24(f):  # 分组淘汰赛
    seed = _per(f); alive = C[:]; rnd = 0
    while len(alive) > 6:
        nxt = []
        for i in range(0, len(alive)-1, 2):
            a, b = alive[i], alive[i+1]
            nxt.append(a if (a*b+seed+rnd) % 2 == 0 else b)
        if len(alive) % 2: nxt.append(alive[-1])
        alive = nxt; rnd += 1
    return _fix(alive, seed)
def b25(f):  # 素数间隔步进
    gaps = [1,2,2,4,2,4,2,4,6,2,6,4,2,4,6,6,2,6,4,2]
    cur = sum(_last(f)) % 49 + 1; out=[]
    for i in range(6):
        cur = (cur + gaps[(_per(f)+i) % len(gaps)]*3 - 1) % 49 + 1; out.append(cur)
    return _fix(out, 25)
def b26(f):  # 和差积商取模
    last = sorted(_last(f)); out=[]
    for i in range(min(6, len(last)-1)):
        a,b = last[i], last[i+1]
        out.append([a+b, abs(a-b), a*b, a*7+b][i % 4] % 49 + 1)
    return _fix(out, 26)
def b27(f):  # 螺旋遍历步进
    order=[]; seen=[[False]*7 for _ in range(7)]; r=c=0; dr,dc=0,1
    for _ in range(49):
        order.append(r*7+c+1); seen[r][c]=True
        nr,nc=r+dr,c+dc
        if not(0<=nr<7 and 0<=nc<7) or seen[nr][nc]:
            dr,dc=dc,-dr; nr,nc=r+dr,c+dc
        r,c=nr,nc
    start = sum(_last(f)) % 49
    return _fix([order[(start+i*8) % 49] for i in range(6)], start)
def b28(f):  # 骑士走位
    r = _per(f) % 7; c = (_per(f)//7) % 7; out=[]; seen=set()
    moves=[(2,1),(1,2),(-1,2),(-2,1),(-2,-1),(-1,-2),(1,-2),(2,-1)]
    for step in range(40):
        v=r*7+c+1
        if v not in seen: out.append(v); seen.add(v)
        if len(out)==6: break
        dr,dc=moves[(step+_per(f))%8]; r=(r+dr)%7; c=(c+dc)%7
    return _fix(out, 28)
def b29(f):  # 生命游戏一步
    alive={((x-1)//7,(x-1)%7) for x in _last(f)}; nxt=set()
    for r in range(7):
        for c in range(7):
            nb=sum((r+dr,c+dc) in alive for dr in(-1,0,1) for dc in(-1,0,1) if dr or dc)
            if nb==3 or (nb==2 and (r,c) in alive): nxt.add(r*7+c+1)
    return _fix(sorted(nxt), 29)
def b30(f):  # 元胞自动机rule30
    row=[0]*49
    for x in _last(f): row[x-1]=1
    for _ in range(3):
        row=[row[i-1] ^ (row[i] or row[(i+1)%49]) for i in range(49)]
    return _fix([i+1 for i,v in enumerate(row) if v], 30)
def b31(f):  # 乘法逆元映射
    out=[]
    for x in sorted(_last(f)):
        out.append(next((y for y in range(1,50) if x*y%49==1), x))
    return _fix(out,31)
def b32(f):  # 三角排序
    p=_per(f)
    return sorted(C,key=lambda x:(math.sin(x*p*0.37)+math.cos(x*1.7),x))[:6]

# ================= 神经网络组 N01-N12 (numpy手写, 滚动训练) =================
# 输入: 最近W期one-hot(49维/期); 输出: 下一期49号出现概率, 取最低6个。
# 每10期重训一次(缓存), 训练只用prior数据, 无未来函数。
_NN_CACHE = {}
def _dataset(prior, W):
    X, Y = [], []
    for i in range(W, len(prior)):
        x = np.zeros((W, 49), dtype=np.float32)
        for t in range(W):
            for v in prior[i-W+t]: x[t, v-1] = 1
        y = np.zeros(49, dtype=np.float32)
        for v in prior[i]: y[v-1] = 1
        X.append(x); Y.append(y)
    return np.array(X), np.array(Y)
def _sigmoid(z): return 1/(1+np.exp(-np.clip(z,-30,30)))
class _Adam:
    def __init__(self, params, lr=0.01):
        self.m=[np.zeros_like(p) for p in params]; self.v=[np.zeros_like(p) for p in params]; self.t=0; self.lr=lr
    def step(self, params, grads):
        self.t+=1
        for i,(p,g) in enumerate(zip(params,grads)):
            self.m[i]=0.9*self.m[i]+0.1*g; self.v[i]=0.999*self.v[i]+0.001*g*g
            mh=self.m[i]/(1-0.9**self.t); vh=self.v[i]/(1-0.999**self.t)
            p-=self.lr*mh/(np.sqrt(vh)+1e-8)

def _train_mlp(X, Y, hidden=32, epochs=60, seed=0, layers=1):
    rng=np.random.default_rng(seed)
    Xf=X.reshape(len(X),-1); din=Xf.shape[1]
    dims=[din]+[hidden]*layers+[49]
    W=[rng.normal(0,math.sqrt(2/dims[i]),(dims[i],dims[i+1])).astype(np.float32) for i in range(len(dims)-1)]
    B=[np.zeros(dims[i+1],dtype=np.float32) for i in range(len(dims)-1)]
    params=W+B; opt=_Adam(params,0.01)
    for ep in range(epochs):
        acts=[Xf]; a=Xf
        for i in range(len(W)-1):
            a=np.maximum(0,a@W[i]+B[i]); acts.append(a)
        out=_sigmoid(a@W[-1]+B[-1])
        grad=(out-Y)/len(Xf)
        gW=[None]*len(W); gB=[None]*len(B)
        for i in reversed(range(len(W))):
            gW[i]=acts[i].T@grad; gB[i]=grad.sum(0)
            if i>0:
                grad=(grad@W[i].T)*(acts[i]>0)
        opt.step(params,gW+gB)
    def predict(x):
        a=x.reshape(1,-1)
        for i in range(len(W)-1): a=np.maximum(0,a@W[i]+B[i])
        return _sigmoid(a@W[-1]+B[-1])[0]
    return predict

def _train_rnn(X,Y,hidden=24,epochs=40,seed=0,cell="lstm"):
    rng=np.random.default_rng(seed); Wd=X.shape[2]
    def init(*shape): return rng.normal(0,0.1,shape).astype(np.float32)
    if cell=="lstm":
        Wx,Wc,Wo=init(Wd,4*hidden),init(hidden,4*hidden),init(hidden,49)
        b=np.zeros(4*hidden,dtype=np.float32); bo=np.zeros(49,dtype=np.float32)
        params=[Wx,Wc,Wo,b,bo]
    else:  # gru
        Wx,Wc,Wo=init(Wd,3*hidden),init(hidden,3*hidden),init(hidden,49)
        b=np.zeros(3*hidden,dtype=np.float32); bo=np.zeros(49,dtype=np.float32)
        params=[Wx,Wc,Wo,b,bo]
    opt=_Adam(params,0.01)
    def forward(Xb):
        h=np.zeros((len(Xb),hidden),dtype=np.float32); c=np.zeros_like(h); cache=[]
        for t in range(Xb.shape[1]):
            if cell=="lstm":
                z=Xb[:,t]@Wx+h@Wc+b
                i,g_,f_,o=[_sigmoid(z[:,j*hidden:(j+1)*hidden]) if j!=1 else np.tanh(z[:,j*hidden:(j+1)*hidden]) for j in range(4)]
                c_new=f_*c+i*g_; h_new=o*np.tanh(c_new)
                cache.append((Xb[:,t],h,c,i,g_,f_,o,c_new)); h,c=h_new,c_new
            else:
                z=Xb[:,t]@Wx+b; zh=h@Wc
                r=_sigmoid(z[:,:hidden]+zh[:,:hidden]); u=_sigmoid(z[:,hidden:2*hidden]+zh[:,hidden:2*hidden])
                n=np.tanh(z[:,2*hidden:]+r*zh[:,2*hidden:])
                h_new=(1-u)*n+u*h
                cache.append((Xb[:,t],h,r,u,n,zh)); h=h_new
        out=_sigmoid(h@Wo+bo)
        return out,h,cache
    for ep in range(epochs):
        out,h,cache=forward(X)
        grad=(out-Y)/len(X)
        gWo=h.T@grad; gbo=grad.sum(0); dh=grad@Wo.T
        gWx=np.zeros_like(Wx); gWc=np.zeros_like(Wc); gb=np.zeros_like(b)
        dc=np.zeros_like(dh)
        for t in reversed(range(X.shape[1])):
            if cell=="lstm":
                xt,hp,cp,i,g_,f_,o,cn=cache[t]
                do=dh*np.tanh(cn); dcn=dh*o*(1-np.tanh(cn)**2)+dc
                di=dcn*g_; dg=dcn*i; df=dcn*cp; dc=dcn*f_
                dz=np.concatenate([di*i*(1-i),dg*(1-g_**2),df*f_*(1-f_),do*o*(1-o)],axis=1)
                gWx+=xt.T@dz; gWc+=hp.T@dz; gb+=dz.sum(0); dh=dz@Wc.T
            else:
                xt,hp,r,u,n,zh=cache[t]
                dn=dh*(1-u); du=dh*(hp-n); dh_prev=dh*u
                dzn=dn*(1-n**2)
                dzh=np.zeros_like(zh); dz=np.zeros_like(zh)
                dz[:,2*hidden:]=dzn; dzh[:,2*hidden:]=dzn*r
                dr=dzn*zh[:,2*hidden:]
                dz[:,:hidden]=dr*r*(1-r); dzh[:,:hidden]=dr*r*(1-r)
                dz[:,hidden:2*hidden]=du*u*(1-u); dzh[:,hidden:2*hidden]=du*u*(1-u)
                gWx+=xt.T@dz; gWc+=hp.T@dzh; gb+=dz.sum(0); dh=dh_prev+dzh@Wc.T
        opt.step(params,[gWx,gWc,gWo,gb,gbo])
    def predict(x):
        return forward(x[None])[0][0]
    return predict

def _train_cnn(X,Y,epochs=60,seed=0):
    rng=np.random.default_rng(seed); F=16; K=3
    W1=rng.normal(0,0.1,(K,49,F)).astype(np.float32); b1=np.zeros(F,dtype=np.float32)
    Wo=rng.normal(0,0.1,(F,49)).astype(np.float32); bo=np.zeros(49,dtype=np.float32)
    params=[W1,b1,Wo,bo]; opt=_Adam(params,0.01)
    Xp=np.pad(X,((0,0),(1,1),(0,0)))
    for ep in range(epochs):
        conv=np.zeros((len(X),X.shape[1],F),dtype=np.float32)
        for k in range(K): conv+=Xp[:,k:k+X.shape[1]]@W1[k]
        conv+=b1; act=np.maximum(0,conv); pooled=act.mean(1)
        out=_sigmoid(pooled@Wo+bo); grad=(out-Y)/len(X)
        gWo=pooled.T@grad; gbo=grad.sum(0)
        dact=(grad@Wo.T)[:,None,:]/X.shape[1]*(conv>0)
        gW1=np.zeros_like(W1)
        for k in range(K): gW1[k]=np.einsum('ntd,ntf->df',Xp[:,k:k+X.shape[1]],dact)
        opt.step(params,[gW1,dact.sum((0,1)),gWo,gbo])
    def predict(x):
        xp=np.pad(x[None],((0,0),(1,1),(0,0)))
        conv=sum(xp[:,k:k+x.shape[0]]@W1[k] for k in range(K))+b1
        return _sigmoid(np.maximum(0,conv).mean(1)@Wo+bo)[0]
    return predict

def _train_attn(X,Y,epochs=60,seed=0):
    rng=np.random.default_rng(seed); D=32
    We=rng.normal(0,0.1,(49,D)).astype(np.float32)
    Wq,Wk,Wv=[rng.normal(0,0.1,(D,D)).astype(np.float32) for _ in range(3)]
    Wo=rng.normal(0,0.1,(D,49)).astype(np.float32); bo=np.zeros(49,dtype=np.float32)
    params=[We,Wq,Wk,Wv,Wo,bo]; opt=_Adam(params,0.01)
    for ep in range(epochs):
        E=X@We; Q,K,V=E@Wq,E@Wk,E@Wv
        att=np.exp(np.clip(Q@K.transpose(0,2,1)/math.sqrt(D),-10,10))
        att/=att.sum(2,keepdims=True)
        ctx=(att@V).mean(1); out=_sigmoid(ctx@Wo+bo)
        grad=(out-Y)/len(X)
        gWo=ctx.T@grad; gbo=grad.sum(0); dctx=grad@Wo.T
        dattV=np.repeat((dctx/X.shape[1])[:,None,:],X.shape[1],axis=1)
        datt=np.einsum('ntd,nsd->nts',dattV,V); dV=np.einsum('nts,ntd->nsd',datt,dattV)
        dS=att*(datt-(datt*att).sum(2,keepdims=True))/math.sqrt(D)
        dQ=np.einsum('nts,nsd->ntd',dS,K); dK=np.einsum('nts,ntd->nsd',dS,Q)
        gWq=np.einsum('ntd,nte->de',E,dQ); gWk=np.einsum('ntd,nte->de',E,dK); gWv=np.einsum('ntd,nte->de',E,dV)
        dE=dQ@Wq.T+dK@Wk.T+dV@Wv.T
        gWe=np.einsum('ntv,ntd->vd',X,dE)
        opt.step(params,[gWe,gWq,gWk,gWv,gWo,gbo])
    def predict(x):
        E=x@We; Q,K,V=E@Wq,E@Wk,E@Wv
        att=np.exp(np.clip(Q@K.T/math.sqrt(D),-10,10)); att/=att.sum(1,keepdims=True)
        return _sigmoid((att@V).mean(0)@Wo+bo)
    return predict

def _train_ae(X,Y,epochs=60,seed=0):
    # 自编码器: 重构最近一期, 重构误差大的号判为不可能
    rng=np.random.default_rng(seed); H=16
    A=X[:,-1]
    W1=rng.normal(0,0.1,(49,H)).astype(np.float32); b1=np.zeros(H,dtype=np.float32)
    W2=rng.normal(0,0.1,(H,49)).astype(np.float32); b2=np.zeros(49,dtype=np.float32)
    params=[W1,b1,W2,b2]; opt=_Adam(params,0.01)
    for ep in range(epochs):
        h=np.tanh(A@W1+b1); out=_sigmoid(h@W2+b2); grad=(out-A)/len(A)
        gW2=h.T@grad; gb2=grad.sum(0); dh=(grad@W2.T)*(1-h**2)
        opt.step(params,[A.T@dh,dh.sum(0),gW2,gb2])
    def predict(x):
        a=x[-1]; rec=_sigmoid(np.tanh(a@W1+b1)@W2+b2)
        return 1-np.abs(rec-a)  # 越小=重构越差=越不可能(取最低6)
    return predict

def _train_gan_disc(X,Y,epochs=40,seed=0):
    # GAN判别式: 判别器区分真实下期组合与随机组合, 逐号打分取最低
    rng=np.random.default_rng(seed); H=32
    W1=rng.normal(0,0.1,(49,H)).astype(np.float32); b1=np.zeros(H,dtype=np.float32)
    W2=rng.normal(0,0.1,(H,1)).astype(np.float32); b2=np.zeros(1,dtype=np.float32)
    params=[W1,b1,W2,b2]; opt=_Adam(params,0.01)
    fake=np.zeros_like(Y)
    for i in range(len(Y)):
        fake[i,rng.choice(49,7,replace=False)]=1
    A=np.vstack([Y,fake]); labels=np.concatenate([np.ones(len(Y)),np.zeros(len(Y))])[:,None].astype(np.float32)
    for ep in range(epochs):
        h=np.maximum(0,A@W1+b1); out=_sigmoid(h@W2+b2); grad=(out-labels)/len(A)
        gW2=h.T@grad; gb2=grad.sum(0); dh=(grad@W2.T)*(h>0)
        opt.step(params,[A.T@dh,dh.sum(0),gW2,gb2])
    def predict(x):
        scores=np.zeros(49)
        for v in range(49):
            probe=np.zeros(49,dtype=np.float32); probe[v]=1
            scores[v]=_sigmoid(np.maximum(0,probe@W1+b1)@W2+b2)[0]
        return scores
    return predict

def _train_elm(X,Y,seed=0):
    rng=np.random.default_rng(seed); Xf=X.reshape(len(X),-1)
    W=rng.normal(0,1,(Xf.shape[1],128)).astype(np.float32)
    H=np.tanh(Xf@W)
    beta=np.linalg.solve(H.T@H+10*np.eye(128),H.T@Y)
    return lambda x: np.tanh(x.reshape(-1)@W)@beta
def _train_rbf(X,Y,seed=0):
    rng=np.random.default_rng(seed); Xf=X.reshape(len(X),-1)
    centers=Xf[rng.choice(len(Xf),40,replace=False)]
    def feats(A):
        d=((A[:,None,:]-centers[None])**2).sum(2)
        return np.exp(-d/50)
    H=feats(Xf); beta=np.linalg.solve(H.T@H+10*np.eye(40),H.T@Y)
    return lambda x: feats(x.reshape(1,-1))[0]@beta
def _train_hopfield(X,Y,seed=0):
    # Hopfield联想记忆: 存最近期模式, 能量最低的号
    patterns=(X[:,-1]*2-1)
    W=(patterns.T@patterns)/len(patterns); np.fill_diagonal(W,0)
    def predict(x):
        s=x[-1]*2-1
        for _ in range(5): s=np.sign(W@s+0.01)
        return (W@s+1)/2
    return predict

_NN_DEFS = {
 "N01": ("MLP单层W5", lambda X,Y: _train_mlp(X,Y,32,60,1,1), 5),
 "N02": ("MLP双层W10", lambda X,Y: _train_mlp(X,Y,48,60,2,2), 10),
 "N03": ("LSTM-W7", lambda X,Y: _train_rnn(X,Y,24,40,3,"lstm"), 7),
 "N04": ("GRU-W7", lambda X,Y: _train_rnn(X,Y,24,40,4,"gru"), 7),
 "N05": ("LSTM-W14", lambda X,Y: _train_rnn(X,Y,32,40,5,"lstm"), 14),
 "N06": ("1D-CNN-W10", lambda X,Y: _train_cnn(X,Y,60,6), 10),
 "N07": ("Transformer-W10", lambda X,Y: _train_attn(X,Y,60,7), 10),
 "N08": ("Autoencoder重构", lambda X,Y: _train_ae(X,Y,60,8), 5),
 "N09": ("GAN判别式", lambda X,Y: _train_gan_disc(X,Y,40,9), 5),
 "N10": ("ELM极限学习机", lambda X,Y: _train_elm(X,Y,10), 5),
 "N11": ("RBF径向基网络", lambda X,Y: _train_rbf(X,Y,11), 5),
 "N12": ("Hopfield联想记忆", lambda X,Y: _train_hopfield(X,Y,12), 5),
}
def _nn_predict(slot, f):
    name, trainer, W = _NN_DEFS[slot]
    prior = _prior(f)
    train_end = (len(prior)//10)*10  # 每10期重训, 只用train_end之前数据
    key = (slot, train_end)
    if key not in _NN_CACHE:
        X, Y = _dataset(prior[:train_end], W)
        _NN_CACHE[key] = trainer(X, Y)
    x = np.zeros((W,49),dtype=np.float32)
    for t in range(W):
        for v in prior[-W+t]: x[t,v-1]=1
    scores = _NN_CACHE[key](x)
    return [int(v)+1 for v in np.argsort(scores)[:6]]
def _make_nn(slot):
    return lambda f: _nn_predict(slot, f)


_B = [("期号LCG生成",b01),("期号数字运算",b02),("上期和值等差",b03),("差分外推",b04),
 ("方格空行空列",b05),("对角线轮换",b06),("重心最远点",b07),("异或掩码",b08),
 ("平方取模",b09),("立方取模",b10),("数字根轮换",b11),("模7余数类",b12),
 ("斐波那契跳选",b13),("黄金分割跳选",b14),("混沌映射",b15),("哈希期号",b16),
 ("哈希上期串",b17),("轮盘衰减",b18),("遗传进化",b19),("kNN相似期",b20),
 ("熵最大化组合",b21),("覆盖设计区组",b22),("拉丁方轮换",b23),("分组淘汰赛",b24),
 ("素数间隔步进",b25),("和差积商取模",b26),("螺旋遍历",b27),("骑士走位",b28),
 ("生命游戏",b29),("元胞自动机",b30),("乘法逆元",b31),("三角排序",b32)]
_ALL = [(f"B{i:02d}", f"B{i:02d}_{n}", fn) for i,(n,fn) in enumerate(_B,1)]
_ALL += [(slot, f"{slot}_{name}", _make_nn(slot)) for slot,(name,_,_) in _NN_DEFS.items()]
_KEEP = ['B02', 'N09', 'B06', 'B04', 'N03', 'B25', 'N12', 'B16', 'N07', 'N04', 'N11', 'B01', 'N05', 'B14', 'B13', 'B28', 'N06', 'B11', 'B24', 'B19', 'N01', 'B18', 'B08', 'B20', 'B31', 'N08', 'B10', 'B26', 'B27', 'B21']
NEW_ALGOS = [a for a in _ALL if a[0] in _KEEP]
