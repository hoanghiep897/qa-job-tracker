"""Regression coverage for skill bands, cohort matrix and the local question bank."""
import html.parser
import subprocess
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class Parser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.active=False
        self.parts=[]
    def handle_starttag(self, tag, attrs):
        if tag=="script": self.active=True
    def handle_endtag(self, tag):
        if tag=="script": self.active=False
    def handle_data(self, value):
        if self.active: self.parts.append(value)

class UpskillQuestionsTests(unittest.TestCase):
    def test_ui_structure(self):
        html=(ROOT/"index.html").read_text(encoding="utf-8")
        for key in ("upskill-skills","upskill-gap","upskill-questions","skillOverviewGroups","skillMatrix","compareGrowth","questionForm","questionSearch","questionExport","questionImport","questionLibraryList"):
            self.assertEqual(html.count('id="'+key+'"'),1)
        self.assertNotIn("const listed=ranking.slice(0,25)",html)
        self.assertIn('id="upskill-gap" hidden',html)
        self.assertIn('id="upskill-questions" class="card section" hidden',html)
        self.assertIn('const Q_KEY="qa_job_tracker_question_bank_v1"',html)

    def test_actual_js_skill_bands_matrix_and_question_crud(self):
        parser=Parser()
        parser.feed((ROOT/"index.html").read_text(encoding="utf-8"))
        script="\n".join(parser.parts)
        marker='\npopulate();render();$("#dataStatus").textContent="Đang tải dữ liệu Google Sheet…";\nasync function loadPublishedJobs()'
        self.assertIn(marker,script)
        script=script.split(marker,1)[0]
        harness=r"""
const vm=require("node:vm");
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
const store={};
const localStorage={getItem:k=>store[k]||null,setItem:(k,v)=>{store[k]=v}};
const ctx=vm.createContext({document,localStorage,console,Date,Intl,URL,Blob,Option:class{},confirm:()=>true});
vm.runInContext(process.argv[1],ctx);
const test=[
'function assert(ok,msg){if(!ok)throw Error(msg)}',
'const many=Array.from({length:28},(_,i)=>"Skill "+i);',
'all=[{experience_text:"5 năm",skills:[...many,"SQL/Database","API test"]},{experience_text:"5 năm",skills:["SQL/Database"]},{experience_text:"3 năm",skills:["SQL/Database","Playwright"]},{experience_text:"Trên 5 năm",skills:["Only over5"]}];',
'$("#targetExperience").value="5";renderUpskill();',
'assert($("#skillOverviewSummary").textContent.includes("30 kỹ năng"),"All 30 skills");',
'assert($("#skillOverviewGroups").children.flatMap(x=>x.children.slice(1)).length===30,"No top 25 truncation");',
'assert(skillBand(7,10)===0&&skillBand(4,10)===1&&skillBand(3,10)===2,"Band thresholds");',
'assert($("#matrixHead5").textContent==="5 năm · 2 JD*","Small sample header");',
'const matrix=$("#matrixRows").children;',
'const sql=matrix.find(row=>row.children[0].textContent==="SQL/Database");',
'assert(sql.children[3].textContent==="100%"&&sql.children[5].textContent==="100%"&&sql.children[6].textContent==="—","Counts and missing group distinguished");',
'assert(!matrix.some(row=>row.children[0].textContent==="Only over5"),"Over5 not included");',
'setUpskillMode("questions");assert($("#upskill-skills").hidden&&!$("#upskill-questions").hidden,"Separate mode");',
'assert(questions.length===0,"No automatic sample seed");',
'openQuestionForm();$("#questionSkill").value="sql/database";$("#questionText").value="What is SQL?";$("#questionAnswer").value="A query language.";$("#qLevel2").checked=true;saveQuestion({preventDefault(){}});',
'assert(questions.length===1&&questions[0].levels.includes("3 năm")&&questions[0].levels.includes("5 năm"),"Save multiple levels");',
'assert(parseQuestionFile(localStorage.getItem(Q_KEY)).length===1,"Persisted");',
'assert($("#questionTitle").textContent.includes("1 câu"),"Question count");',
'const first=questions[0];openQuestionForm(first);$("#questionAnswer").value="Edited answer";saveQuestion({preventDefault(){}});',
'assert(questions.length===1&&questions[0].id===first.id&&questions[0].answer==="Edited answer","Edit without duplicate");',
'assert(questionsForTarget(questions,"5 năm",targetSkillData().ranking,"sql/database","edited").length===1,"Search answer");',
'assert(questionsForTarget(questions,"6 năm",targetSkillData().ranking).length===0,"Filter by level");',
'assert(questionsForTarget(questions,"5 năm",[]).length===0,"Skill must exist in target cohort");',
'let failed=false;try{parseQuestionFile(JSON.stringify([first,first]))}catch(e){failed=true}assert(failed,"Reject duplicate imported IDs");',
'failed=false;try{parseQuestionFile(JSON.stringify([{...first,levels:["9 năm"]}]))}catch(e){failed=true}assert(failed,"Reject invalid levels");',
'addQuestionExamples();const n=questions.length;assert(n>1,"Opt-in examples");addQuestionExamples();assert(questions.length===n,"Do not duplicate examples");',
'const item=questionItem(questions[0]);item.children[3].children[1].listeners.click();assert(!questions.some(x=>x.id===first.id),"Delete persisted question");',
'$("#targetExperience").value="6";renderUpskill();assert($("#skillOverviewSummary").textContent.includes("0 JD"),"No fake skill sample");'
].join("\n");
vm.runInContext(test,ctx);
"""
        result=subprocess.run(["node","-e",harness,script],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

if __name__=="__main__":
    unittest.main()
