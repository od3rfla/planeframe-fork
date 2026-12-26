# Working in this repository

Test and rebuild only what a change can affect.

## The postcard (`postcard/`)

Run these from the `postcard` folder.

| What changed | Run |
| --- | --- |
| Docs only | nothing |
| `web/src/`, `web/public/*.js` | `npm test` in `web/` |
| One livery or shape | `python3 web/make_data.py NAME`, `python3 -m postcard export NAME`, `ONLY=NAME python3 -m unittest`, `npm test` in `web/` |
| Other Python code | `ONLY=qatar python3 -m unittest` |
| Shared drawing code (`drawing.py`, or helpers many liveries use) | `python3 web/make_data.py`, `python3 -m postcard export`, `python3 -m unittest`, `npm test` in `web/` |

`NAME` is a livery such as `qatar` or a shape code such as `A359`. Give several
with spaces; for `ONLY`, quote them.

Adding a new paint to `drawing.py` or a new mark to `marks.json` counts as a livery
change: nothing already drawn uses it.

Don't rerun a check that already passed if nothing it covers has changed.
