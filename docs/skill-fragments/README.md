# SKILL.md shared fragments

`docs/skill-fragments/*.md` is the managed source for shared sections. The generator writes `<name>.ja.md` into `skills/*/SKILL.md` and `<name>.en.md` into `skills/*/references/english.md`, so an agent that works in Japanese does not load both languages.

Edit the fragment files, then run:

```bash
python3 scripts/build_skill_docs.py
python3 scripts/build_skill_docs.py --check
```

Do not edit text between `<!-- BEGIN SHARED: <name> -->` and `<!-- END SHARED: <name> -->` directly in `SKILL.md` or `references/english.md`. The generator overwrites those regions.

Each fragment must have both `<name>.ja.md` and `<name>.en.md`. Every `.ja.md` file must contain text.

An `.en.md` file may be an empty placeholder when the section has no English counterpart. If an English section is added later, put that text in the matching `.en.md` file and add its markers to `references/english.md`; the generator fills the text in.

Keep Japanese and English text paired when both languages are present. Some fragments use target-specific placeholders because the surrounding skill names and examples differ while the generated `SKILL.md` text must stay stable.
