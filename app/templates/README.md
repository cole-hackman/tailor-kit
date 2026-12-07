# Bundled templates

The built-in resume templates (Software Engineer, Product Manager, Data / ML)
ship inside the app and are defined in [`electron/builtins.ts`](../electron/builtins.ts).
They are seeded into your local library on first launch and refreshed on upgrade.

You can also create your own templates from any resume: open a resume in the
editor, then go to **Library → Save current as template**. Custom templates are
stored in your app data (`library.json`) alongside your resumes.
