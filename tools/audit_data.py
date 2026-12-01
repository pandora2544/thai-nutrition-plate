"""Data audit run on every push. Writes docs/DATA_AUDIT_TH.md and exits non-zero on hard errors.

Hard errors (block the release): impossible values, missing source, image or plate area that points
at nothing. Notes (reported, not blocking): gaps that the app already handles, such as foods with
no energy value, so the teacher can see what to fill in.
"""
import collections, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AREAS = {'starch', 'veg', 'protein', 'fruit', 'milk', 'fat', 'other'}
MAC = ['protein', 'fat', 'carb']


def load(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return json.load(f)


def lo(v):
    return None if v is None else (v[0] if isinstance(v, list) else v)


def main():
    db, groups, images = load('data/foods.json'), load('data/groups.json'), load('data/images.json')
    foods = db['foods']; ids = {f['id'] for f in foods}; keys = {n['key'] for n in db['nutrients']}
    err, note = [], collections.defaultdict(list)

    seen = collections.Counter(f['id'] for f in foods)
    err += [f'รหัสซ้ำ {i}' for i, n in seen.items() if n > 1]
    for f in foods:
        tag = f"{f['id']} {f['n']}"
        if not f.get('src'): err.append(f'{tag}: ไม่มีแหล่งอ้างอิง')
        if f.get('g') not in AREAS: err.append(f'{tag}: ช่องบนจานไม่รู้จัก "{f.get("g")}"')
        if not f.get('b') or f['b'] <= 0: err.append(f'{tag}: หน่วยฐานไม่ถูกต้อง')
        for k, v in f['v'].items():
            if k not in keys: err.append(f'{tag}: สารอาหาร "{k}" ไม่อยู่ในรายการ')
            r = v if isinstance(v, list) else [v, v]
            if r[0] < 0 or r[1] < r[0]: err.append(f'{tag}: ค่า {k} = {v} เป็นไปไม่ได้')
        if f['u'] in ('g', 'ml'):
            per100 = lambda k: lo(f['v'].get(k)) / f['b'] * 100
            for k in MAC:
                if f['v'].get(k) is not None and per100(k) > 100: err.append(f'{tag}: {k} เกิน 100 g ต่อ 100 g')
            if f['v'].get('energy') is not None and per100('energy') > 902: err.append(f'{tag}: พลังงานเกิน 902 kcal ต่อ 100 g')
        has_e = f['v'].get('energy') is not None
        if not has_e and any(f['v'].get(k) is not None for k in MAC): note['มีสารให้พลังงานแต่ไม่มีค่าพลังงาน (ไม่นับใน %E)'].append(tag)
        elif not has_e: note['ไม่มีค่าพลังงาน'].append(tag)
        if f['u'] not in ('g', 'ml'): note['หน่วยครัวเรือน (เริ่มที่ 1 หน่วย)'].append(f"{tag} [{f['u']}]")
    err += [f'ภาพ {i}: ไม่มีอาหารรหัสนี้' for i in images if i not in ids]
    err += [f'ภาพ {i}: ไม่มีไฟล์ img/{i}.webp' for i in images if not os.path.exists(os.path.join(ROOT, 'img', f'{i}.webp'))]
    gids = [g['id'] for g in groups['groups']]
    err += [f'กลุ่มวัยซ้ำ {g}' for g, n in collections.Counter(gids).items() if n > 1]
    if abs(sum(m['share'] for m in groups['mealShares']['meals']) - 1) > 1e-9: err.append('สัดส่วนมื้อรวมไม่เท่ากับ 1')

    out = ['# ตรวจข้อมูลอัตโนมัติ', '',
           f'อาหาร {len(foods)} รายการ · กลุ่มวัย {len(gids)} กลุ่ม · ภาพ {len(images)} ภาพ', '',
           'ไฟล์นี้สร้างโดย `tools/audit_data.py` ทุกครั้งที่ส่งงานขึ้น GitHub ไม่ต้องแก้เอง', '',
           f'## ข้อผิดพลาดที่ต้องแก้ ({len(err)})', '']
    out += [f'- {e}' for e in err] or ['ไม่พบ']
    out += ['', '## ช่องว่างข้อมูล (ระบบจัดการแล้ว ใช้เป็นรายการที่ควรเติมค่า)', '']
    for k, v in note.items():
        out += [f'### {k} ({len(v)} รายการ)', ''] + [f'- {x}' for x in v[:400]] + ['']
    os.makedirs(os.path.join(ROOT, 'docs'), exist_ok=True)
    with open(os.path.join(ROOT, 'docs', 'DATA_AUDIT_TH.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    print(f'errors {len(err)} · ' + ' · '.join(f'{k} {len(v)}' for k, v in note.items()))
    for e in err[:20]: print('  ', e)
    sys.exit(1 if err else 0)


if __name__ == '__main__':
    main()
