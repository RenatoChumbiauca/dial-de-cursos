import sys,re,json
sys.path.insert(0,'scripts')
import verificar_cursos as v
import proponer_cursos as p
from urllib.request import Request,urlopen
def get(u,n=20_000_000):
    try:
        with urlopen(Request(u,headers={"User-Agent":v.AGENTE,"Accept":"*/*","Accept-Language":"es"}),timeout=40) as r: return r.status,r.geturl(),r.read(n).decode('utf-8','replace')
    except Exception as e: return getattr(e,'code',type(e).__name__),u,''
def ver(u,n=1800,pat=r'course|curso|learn'):
    s,f,t=get(u); x=v.Ficha(); x.feed(t)
    print('\n=====',u,s,f,len(t),'robots',v.permiso_robots(u)); print('H1',x.titulos[:3],'META',{k:z[:250] for k,z in x.meta.items() if k in('description','og:title')})
    print('LD',json.dumps(x.jsonld,ensure_ascii=False)[:1500]); print('TXT',' | '.join(x.partes)[:n])
    h=sorted({y for y in re.findall(r'href="([^"#]+)"',t) if re.search(pat,y)}); print('LINKS',len(h),h[:60]); return t
print('##BID')
b=sorted({u for u in re.findall(r'<loc>\s*(.*?)\s*</loc>',p.bajar('https://knowledge.iadb.org/sitemap.xml')) if '/es/curso/' in u})
for u in b:
    f,fi,e=p.pagina(u,'knowledge.iadb.org')
    if e: print('ERR',e,u); continue
    c=v.texto(' '.join(f.partes)); m=re.search(r'costo\s*:\s*(.{0,22})',c)
    g=bool(re.search(r'costo\s*:\s*gratuito',c)); a='abierto ahora' in c; 
    if g and a and 'inscripcion abierta' in c: print('OK',v.limpiar(' '.join(f.titulos)),'| tema',p.tema_de(' '.join(f.titulos),f.meta.get('description',''),p.TEMAS),'| esp',bool(re.search(r'disponible en\s*:.{0,40}espanol',c)),'|',(f.meta.get('description') or '')[:170],'|',u.split('/')[-1])
    else: print('NO',m[1] if m else None,a,u.split('/')[-1])
print('##OTROS')
ver('https://academy.openai.com/pages/courses',3500)
ver('https://course.elementsofai.com/es'); ver('https://www.elementsofai.com/es',3500)
for u in ['https://skillsbuild.org/sitemap.xml','https://academy.openai.com/sitemap.xml','https://www.edx.org/sitemap.xml']:
    s,f,t=get(u); L=re.findall(r'<loc>\s*(.*?)\s*</loc>',t); print('\nMAPA',u,s,len(L),L[:40])
ver('https://skillsbuild.org/es/adult-learners/explore-learning'); ver('https://skillsbuild.org/es/college-students/course-catalog'); ver('https://skillsbuild.org/es',300,'.')
t=ver('https://www.edx.org/learn/artificial-intelligence/google-google-ai-for-anyone',2500)
for k in ['audit','Audit','isAccessibleForFree','"price"','inLanguage']:
    for m in list(re.finditer(k,t))[:4]: print(k,'>>',t[max(0,m.start()-90):m.end()+130].replace('\n',' '))
for q in ['marketing','sustainability','marketing/spanish']: ver('https://www.edx.org/learn/'+q,600)
