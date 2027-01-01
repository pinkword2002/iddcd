"""复核 Alpha 221 的可替换边界。只用模型源码及其固有记录，完全离线。
请把此脚本放在 kernel221.py 所在目录运行。只创建临时的内存个体。
与主试验分开，切换的是文本线索表，未加载任何语言模型权重。
"""
from argparse import ArgumentParser
from copy import deepcopy
import json

# Import through the kernel: it also registers the versioned state types.
from kernel221 import Individual221,World221,study_id
from prev212 import REPLAY212
from state215 import decode_state,encode_state

SCENE,SEED,STREAM="wide48",32100068,88244
OPTIONS=("1.5b","0.5b","rules")


def create(option):
    if option not in OPTIONS:
        raise ValueError("只支持 1.5b、0.5b 和 rules")
    who=Individual221(714,stream=STREAM,bank=None if option=="rules" else REPLAY212)
    if option!="rules":
        who.port.model=option
    return who


def take(person,env):
    command=person.decide(env.public,env.gaps)
    tokens=person.last["tokens"]
    result=env.step(command,tokens)
    person.receive(result)
    return command,tokens,result


def experiment(option):
    person=create(option)
    env=World221(SEED,SCENE)
    for _ in range(376):
        take(person,env)
    names=lambda p:(type(p.port).__name__,type(p.wm).__name__,type(p.models).__name__)
    report=dict(option=option,precomputed_texts=len(REPLAY212.get(option,{})),
                steps=person.t,table_reads=person.calls,recorded_tokens=person.tokens,
                visited_with_intake=len(person.wm.service),objects=list(names(person)))
    if option=="rules" and (person.calls or person.tokens):
        raise AssertionError("停用后仍在读取记录")
    restored=decode_state(encode_state(person))
    if (restored.port.model!=person.port.model or restored.port.bank!=person.port.bank or
            names(restored)!=names(person)):
        raise AssertionError("恢复后接口不一致")
    second=deepcopy(env)
    for _ in range(32):
        if take(person,env)!=take(restored,second):
            raise AssertionError("续跑不一致")
    if encode_state(person)!=encode_state(restored):
        raise AssertionError("续跑后状态不一致")
    old_world,old_pool=person.wm,person.models
    person.enter()
    if (names(person)!=tuple(report["objects"]) or person.wm is old_world or
            person.models is old_pool):
        raise AssertionError("场景切换时的模型生命周期有变")
    report.update(restored_at=restored.t-32,matched_additional=32,
                  recreated_world_and_pool=True)
    return report


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--option",choices=(*OPTIONS,"all"),default="all")
    opt=parser.parse_args().option
    results=[experiment(x) for x in (OPTIONS if opt=="all" else (opt,))]
    print(json.dumps(dict(study=study_id(),scene=SCENE,seed=SEED,stream=STREAM,
                           real_inference=False,results=results),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
