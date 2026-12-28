"""Differences against Raptor 3 when everything uncertain changes at once. Common errors move both engines."""
from . import system as S
import numpy as np
from concurrent.futures import ProcessPoolExecutor
def one(seed):
    r=np.random.default_rng(seed); u=lambda a,b:r.uniform(a,b)
    S.KW=u(290,340);S.LSTAR=u(.7,1.2);S.MU=1.078e-4*u(.8,1.25);S.TILE_LOSS=u(.0010,.0035);S.HEAD_FLAT=u(.42,.65);S.HEAD_UP=u(.95,1.3);S.SIG=u(400e6,600e6)
    B=S.calibrate(); fr=u(.8,1.4); ex=u(.6,2.); lip=u(.0015,.003); film=u(-1.5,.7)    # seconds lost or gained by the film in small cells
    out=[]
    for de in (1.3,S.DE_OUTER):
        cr=8 if de==1.3 else 8
        o=S.engine('tile',19 if de==1.3 else 20,344e5,1.,cr,(.0006,.0006),de=de,lip=lip)
        isp=o['isp']+film-(fr-1)*(o['fric']-B['fric'])*o['isp']; m=o['mass']+(ex-1)*(o['duct']+o['frame'])
        out.append((.7228*(isp-B['isp'])-.1033*33*(m-1525)/1e3,o['L'],o['L_up'],o['Tw'],m,isp-B['isp'],o['ispsl']+film-(fr-1)*(o['fric']-B['fric'])*o['isp']-B['ispsl']))
    a,b=out
    return *a,(13*a[0]+20*b[0])/33,b[1],b[2],b[3],b[4],b[5],b[6]
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: R=np.array(list(ex.map(one,range(600),chunksize=10)))
    n=['disc payload t','L flat','L upright','Tw','mass','dIsp vac','dIsp sl','with 20 wedges payload','wedge L','wedge L up','wedge Tw','wedge mass','wedge dIsp','wedge dIsp sl']
    for i,k in enumerate(n): print(f'{k:24s}',np.round(np.percentile(R[:,i],[2.5,50,97.5]),2),'share>0 %.2f'%(R[:,i]>0).mean() if 'payload' in k else '')
