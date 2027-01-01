import asyncio
import json
import sys
from collections import Counter, defaultdict

from ..base.const import SCHALE_TO_GAMEKEE_JSON_PATH, STUDENT_ID_MAP_JSON_PATH
from ..base.utils import game_kee_get_stu_li, replace_brackets


def plan(students: dict, entries: dict, existing: dict) -> tuple[dict, list[str]]:
    paths = defaultdict(list)
    for student in students.values():
        paths[replace_brackets(student["name"])].append(student["path"].casefold())

    entries = {replace_brackets(name): item for name, item in entries.items()}
    targets = entries.keys()
    aliases = defaultdict(set)
    for name, entry in entries.items():
        for alias in entry["name_alias"].replace("，", ",").split(","):
            if alias.strip():
                aliases[replace_brackets(alias.strip()).casefold()].add(name)

    # 只接受完整 path 和别名的双向唯一匹配，保留同名和已有映射。
    candidates = {}
    counts = Counter()
    for name, keys in paths.items():
        matches = set().union(*(aliases[key] for key in keys))
        counts.update(matches)
        if len(keys) == 1 and len(matches) == 1:
            candidates[name] = next(iter(matches))

    occupied = set(existing.values()) | (targets & paths.keys())
    additions = {
        name: target
        for name, target in candidates.items()
        if name not in existing
        and name not in targets
        and target not in occupied
        and counts[target] == 1
    }

    # 已有映射（包括默认形态）始终优先。只为缺失的同名组补全目录首项。
    for name, keys in paths.items():
        if len(keys) == 1 or name in existing or name in targets:
            continue
        group = aliases[name.casefold()]
        stems = {title.rpartition("·")[0] for title in group}
        if len(group) == len(keys) and len(stems) == 1 and "" not in stems:
            additions[name] = next(title for title in entries if title in group)

    missing = [
        name
        for name in paths
        if name not in additions and existing.get(name, name) not in targets
    ]
    return additions, missing


async def main():
    students = json.loads(STUDENT_ID_MAP_JSON_PATH.read_text(encoding="utf-8"))
    mapping = json.loads(SCHALE_TO_GAMEKEE_JSON_PATH.read_text(encoding="utf-8"))
    entries = await game_kee_get_stu_li()
    if not entries:
        raise ValueError("GameKee 学生目录为空")
    additions, missing = plan(students, entries, mapping)
    print(json.dumps(additions, ensure_ascii=False, indent=2))
    if missing:
        print(f"::warning file=data/schale_to_gamekee.json::待确认映射：{'、'.join(missing)}")
    if additions and "--write" in sys.argv:
        SCHALE_TO_GAMEKEE_JSON_PATH.write_text(
            json.dumps(mapping | additions, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    asyncio.run(main())
