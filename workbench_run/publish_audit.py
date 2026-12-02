"""Apply the local review budget and publish adjudicated conclusions only."""
import json
from ci import HERE,limits,read


def audit():
    folder=HERE/'review'
    roles=read(folder/'rounds.json')
    policy=limits()['audit_limits']
    if [r['round'] for r in roles]!=[1,1,2,3] or max(r['round'] for r in roles)>policy['review_rounds_max']:
        raise ValueError('Review round budget')
    if len({(r['round'],r['role']) for r in roles})!=len(roles) or len({r['model'] for r in roles})<2:
        raise ValueError('Duplicate role or insufficient model diversity')
    if any(r['context']!='fork_turns=none' for r in roles):raise ValueError('Inherited context')
    reviews=[read(folder/r['file']) for r in roles]
    first=[f['id'] for report in reviews[:2] for f in report['findings']]
    ruling=reviews[2];decisions=ruling['findings']
    if len(first)!=len(set(first)) or set(first)!={f['id'] for f in decisions} or len(decisions)!=len(first):
        raise ValueError('Decision coverage or duplicate finding ID')
    edits={f['id'] for f in decisions if '采纳' in f['decision']}
    release=reviews[3]
    if not edits or not release['passed'] or release['remaining'] or not edits<=set(release['checked_ids']):
        raise ValueError('No justified release check, or unresolved retained issues')
    return dict(rows=[
        ['第一轮 · 两个证据视角','gpt-6.2-astra 核对方法白名单与实现，gpt-6.2-sol 独立重算结果并核查图表。两份反馈分别写入私有文件。'],
        ['第二轮 · 独立裁决','gpt-6.1-terra 在新会话核对 '+str(len(decisions))+' 个问题 ID。修订包括速度转策略的分支、ID 10 的计划路程差、图 10 计时来源和跨场景比较标签。科学门槛保持锁定。'],
        ['第三轮 · 修订复核','gpt-6.1-sol 只核对保留问题是否修正。方法、结果、裁决和复核四次调用分别新建空上下文。交付检查通过后结束，未启动额外科学试验。']
    ],decisions=decisions,review_roles=roles)


if __name__=='__main__':
    data=audit()
    (HERE/'review/published.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Release audit accepted. Scientific gate unchanged.')
