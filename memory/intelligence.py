"""Memory enrichment and cross-conversation recall, using local SQLite only."""
from __future__ import annotations
import re
from difflib import SequenceMatcher
_WORDS=re.compile(r"[a-z0-9]{2,}")
_STOP={"the","and","for","with","that","this","from","have","your","you","are","was","were","what","when","where","which","would","could","should","about","into","then","than","them","they","their","there","here","how","why","who","can","did","does","not","but","like","just"}
def terms(text): return {w for w in _WORDS.findall(text.lower()) if w not in _STOP}
def category_for(text,tags=""):
 v=(text+" "+tags).lower()
 for name,words in {"preferences":("prefer","favourite","favorite","like","dislike","enjoy"),"learning":("study","school","exam","biology","math","science","learn","chapter"),"projects":("project","arcana","winterfall","resona","repository","app","build"),"music":("piano","music","song","album","playlist","instrument"),"workflows":("routine","workflow","remind","schedule","task")}.items():
  if any(w in v for w in words): return name
 return "general"
class MemoryIntelligence:
 def __init__(self,store):
  self.store=store
  with store._lock:
   store.connection.executescript("""
   CREATE TABLE IF NOT EXISTS memory_metadata(memory_id INTEGER PRIMARY KEY REFERENCES memories(id) ON DELETE CASCADE,category TEXT NOT NULL DEFAULT 'general',importance INTEGER NOT NULL DEFAULT 3 CHECK(importance BETWEEN 1 AND 5),updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,expires_at TEXT);
   CREATE TABLE IF NOT EXISTS conversation_summaries(conversation_id INTEGER PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE,summary TEXT NOT NULL,message_count INTEGER NOT NULL DEFAULT 0,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
   CREATE INDEX IF NOT EXISTS idx_memory_metadata_category ON memory_metadata(category);
   """)
   for row in store.connection.execute("SELECT id,content,tags FROM memories").fetchall():
    store.connection.execute("INSERT OR IGNORE INTO memory_metadata(memory_id,category) VALUES(?,?)",(row["id"],category_for(row["content"],row["tags"])))
   store.connection.commit()
 def list_memories(self,query="",category=None,limit=200):
  base=self.store.search_memories(query,max(1,min(int(limit),500)))
  ids=[m.id for m in base]
  with self.store._lock:
   if ids:
    marks=",".join("?" for _ in ids); rows=self.store.connection.execute(f"SELECT id,content,created_at,tags,source FROM memories WHERE id IN ({marks})",ids).fetchall()
   else: rows=self.store.connection.execute("SELECT id,content,created_at,tags,source FROM memories ORDER BY id DESC LIMIT ?",(max(1,min(int(limit),500)),)).fetchall()
   result=[]
   for row in rows:
    meta=self.store.connection.execute("SELECT category,importance,updated_at,expires_at FROM memory_metadata WHERE memory_id=?",(row["id"],)).fetchone()
    item=dict(row); item.update(dict(meta) if meta else {"category":category_for(row["content"],row["tags"]),"importance":3})
    if not category or item["category"]==category: result.append(item)
  return result[:limit]
 def enrich(self,memory_id,category=None,importance=None,expires_at=None):
  with self.store._lock:
   row=self.store.connection.execute("SELECT content,tags FROM memories WHERE id=?",(memory_id,)).fetchone()
   if not row:return False
   self.store.connection.execute("""INSERT INTO memory_metadata(memory_id,category,importance,expires_at) VALUES(?,?,?,?)
   ON CONFLICT(memory_id) DO UPDATE SET category=excluded.category,importance=excluded.importance,expires_at=excluded.expires_at,updated_at=CURRENT_TIMESTAMP""",(memory_id,category or category_for(row["content"],row["tags"]),max(1,min(5,int(importance or 3))),expires_at))
   self.store.connection.commit()
  return True
 def duplicates(self,threshold=.88):
  with self.store._lock: rows=self.store.connection.execute("SELECT id,content FROM memories ORDER BY id").fetchall()
  found=[]
  for i,a in enumerate(rows):
   for b in rows[i+1:]:
    ratio=SequenceMatcher(None,a["content"].lower(),b["content"].lower()).ratio()
    x,y=terms(a["content"]),terms(b["content"]); overlap=len(x&y)/max(1,len(x|y))
    if ratio>=threshold or overlap>=.82: found.append({"keep_id":a["id"],"duplicate_id":b["id"],"keep":a["content"],"duplicate":b["content"],"similarity":round(max(ratio,overlap),3)})
  return found
 def merge(self,keep_id,duplicate_id):
  if keep_id==duplicate_id:return False
  with self.store._lock:
   if not self.store.connection.execute("SELECT 1 FROM memories WHERE id=?",(keep_id,)).fetchone():return False
   cur=self.store.connection.execute("DELETE FROM memories WHERE id=?",(duplicate_id,)); self.store.connection.commit()
  return cur.rowcount>0
 def search_conversations(self,query,limit=8):
  q=terms(query)
  if not q:return []
  with self.store._lock: rows=self.store.connection.execute("""SELECT m.id,m.conversation_id,c.title,m.role,m.content,m.created_at FROM messages m JOIN conversations c ON c.id=m.conversation_id ORDER BY m.id DESC LIMIT 5000""").fetchall()
  scored=[]
  for row in rows:
   w=terms(row["content"]); overlap=len(q&w)
   if overlap: scored.append((overlap*4+(2 if query.lower() in row["content"].lower() else 0),dict(row)))
  scored.sort(key=lambda x:(x[0],x[1]["id"]),reverse=True)
  return [{"kind":"conversation","score":s,**r} for s,r in scored[:max(1,min(limit,20))]]
 def save_summary(self,cid,summary,count):
  with self.store._lock:
   self.store.connection.execute("""INSERT INTO conversation_summaries(conversation_id,summary,message_count) VALUES(?,?,?)
   ON CONFLICT(conversation_id) DO UPDATE SET summary=excluded.summary,message_count=excluded.message_count,updated_at=CURRENT_TIMESTAMP""",(cid,summary[:6000],count)); self.store.connection.commit()
 def summaries(self):
  with self.store._lock: rows=self.store.connection.execute("SELECT s.conversation_id,s.summary,s.message_count,s.updated_at,c.title FROM conversation_summaries s JOIN conversations c ON c.id=s.conversation_id ORDER BY s.updated_at DESC").fetchall()
  return [dict(r) for r in rows]
