"""Generate one self-contained Chinese companion from the CSV outputs."""
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parent
def read(name):
    with open(ROOT/'results'/(name+'.csv'),encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def pct(x):return f'{float(x):.2%}'
def build():
    robust={(r['setting'],r['name']):r for r in read('robust_summary')}
    order=[('base','原版 1.1 B'),('explore','只加探索'),('direct_plus','全状态预测＋探索'),('latent_plus','表征预测＋探索'),('combined','多模型加权＋探索'),('history','历史预测'),('history_count','历史预测＋计次'),('history_plus','历史预测＋探索'),('beta_plus','贝叶斯计数＋探索')]
    def table(metric,fmt):
        return ''.join('<tr'+(' class="chosen"' if key=='history_plus' else '')+'><td>'+name+'</td>'+''.join('<td>'+fmt(robust[setting,key][metric])+'</td>' for setting in ('stable','mixed','no_z'))+'</tr>' for key,name in order)
    def cols(metric):
        return ''.join('<tr><td>'+name+'</td>'+''.join('<td>'+pct(rr[metric])+'</td>' for rr in (rec['same',key],rec['reversed',key],rec['different',key]))+'</tr>' for key,name in [('reset','从头学习'),('rigid','直接调用'),('guard','调用后复核')])
    rec={(r['condition'],r['model']):r for r in read('recall') if float(r['flip'])==0}
    trace=[r for r in read('case1') if r['model'] in ('base','history_plus','combined')]
    content=(ROOT/'report.in.html').read_text(encoding='utf-8').replace('@@RATES@@',table('rate',pct)).replace('@@TRIES@@',table('tries',lambda a:f'{float(a):.2f}')).replace('@@GUARD@@',cols('after4')).replace('@@DATA@@',json.dumps(trace,ensure_ascii=False,separators=(',',':')))
    (ROOT/'IDDCD-1.1-D.html').write_text(content,encoding='utf-8')
if __name__=='__main__':build()
