# Resume-Tailor-AI notice

`scripts/phrase_check.py` follows one idea from Resume-Tailor-AI
(https://github.com/JaimeYeung/Resume-Tailor-AI, commit
f3c2c327c7f4deb1ae4fbbd4389f879b2e225d83): find posting keywords the resume
carries only in a variant form and swap in the posting's exact wording, changing
nothing else in the bullet (its `buildBulletRewritePrompt` rule 2 and the
`variantKeywords` filter in `app/api/generate-resume/route.ts`).

No Resume-Tailor-AI code, prompt text or model call runs here. The stemmer and
matching were written fresh in Python. Its ATS score, Boost ATS mode, per-job
title versions and keyword-overlap trim were not taken: each conflicts with a
rule in this repo (AGENTS.md).

The project's README declares the MIT License. At that commit the repository
holds no LICENSE file and names no copyright holder, so no license text is
reproduced here.
