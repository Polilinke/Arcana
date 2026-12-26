import tempfile,unittest
from pathlib import Path
from memory.store import MemoryStore
from memory.intelligence import MemoryIntelligence
from memory.knowledge import KnowledgeLibrary
class BrainPhaseOneTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.db=str(Path(self.tmp.name)/"arcana.db");self.store=MemoryStore(self.db);self.brain=MemoryIntelligence(self.store)
 def tearDown(self):self.store.close();self.tmp.cleanup()
 def test_categories_and_duplicate_detection(self):
  self.store.remember("I enjoy playing piano every week","user");self.store.remember("I enjoy playing piano every week!","user");self.brain=MemoryIntelligence(self.store)
  self.assertEqual(self.brain.list_memories()[0]["category"],"music");self.assertTrue(self.brain.duplicates())
 def test_cross_conversation_recall(self):
  cid=self.store.create_conversation("Biology revision");self.store.add_message("user","Explain the structure of a paramecium",cid)
  self.assertEqual(self.brain.search_conversations("paramecium")[0]["title"],"Biology revision")
 def test_knowledge_text_import_and_search(self):
  lib=KnowledgeLibrary(self.db);result=lib.add("biology.md",b"Paramecium is a unicellular organism that uses cilia for movement and feeding.")
  self.assertFalse(result["duplicate"]);self.assertIn("Paramecium",lib.search("cilia feeding")[0]["text"]);self.assertTrue(lib.delete(result["id"]));lib.close()
 def test_summary_persistence(self):
  cid=self.store.create_conversation("Test");self.brain.save_summary(cid,"A concise summary.",4);self.assertEqual(self.brain.summaries()[0]["summary"],"A concise summary.")
if __name__=="__main__":unittest.main()
