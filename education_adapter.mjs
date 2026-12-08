// Pure schema reuse: no source-app server, seed, crawler, CLI or filesystem writes.
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
const root=process.argv[2];
const {questionSchema,sourceSchema}=await import(pathToFileURL(root+'/LuyenThiHSK/shared/hsk-bank.mjs'));
let input='';for await(const chunk of process.stdin){input+=chunk;if(input.length>4_000_000)throw Error('INPUT_LIMIT');}
const value=JSON.parse(input);
const result=value.questions.map(q=>{const r=questionSchema.safeParse(q);return r.success?[]:r.error.issues.map(x=>x.path.join('.')+': '+x.message);});
const source=sourceSchema.safeParse(value.source);
console.log(JSON.stringify({sourceErrors:source.success?[]:source.error.issues.map(x=>x.path.join('.')+': '+x.message),questionErrors:result,questions:value.questions.map(q=>{const r=questionSchema.safeParse(q);return r.success?r.data:q;})}));
