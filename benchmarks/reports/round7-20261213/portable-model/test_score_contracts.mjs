/** Pure synthetic gate and source-coordinate boundary tests, no official scores. */
import assert from "node:assert/strict";
import {fixedGate,selectedOrder,validateCoordinates} from "./score.mjs";
const score=(a,b)=>({at5:{hitRate:a,evidenceRecall:a,allEvidenceRecall:a},
                    at10:{hitRate:b,evidenceRecall:b,allEvidenceRecall:b}});
assert.equal(fixedGate(score(.8,.9),score(.8,.8),score(.8,.85)).passed,true);
assert.equal(fixedGate(score(.79,.9),score(.8,.8),score(.8,.85)).passed,false);
assert.equal(fixedGate(score(.8,.84),score(.8,.8),score(.8,.85)).passed,false);
assert.equal(fixedGate(score(.8,.8),score(.8,.8),score(.8,.8)).passed,false);
assert.throws(()=>fixedGate(score(.8,NaN),score(.8,.8),score(.8,.8)),/Nonfinite/);
const a={name:"u8u8",at10:score(.8,.9).at10,modelBytes:23200716};
const b={name:"fp32",at10:score(.8,.9).at10,modelBytes:91011230};
assert.ok(selectedOrder(a,b)<0);
const source={question:"q",sessions:[[],[{speaker:"A",text:"a"},{speaker:"B",text:"b"}]]};
const evaluation={questionId:"synthetic",category:"synthetic",relevantIds:["one"],
  coordinates:[[1,0],[1,1]],sourceIds:["one","two"]};
const receipt={sourceMessages:2,effectiveCap:1,sourceAudit:true,coordinates:[[1,0]]};
assert.deepEqual(validateCoordinates(receipt,source,evaluation).row.retrievedIds,["one"]);
assert.throws(()=>validateCoordinates({...receipt,coordinates:[[0,0]]},source,evaluation),/cross-scope/);
assert.throws(()=>validateCoordinates({...receipt,coordinates:[[1,0],[1,1]]},source,evaluation),/budget/);
assert.throws(()=>validateCoordinates(receipt,{...source,gold:["one"]},evaluation),/Non-source/);
assert.throws(()=>validateCoordinates(receipt,source,{...evaluation,sourceIds:["one","one"]}),/bijection/);
console.log("11 synthetic score/source contracts passed; no benchmark scores evaluated");
