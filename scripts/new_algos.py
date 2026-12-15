#!/usr/bin/env python3
"""12种真神经网络方案池（用户2026-12-16凌晨亲令：只保留12种真神经网络）。

B系列数学变换算法全部去掉（30种版备份 new_algos_nn30.py，A01-A44版备份 new_algos_old.py）。
只保留N01-N12：MLP单/双层、LSTM-W7/W14、GRU、1D-CNN、Transformer、Autoencoder、
GAN判别式、ELM、RBF、Hopfield。numpy手写、每10期滚动重训、只用开奖前数据，
输入最近W期one-hot，输出49号出现概率取最低6个。函数吃特征dict（race.py补充_prior），返回6个号码。
"""

import math
import numpy as np
def _prior(f): return f.get("_prior") or []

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


NEW_ALGOS = [(slot, f"{slot}_{name}", _make_nn(slot)) for slot, (name, _, _) in _NN_DEFS.items()]
