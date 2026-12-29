import sys,re,json
sys.path.insert(0,'scripts')
import verificar_cursos as v
import proponer_cursos as p
xml=p.bajar('https://www.edx.org/sitemap.xml')
L=sorted(set(re.findall(r'<loc>\s*(.*?)\s*</loc>',xml)))
K=r'marketing|social-media|branding|brand-|seo-|advertising|publicidad|consumidor|consumer|storytelling|comunicacion|sostenib|sustentab|sustainab|circular|climate|climatic|ambient|esg|inteligencia-artificial|ia-|ai-for|generative|generativa|e-commerce|ecommerce|negocios-digitales|transformacion-digital'
C=[u for u in L if re.search(r'\.org/learn/[^/]+/[^/]+$',u) and re.search(K,u.split('/')[-1]) and 'codesignal' not in u]
print('##EDX',len(L),len([u for u in L if '/learn/' in u]),'cand',len(C),'es-url',sum('/es/' in u for u in L))
n=0
for u in C[:420]:
    f,fi,e=p.pagina(u,'edx.org')
    if e: print('ERR',e,u); continue
    c=[d for d in v.objetos(f.jsonld) if v.es_curso(d) and 'isAccessibleForFree' in d]
    if not c: print('SIN',u); continue
    c=c[0]; t=v.texto(' '.join(f.partes[:220]))
    ofe=[(o.get('category'),o.get('price')) for o in c.get('offers',[]) if isinstance(o,dict)]
    print('E|',c.get('isAccessibleForFree'),'|',c.get('inLanguage'),'|',c.get('educationalLevel'),'|',ofe,'|',c.get('timeRequired'),'|arch' if v.hay(t,v.ARCHIVADO) else '|','|',v.nombre(c.get('provider')),'|',c.get('name'),'|',u.split('/learn/')[1])
    n+=1
    if n==1: print(json.dumps(c,ensure_ascii=False)[:2500])
print('##OPENAI')
h=p.bajar('https://academy.openai.com/pages/courses')
for u in sorted(set(re.findall(r'https://academy\.openai\.com/public/courses/[\w-]+',h))):
    f,fi,e=p.pagina(u,'academy.openai.com')
    print(u,e,f and (f.titulos[:2],f.meta.get('og:title'),(f.meta.get('description') or '')[:200],'TXT',' | '.join(f.partes)[:900]))
