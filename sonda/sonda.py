import sys,re,json
sys.path.insert(0,'scripts')
import verificar_cursos as v
from urllib.request import Request,urlopen
def get(u,n=6_000_000):
    try:
        with urlopen(Request(u,headers={"User-Agent":v.AGENTE,"Accept":"*/*","Accept-Language":"es"}),timeout=40) as r:
            return r.status,r.geturl(),r.read(n).decode('utf-8','replace')
    except Exception as e: return getattr(e,'code',type(e).__name__),u,''
def locs(u): return re.findall(r'<loc>\s*(.*?)\s*</loc>',get(u)[2])
def ver(u,n=2500):
    s,f,t=get(u); p=v.Ficha(); p.feed(t)
    print('\n=====',u,s,f,len(t),'robots',v.permiso_robots(u)); print('H1',p.titulos[:3],'META',{k:x[:250] for k,x in p.meta.items() if k in('description','og:title','og:description','og:locale')})
    print('LD',json.dumps(p.jsonld,ensure_ascii=False)[:900]); print('TXT',' | '.join(p.partes)[:n]); return t
b=[x for x in locs('https://knowledge.iadb.org/sitemap.xml') if '/es/curso/' in x]; print('BID',len(b)); print('\n'.join(b))
s=[x for x in locs('https://www.santanderopenacademy.com/sitemap.xml') if re.search(r'\.com/es/courses/',x)]; print('SAN',len(s)); print('\n'.join(s))
h=[x for x in locs('https://academy.hubspot.com/sitemap.xml') if '/es/courses' in x]; print('HUB',len(h)); print('\n'.join(h))
ver('https://knowledge.iadb.org/es/curso/educacion-sobre-el-cambio-climatico',3000)
ver(next(x for x in b if 'inteligencia-artificial' in x or 'viviendas-verdes' in x),3000)
for k in ['digital-marketing','copilot','sustainab','ai-']:
    c=[x for x in s if k in x]
    if c: ver(c[0],2500)
t=get('https://elearning.fao.org/course/index.php?lang=es')[2]
cats=re.findall(r'href="(https://elearning.fao.org/course/index.php\?categoryid=\d+)"[^>]*>(.*?)</a>',t,re.S); print('FAO',[(a,re.sub('<.*?>','',x).strip()) for a,x in cats])
ver('https://elearning.fao.org/course/view.php?id=1500&lang=es'); 
