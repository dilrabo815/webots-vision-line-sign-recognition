"""Recompute metrics, validate summaries, and plot original untrimmed recordings."""
from pathlib import Path
import csv, json, math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results'
(OUT/'plots').mkdir(parents=True,exist_ok=True)
def read(p):
 with p.open(newline='') as f: return list(csv.DictReader(f))
def close(a,b): return math.isclose(float(a),float(b),rel_tol=1e-9,abs_tol=1e-9)
metrics={}
fig,ax=plt.subplots(figsize=(10,4))
for name in ['baseline_20261208_182542_065861','working_pd_20261208_182857_122371','working_pd_20261208_184247_069562']:
 p=ROOT/'controllers/vision_controller/logs'/f'{name}.csv'
 rows=read(p); summary=json.loads(p.with_suffix('.json').read_text())
 valid=[r for r in rows if r['line_found']=='1' and r.get('state','FOLLOW_LINE')=='FOLLOW_LINE']
 e=np.array([float(r['error_px']) for r in valid])
 m={'samples':len(rows),'line_missing_samples':sum(r['line_found']=='0' for r in rows),'mean_error_px':float(e.mean()),'mean_absolute_error_px':float(abs(e).mean()),'error_variance_px2':float(e.var()),'error_rmse_px':float(np.sqrt((e**2).mean())),'mean_estimated_forward_speed_m_s':float(np.mean([float(r['estimated_forward_speed_m_s']) for r in rows]))}
 for k,v in m.items(): assert close(v,summary[k]),(name,k,v,summary[k])
 assert summary['csv_file']==p.name
 times=np.array([float(r['elapsed_s']) for r in rows])
 assert np.allclose(np.diff(times),summary['sampling_interval_s'])
 assert close(times[-1]+summary['sampling_interval_s'],len(rows)*summary['sampling_interval_s'])
 for k in ['kp','ki','kd']: assert all(close(r[k],summary['gains'][k]) for r in rows)
 assert all(close(float(r['estimated_forward_speed_m_s']),.02*(float(r['left_command_rad_s'])+float(r['right_command_rad_s']))/2) for r in rows)
 holds=[r for r in rows if r.get('state')=='STOP_HOLD']
 if 'stop_hold_samples' in summary:
  m['stop_hold_samples']=len(holds);m['stop_hold_time_s']=len(holds)*summary['sampling_interval_s']
  assert len(holds)==summary['stop_hold_samples'] and close(m['stop_hold_time_s'],summary['stop_hold_time_s'])
  assert all(float(r['left_command_rad_s'])==float(r['right_command_rad_s'])==0 for r in holds)
  states=[r.get('state') for r in rows]
  starts=[i for i,s in enumerate(states) if s=='STOP_HOLD' and (i==0 or states[i-1]!='STOP_HOLD')]
  assert len(starts)==summary['accepted_test_stop_requests']
  assert states[states.index('STOP_HOLD')+len(holds)]=='FOLLOW_LINE'
 m['elapsed_summary_s']=summary['elapsed_s'];m['first_sample_s']=float(times[0]);m['last_sample_s']=float(times[-1])
 metrics[name]=m
 if not holds: ax.plot(times,[float(r['error_px']) for r in rows],label=summary['preset'],linewidth=.7)
ax.set(xlabel='Elapsed simulation time (s)',ylabel='Signed image error (px)',title='Original full recordings, including startup transients');ax.legend();ax.grid(alpha=.2)
fig.tight_layout();fig.savefig(OUT/'plots/tracking_error.png',dpi=160);plt.close(fig)
base,pd=list(metrics.values())[:2]
metrics['improvement_percent']={k:100*(base[k]-pd[k])/base[k] for k in ['mean_absolute_error_px','error_variance_px2']}
fig,axes=plt.subplots(1,2,figsize=(8,4))
for ax,k,title in zip(axes,['mean_absolute_error_px','error_variance_px2'],['MAE (px)','Population error variance (px²)']):
 vals=[base[k],pd[k]];ax.bar(['Baseline P','Working PD'],vals,color=['#687b91','#189b92']);ax.set_title(title)
 for i,v in enumerate(vals): ax.text(i,v,f'{v:.4f}',ha='center',va='bottom')
 ax.set_ylim(0,max(vals)*1.15)
fig.tight_layout();fig.savefig(OUT/'plots/error_comparison.png',dpi=160);plt.close(fig)
fig,axes=plt.subplots(2,1,figsize=(10,6),sharex=True)
for p in sorted((ROOT/'controllers/junction_controller/logs').glob('*.csv')):
 rows=read(p);active=[r for r in rows if r['state'] in ['APPROACH','ALIGN','TURN','EXIT','DONE']]
 done=next(i for i,r in enumerate(active) if r['state']=='DONE');active=active[:done+1]
 t0=float(active[0]['time_s']);last=active[-1]
 events=[]
 for r in active:
  if not events or events[-1]['state']!=r['state']:events.append({'time_s':float(r['time_s']),'state':r['state']})
 assert [e['state'] for e in events]==['APPROACH','ALIGN','TURN','EXIT','DONE']
 m={'selected_turn':last['selected_turn'],'encoder_turn_deg':float(last['turn_angle_deg']),'approach_distance_m':float(last['approach_distance_m']),'exit_distance_m':float(last['exit_distance_m']),'events':events,'active_duration_s':float(last['time_s'])-t0,'approach_exit_missing_samples':sum(r['line_found']=='0' for r in active if r['state'] in ['APPROACH','EXIT']),'total_csv_rows':len(rows),'rows_after_first_done':sum(r['state']=='DONE' for r in rows)-1,'matching_json_available':p.with_suffix('.json').exists()}
 if p.with_suffix('.json').exists():
  s=json.loads(p.with_suffix('.json').read_text())
  for k in ['encoder_turn_deg','approach_distance_m','exit_distance_m']:assert close(m[k],s[k])
  assert s['events']==events and s['selected_turn']==m['selected_turn'] and s['final_state']=='DONE'
 metrics[p.stem]=m
 t=[float(r['time_s'])-t0 for r in active]
 axes[0].plot(t,[float(r['turn_angle_deg']) for r in active],label=m['selected_turn']+' '+p.stem.split('_')[2])
 axes[1].step(t,[['APPROACH','ALIGN','TURN','EXIT','DONE'].index(r['state']) for r in active],where='post',label=m['selected_turn']+' '+p.stem.split('_')[2])
axes[0].set(ylabel='Encoder turn estimate (degrees)',title='Junction trials: start through first DONE only');axes[0].legend()
axes[1].set(xlabel='Elapsed simulation time from APPROACH (s)',yticks=range(5),yticklabels=['APPROACH','ALIGN','TURN','EXIT','DONE']);axes[1].legend()
fig.tight_layout();fig.savefig(OUT/'plots/junction_progression.png',dpi=160);plt.close(fig)
(OUT/'metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
print(json.dumps(metrics,indent=2))
