"""Durable, branch-aware ancestry. Only persisted links establish a relationship."""
import json
import re

from src.tools.evidence import terms


def initialize(c):
    c.execute('''CREATE TABLE IF NOT EXISTS desktop_threads(
        job TEXT PRIMARY KEY REFERENCES dynamic_jobs(id), root TEXT NOT NULL REFERENCES dynamic_jobs(id),
        previous TEXT REFERENCES dynamic_jobs(id), depth INTEGER NOT NULL)''')
    c.execute('CREATE INDEX IF NOT EXISTS desktop_thread_root ON desktop_threads(root,depth)')
    # Reads only parent IDs, never materializes all historical replies in the GUI.
    rows = c.execute('''SELECT j.id, coalesce(l.parent, json_extract(j.options,'$.extend_from'), json_extract(j.options,'$.conversation[#-1].job')) AS parent
        FROM dynamic_jobs j LEFT JOIN desktop_links l ON l.child=j.id
        LEFT JOIN desktop_threads t ON t.job=j.id WHERE t.job IS NULL ORDER BY j.created,j.rowid''')
    for row in rows.fetchall():
        register(c, row['id'], row['parent'])


def register(c, job, previous):
    parent = c.execute('SELECT root,depth FROM desktop_threads WHERE job=?', (previous,)).fetchone()
    c.execute('INSERT OR IGNORE INTO desktop_threads VALUES(?,?,?,?)',
              (job, parent['root'] if parent else job, previous if parent else None, parent['depth']+1 if parent else 1))


def transcript(c, job):
    # Follow the selected branch only. Loading a sibling must never change its context.
    return c.execute('''WITH RECURSIVE path(job,previous,depth,distance) AS (
        SELECT job,previous,depth,0 FROM desktop_threads WHERE job=?
        UNION ALL SELECT t.job,t.previous,t.depth,p.distance+1 FROM desktop_threads t JOIN path p ON t.job=p.previous
        WHERE t.depth < p.depth AND p.distance < 39)
        SELECT j.id,j.request,j.status,json_extract(j.final,'$.deliverable') AS answer,p.depth
        FROM path p JOIN dynamic_jobs j ON j.id=p.job ORDER BY p.depth DESC LIMIT 40''',(job,)).fetchall()[::-1]


def excerpt(text, limit, query):
    if len(text) <= limit:
        return text
    # Retain whole formula/example lines near the middle when abridging a long reply.
    middle = []
    wanted = terms(query)
    for line in text[limit//3:-limit//3].splitlines()[1:-1]:
        if len(line) <= 240 and (terms(line) & wanted or re.search(r'\d\s*[,=×+\-]|\b(?:decisión|restricción|ejemplo)\b',line,re.I)):
            middle.append(line)
            if sum(map(len,middle)) >= limit//4:
                break
    insert = '\n[Contexto anterior abreviado]\n' + '\n'.join(middle) + '\n'
    side = (limit-len(insert))//2
    return text[:side]+insert+text[-side:]


def context(c, parent, query):
    rows = transcript(c, parent)
    if not rows or rows[-1]['status'] != 'reviewed_no_blockers' or not rows[-1]['answer']:
        raise ValueError('Solo se puede continuar un encargo completado')
    recent = [row for row in rows if row['answer'] and row['status']=='reviewed_no_blockers'][-2:]
    budget = max(2800, 5600 - len(query)//3)
    turns = []
    for row in reversed(recent):
        limit = min(2800, budget - (800 if len(recent)>1 and not turns else 0))
        answer = excerpt(row['answer'], limit, query)
        turns.append({'job':row['id'], 'request':excerpt(row['request'],1200,query), 'answer':answer})
        budget -= len(answer)
    return turns[::-1]
