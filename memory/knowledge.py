"""Local document library with bounded extraction and ranked passage retrieval."""
from __future__ import annotations
import hashlib,re,sqlite3
from pathlib import Path
_WORDS=re.compile(r"[a-z0-9]{2,}")
_STOP={"the","and","for","with","that","this","from","have","your","you","are","was","were","what","when","where","which","would","could","should","about","into","then","than","them","they","their","there","here","how","why","who","can","did","does"}
def _terms(text):return {w for w in _WORDS.findall(text.lower()) if w not in _STOP}
class KnowledgeLibrary:
 MAX_FILE_BYTES=15*1024*1024; MAX_TEXT_CHARS=2_000_000; CHUNK=1100; OVERLAP=140
 def __init__(self,db_path):
  self.db=sqlite3.connect(str(db_path),check_same_thread=False); self.db.row_factory=sqlite3.Row
  self.db.executescript("""CREATE TABLE IF NOT EXISTS knowledge_documents(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,sha256 TEXT NOT NULL UNIQUE,mime TEXT NOT NULL,characters INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
  CREATE TABLE IF NOT EXISTS knowledge_chunks(id INTEGER PRIMARY KEY AUTOINCREMENT,document_id INTEGER NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,ordinal INTEGER NOT NULL,content TEXT NOT NULL);
  CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_document ON knowledge_chunks(document_id,ordinal);"""); self.db.commit()
 def _extract(self,name,data):
  suffix=Path(name).suffix.lower()
  if suffix in (".txt",".md",".markdown",".csv",".log"):return data.decode("utf-8-sig",errors="replace")
  if suffix==".pdf":
   try:
    from pypdf import PdfReader
    import io
    reader=PdfReader(io.BytesIO(data))
    if len(reader.pages)>250:raise ValueError("PDF exceeds the 250-page limit.")
    return "\n".join(page.extract_text() or "" for page in reader.pages)
   except ImportError as exc:raise ValueError("PDF support unavailable: install pypdf and restart Arcana.") from exc
  raise ValueError("Supported formats: PDF, TXT, Markdown, CSV and LOG.")
 def add(self,name,data):
  if not name or len(name)>240:raise ValueError("Invalid document name.")
  if len(data)>self.MAX_FILE_BYTES:raise ValueError("Document exceeds the 15 MB limit.")
  text="\n".join(line.rstrip() for line in self._extract(name,data)[:self.MAX_TEXT_CHARS].splitlines()).strip()
  if len(text)<20:raise ValueError("No usable text was found in this document.")
  digest=hashlib.sha256(data).hexdigest()
  cur=self.db.execute("INSERT OR IGNORE INTO knowledge_documents(name,sha256,mime,characters) VALUES(?,?,?,?)",(Path(name).name,digest,Path(name).suffix.lower(),len(text)))
  if cur.rowcount==0:return {"duplicate":True,"id":self.db.execute("SELECT id FROM knowledge_documents WHERE sha256=?",(digest,)).fetchone()["id"]}
  doc_id=cur.lastrowid; start=0; ordinal=0
  while start<len(text):
   chunk=text[start:start+self.CHUNK]
   if chunk.strip():self.db.execute("INSERT INTO knowledge_chunks(document_id,ordinal,content) VALUES(?,?,?)",(doc_id,ordinal,chunk))
   start+=self.CHUNK-self.OVERLAP; ordinal+=1
  self.db.commit(); return {"duplicate":False,"id":doc_id,"characters":len(text)}
 def list(self):
  return [dict(r) for r in self.db.execute("SELECT d.id,d.name,d.mime,d.characters,d.created_at,COUNT(c.id) chunks FROM knowledge_documents d LEFT JOIN knowledge_chunks c ON c.document_id=d.id GROUP BY d.id ORDER BY d.created_at DESC,d.id DESC")]
 def delete(self,doc_id):
  self.db.execute("DELETE FROM knowledge_chunks WHERE document_id=?",(doc_id,)); cur=self.db.execute("DELETE FROM knowledge_documents WHERE id=?",(doc_id,)); self.db.commit(); return cur.rowcount>0
 def search(self,query,limit=5):
  q=_terms(query)
  if not q:return []
  rows=self.db.execute("SELECT c.id,c.document_id,c.ordinal,c.content,d.name FROM knowledge_chunks c JOIN knowledge_documents d ON d.id=c.document_id").fetchall()
  scored=[]
  for row in rows:
   w=_terms(row["content"]); overlap=len(q&w)
   if overlap:
    score=overlap*2+sum(1/(1+sum(t in _terms(r["content"]) for r in rows)) for t in q&w)
    scored.append((score,dict(row)))
  scored.sort(key=lambda x:x[0],reverse=True)
  return [{"kind":"document","document_id":r["document_id"],"document":r["name"],"chunk_id":r["id"],"ordinal":r["ordinal"],"score":round(s,3),"text":r["content"]} for s,r in scored[:max(1,min(limit,10))]]
 def close(self):self.db.close()
