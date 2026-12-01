# UMMC COE Deliverables Tracker

A public tracker of deliverables from the UMMC Center for Telehealth Center of Excellence: presentations, journal articles, and book chapters, grouped by project and program area.

**Live site:** https://sachin-karki.github.io/project-tracker-ummc-coe/

## What the site shows

- **Projects:** each project as a row on a 2019–2026 timeline. Each deliverable is a mark (■ article, ● presentation, ◆ chapter). Click a row to see its deliverables.
- **Deliverables:** a searchable list of every record, with CSV export.
- **Summary:** output by year, area, author, and venue, plus a list of projects with presentations but no publication.
- **Data quality:** records that need fixes, and the people and venue names entered more than one way.

## Important caveats

- **Project groupings are provisional.** The source export has no project field. Each deliverable was assigned to a project by its title, keywords, and author team. Please check them before relying on the project views.
- **Some records are incomplete.** Dates, titles, and venues are missing for some items. The Data quality tab lists them. Dates stored as the first of a month or year carry a precision note, so the site shows only the precision recorded.
- **Ambiguous name.** "Zhang, Y." appears with initials only and is counted separately, since it could be Yunxi Zhang or Ying Zhang.

## Repository layout

| Path | What it is |
|---|---|
| `index.html` | The site. Generated; do not edit by hand. |
| `data/deliverables.json` | The data the site shows. Generated from the CSV export. |
| `src/build_data.py` | Reads the Zotero CSV export and writes `data/deliverables.json`. Holds the project groupings and cleanup rules. |
| `src/assemble.py` | Combines the template, data, and fonts into `index.html`. |
| `src/template.html` | The page template: layout, styles, and interaction code. |
| `src/fonts/` | Public Sans and Source Serif 4, embedded in the page (SIL Open Font License). |
| `rebuild.sh` | Runs both build steps in order. |

## Refreshing the data

1. Export the library from Zotero as CSV (Zotero's CSV export), and save it outside this repo. Raw exports are not committed.
2. From the repo root, run:

   ```bash
   ./rebuild.sh path/to/export.csv
   ```

3. Check the counts on the site against the export: deliverables, projects, and item types.
4. Commit `index.html` and `data/deliverables.json`, then push. GitHub Pages updates within a few minutes.

## Editing project groupings

Project assignments and cleanup rules live in `src/build_data.py`, in the `PROJECTS` and `SAME_WORK` tables. Edit them there, rebuild, and commit.

## License

Code is released under the MIT License (to be added). Fonts are under the SIL Open Font License. Deliverable titles and abstracts belong to their authors and publishers.
