"""用两轮已经封存的作答复算，不重新调用模型。"""
import hashlib
import json
from pathlib import Path

from 测试集.score import score_predictions

ROOT = Path(__file__).resolve().parent
ROUNDS = [('盲测', 'answers_SEALED.json'), ('盲测二', '按更正通知定的答案.json')]
EXPECTED = ((6, 2, 0, 7, 1, 0), (4, 1, 3, 7, 1, 0))


def fingerprints(folder):
    lines = (folder / 'SHA256.txt').read_text('utf-8-sig').splitlines()
    checked = set()
    for line in lines:
        digest, name = line.split(maxsplit=1)
        data = (folder / name).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != digest.lower():
            hint = '（仅将 CRLF 换回 LF 后一致）' if hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest() == digest.lower() else ''
            print(f'{name} 原始字节 SHA-256 不符{hint}，实测 {actual}')
        else:
            checked.add(name)
            print(f'{name} 原始字节 SHA-256 一致')
    return len(checked) == len(lines) and {'questions.json', 'answers_SEALED.json'} <= checked


def totals(filename):
    counts = [0] * 6
    for folder, answer in ROUNDS:
        cases = json.loads((ROOT / folder / answer).read_bytes())
        preds = json.loads((ROOT / folder / filename).read_bytes())
        s = score_predictions(cases, preds)['summary']
        if s['missing_predictions']:
            raise ValueError(f'{folder}/{filename} 缺了 {s["missing_predictions"]} 份作答')
        correct = s['verifiable_normal_cases'] - s['false_positive_count']
        row = (s['detected_count'], s['unverifiable_on_error'], s['missed_as_consistent'],
               correct, s['unverifiable_on_normal'], s['false_positive_count'])
        counts = [a + b for a, b in zip(counts, row)]
    return tuple(counts)


def main():
    checked = fingerprints(ROOT / '盲测')
    plugin, plain = totals('predictions.json'), totals('不用插件的作答.json')
    print('两轮合计                              用插件    不用插件')
    for i, label in [(0, '更正 {} 题  不一致/无法核验/错说吻合'), (3, '正常 {} 题  吻合/无法核验/误报      ')]:
        print(label.format(sum(plugin[i:i+3])), *('/'.join(map(str, col[i:i+3])) for col in (plugin, plain)), sep='   ')
    if (plugin, plain) != EXPECTED:
        print('两轮合计与预期不符')
        return 1
    return 0 if checked else 1


if __name__ == '__main__':
    raise SystemExit(main())
