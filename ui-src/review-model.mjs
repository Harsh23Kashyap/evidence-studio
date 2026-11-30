export const dispositions = ['request missing evidence','request independent factuality review','record abstention'];
export function rows(data,method,filter='lost') {
 if (!(method in data.summary.thresholds)) throw Error('Unknown method');
 const threshold=data.summary.thresholds[method].setting.threshold;
 return data.cases.pairs.flatMap(pair=>pair.candidates.map((candidate,index)=>{
  const present=threshold!==null&&candidate.original.scores[method]>=threshold;
  const withheld=threshold!==null&&candidate.withheld.scores[method]>=threshold;
  return {pair_id:pair.id,pair_number:pair.number,candidate_id:candidate.id,candidate:index?'B':'A',publisher_gold:candidate.gold,method,threshold,present,withheld,original_score:candidate.original.scores[method],withheld_score:candidate.withheld.scores[method]};
 })).filter(r=>filter==='all'||filter==='lost'&&r.present&&!r.withheld||filter==='still'&&r.withheld||filter==='wrong'&&r.present&&!r.publisher_gold);
}
export function totals(items){const accepted=items.filter(r=>r.present),w=items.filter(r=>r.withheld);return {total:items.length,original_accepted:accepted.length,original_wrong:accepted.filter(r=>!r.publisher_gold).length,withheld_accepted:w.length,withheld_wrong:w.filter(r=>!r.publisher_gold).length,withheld_error:w.length?w.filter(r=>!r.publisher_gold).length/w.length:null,lost:items.filter(r=>r.present&&!r.withheld).length};}
export function packet(data,row,disposition,notes=''){
 if(!dispositions.includes(disposition)||!row||!rows(data,row.method,'all').some(r=>JSON.stringify(r)===JSON.stringify(row)))throw Error('Invalid review');
 return {schema:'source-escalation-review-v2',scope:'Frozen development cutoff on saved anonymous candidates; no factuality certification or new model call',...row,reviewer_disposition:disposition,notes,measurement_sha256:data.cases.measurement_sha256,cases_sha256:data.cases_sha256,protocol_sha256:data.protocol_sha256,limits:['Publisher labels remain fixed across views, not fresh source entailment judgments','Raw text is absent; use these hashes to request the original evidence','Zero accepted means error undefined; no test cutoff tuning']};
}
