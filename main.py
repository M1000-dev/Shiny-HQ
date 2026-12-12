import argparse,json
from src.registry import Registry
from src.agents.core.service import Core
from src.providers.mock import MockProvider
from src.providers.ollama import OllamaProvider

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['list','demo','plan','specialist-demo'])
    parser.add_argument('--node',default='SHINY-01')
    parser.add_argument('--task')
    parser.add_argument('--web',choices=['allowed','forbidden','unspecified'],default='unspecified')
    parser.add_argument('--max-words',type=int,default=0)
    args=parser.parse_args(); r=Registry()
    if args.command=='list':
        for k,v in r.agents.items(): print(k,r.profile(k)['name'],v['status'])
        print(f'{len(r.departments)} departments / {len(r.agents)} profiles')
        return
    if args.command=='specialist-demo':
        from src.agents.specialist_demo import demo
        print('MODE: MOCK (no real inference)')
        print(json.dumps(demo(r),ensure_ascii=False,indent=2)); return
    if args.command=='demo':
        print('MODE: MOCK (no real inference)')
        plan={'mode':'multiagent','steps':[{'area':'research','depends_on':[]},{'area':'education','depends_on':[1]}],'max_words':200,'web_policy':'forbidden'}
        c=Core(r,MockProvider([{'area':'research'},plan]))
        task='Investiga documentos y prepara una guia, maximo 200 palabras, sin internet.'
        print(json.dumps(c.route(task),ensure_ascii=False)); print(json.dumps(c.plan(task,web='forbidden',max_words=200),indent=2)); return
    if not args.task: parser.error('--task es obligatorio para plan')
    node=r.nodes[args.node]
    if not node['enabled']: parser.error('Nodo deshabilitado')
    print('MODE: REAL / '+args.node)
    c=Core(r,OllamaProvider(node['url']))
    print(json.dumps(c.plan(args.task,web=args.web,max_words=args.max_words),ensure_ascii=False,indent=2))

if __name__=='__main__': main()
