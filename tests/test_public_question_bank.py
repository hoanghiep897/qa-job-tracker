"""Verify the public bank covers the initial Sheet skills and remains separate from personal storage."""
import html.parser
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
class ScriptParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.active=False
        self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag=="script": self.active=True
    def handle_endtag(self,tag):
        if tag=="script": self.active=False
    def handle_data(self,value):
        if self.active: self.parts.append(value)

class PublicBankTests(unittest.TestCase):
    def test_bank_schema_and_coverage(self):
        bank=json.loads((ROOT/"data/question-bank.json").read_text(encoding="utf-8"))
        rows=bank["questions"]
        self.assertEqual(bank["version"],1)
        self.assertGreaterEqual(len(rows),301)
        self.assertEqual(len({q["id"] for q in rows}),len(rows))
        by_skill={}
        for q in rows:
            self.assertTrue(q["question"].strip() and q["answer"].strip())
            if q.get("sourceType") == "manager":
                self.assertNotIn("source",q)
                self.assertTrue(q["section"])
                continue
            self.assertTrue(q["source"].startswith("https://"))
            self.assertIn(q["difficulty"],["Kiến thức chung","Nền tảng","Thực hành","Nâng cao"])
            by_skill.setdefault(q["skill"],[]).append(q)
        manager=[q for q in rows if q.get("sourceType")=="manager"]
        self.assertEqual(len(manager),57)
        self.assertEqual([q["ordinal"] for q in manager],list(range(1,58)))
        self.assertEqual(sorted({q["sectionOrder"] for q in manager}),list(range(1,13)))
        self.assertEqual(len([q for q in rows if q.get("sourceType")!="manager"]),301)
        self.assertGreaterEqual(len(by_skill),43)
        for skill,items in by_skill.items():
            self.assertGreaterEqual(len(items),7,skill)
            for level in ["1 năm","2 năm","3 năm","4 năm","5 năm","6 năm","Trên 5 năm","Entry Level","Intermediate","Expert"]:
                self.assertGreaterEqual(sum(level in q["levels"] for q in items),5,(skill,level))
    def test_actual_js_shared_bank_scope_search_and_copy(self):
        parser=ScriptParser()
        parser.feed((ROOT/"index.html").read_text(encoding="utf-8"))
        script="\n".join(parser.parts)
        marker='\npopulate();render();$("#dataStatus").textContent="Đang tải dữ liệu Google Sheet…";\nasync function loadPublishedJobs()'
        self.assertIn(marker,script)
        script=script.split(marker,1)[0]
        harness=r"""
const vm=require("node:vm"),fs=require("node:fs");
class Element{
 constructor(tag="div"){this.tagName=tag;this.children=[];this.attributes={};this.listeners={};this.style={};this.dataset={};this.textContent="";this.value="";this.checked=false;}
 append(...x){this.children.push(...x)}
 replaceChildren(...x){this.children=[...x];this.textContent=""}
 add(x){this.children.push(x)}
 addEventListener(n,f){this.listeners[n]=f}
 setAttribute(n,v){this.attributes[n]=v}
 focus(){} blur(){}
}
const nodes={},get=s=>nodes[s]||(nodes[s]=new Element());
const document={querySelector:get,querySelectorAll:()=>[],createElement:t=>new Element(t)};
const store={};const localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>{store[k]=v}};
const bank=fs.readFileSync(process.argv[2],"utf8");
const ctx=vm.createContext({document,localStorage,console,Date,Intl,URL,Blob,Option:class{},bank,confirm:()=>true});
vm.runInContext(process.argv[1],ctx);
vm.runInContext([
 'function assert(ok,msg){if(!ok)throw Error(msg)}',
 'defaultQuestions=parseDefaultBank(bank);bankLoadState="ready";',
 'assert(defaultQuestions.length>=301&&questions.length===0,"Shared bank separate from personal storage");',
 'all=[{experience_text:"5 năm",skills:["SQL/Database","Playwright"]}];',
 '$("#targetExperience").value="5";$("#questionScope").value="cohort";setUpskillMode("questions");',
 'assert($("#questionTitle").textContent.includes("15 câu"),"Original and supplied SQL questions included");',
 'assert($("#questionList").children.length===2,"Two skill groups");',
 'assert(!$("#questionList").children[0].open,"Groups collapsed by default");',
 '$("#questionSkillFilter").value="sql/database";renderQuestions();',
 'assert($("#questionList").children.length===1&&$("#questionList").children[0].open,"Filter expands skill");',
 'const shared=defaultQuestions.find(q=>q.skill==="SQL/Database");',
 'const card=questionItem(shared);assert(card.children[3].href.startsWith("https://"),"Source link");',
 'card.children[4].children[0].listeners.click();assert(!$("#questionForm").hidden&&editingQuestionId===null,"Copy opens personal form");',
 'saveQuestion({preventDefault(){}});assert(questions.length===1&&defaultQuestions.length>=301,"Saving copy never changes public bank");',
 'assert(parseQuestionFile(localStorage.getItem(Q_KEY)).length===1,"Only personal copy in storage");',
 '$("#questionScope").value="all";$("#questionSkillFilter").value="";renderQuestions();',
 'assert($("#questionTitle").textContent.includes("Toàn bộ kho"),"All skills scope");',
 'assert($("#questionList").children.length>=43,"All skills accessible");',
 'assert($("#questionLibraryList").children.length===0,"No duplicated public archive");',
 '$("#questionSearch").value="INNER JOIN";renderQuestions();assert($("#questionList").children.length>=1,"Search includes public answers");',
 '$("#questionSearch").value="";$("#questionScope").value="manager";$("#questionSkillFilter").value="";$("#targetExperience").value="1";renderQuestions();',
 'assert($("#questionTitle").textContent.includes("57 câu")&&$("#questionList").children.length===12,"All supplied questions independent of JD cohort");',
 'assert($("#questionList").children[0].children[0].textContent.startsWith("1. Tổng quan"),"Original section ordering");',
 'assert($("#questionList").children[11].children[0].textContent.startsWith("12. Case-based"),"Last section");',
 '$("#questionSkillFilter").value="5";renderQuestions();assert($("#questionList").children.length===1&&$("#questionList").children[0].children.length===7,"Six API questions grouped");',
 '$("#questionSearch").value="idempotency";renderQuestions();assert($("#questionList").children[0].children.length>=2,"Search supplied answers");',
 'const supplied=defaultQuestions.find(q=>q.id==="manager_manual_001");assert(!supplied.source&&supplied.sourceType==="manager","Provenance without internal URL");'
].join("\n"),ctx);
"""
        result=subprocess.run(["node","-e",harness,script,str(ROOT/"data/question-bank.json")],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

if __name__=="__main__":
    unittest.main()
