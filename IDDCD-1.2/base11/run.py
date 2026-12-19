"""Reproduce the full D study in this directory."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'): os.environ[k]='1'
import sys, subprocess
from pathlib import Path
import classroom,study,structures,recall,confirm,robust,report

if __name__=='__main__':
    os.chdir(Path(__file__).resolve().parent)
    print('1/5 训练表征、校准预测器并学习跨任务权重',flush=True)
    w,prior,controls=study.prepare()
    print('2/5 核对原版课堂并比较每一种选择方法',flush=True)
    pre=classroom.prepared()
    study.scoring(pre,w,prior)
    study.compare(pre,w,prior,controls)
    print('3/5 规则学习、课程生成与记忆复核',flush=True)
    structures.run(w,prior)
    recall.run(w,prior)
    confirm.joint(w,prior)
    print('4/5 以两批新序列复测候选模型',flush=True)
    confirm.run(w,prior)
    robust.run(w,prior)
    print('5/5 生成讲解页并检查结果',flush=True)
    report.build()
    with open(study.DEST/'tests.txt','w',encoding='utf-8') as f:
        status=subprocess.run([sys.executable,'-m','unittest','-v'],stdout=f,stderr=subprocess.STDOUT)
    if status.returncode:
        print((study.DEST/'tests.txt').read_text(encoding='utf-8'))
    status.check_returncode()
    print('全部通过。结果见 results 目录与 IDDCD-1.1-D.html。')
