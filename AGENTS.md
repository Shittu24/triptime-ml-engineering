# Project reporting

The user requested a living PDF of project progress. At completion of every milestone:

1. Update README.md and docs/milestones.md with verified outcomes.
2. Preserve aggregate evidence under reports/milestone-N/ without publishing trip-level data.
3. Update docs/progress.json: milestone status, date, completed work, validation, limitations, and evidence paths. Keep earlier milestones as history.
4. Run `.\.venv\Scripts\python.exe scripts/build_progress_pdf.py` to refresh output/pdf/triptime-progress.pdf.
5. Render and visually inspect every PDF page before delivery. Report only measured results; distinguish planned features from implemented ones.

This is a milestone completion step, not a scheduled background task.
