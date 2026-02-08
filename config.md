Input:IP
Output:OT
Project folder: G:\OneDrive - ジェイ・フェニックス・リサーチ株式会社\ドキュメント\obsidian\obsidian_db\JPRビジネス開発\JPRビジネス開発-obsidian\04.task\-01.overall\00.legal\company\9561_gladcube_legal\project_v02

Note: other than excel, and html, all sources related file should be removed into .config folder in the project folder (newly created by you) so that normal people do not know whats going on and .config folder has pw and so normal guy can not manage it. so please refactor the whole process to remind this note!!!




Just Haskell like create HTML system in folder

#python-duck_db
IP01: 9561_gladcube_legal_2026-02-08_v01.xlsx
OT01: Python to create duck db with the same name of Input other than suffix with timestamp(YYYY-MM-DD-HH-MM-SS.SSSSSSSSS) and UUID 



#duck_db
IP02: OT01
OT02: duck db

#python-duck_db-update
IP02.01:9561_gladcube_legal_2026-02-08_v01.xlsx
OUTPUT:OT02.01 Python to manage update fuction to compare the data of :9561_gladcube_legal_2026-02-08_v01.xlsx and the data of OT02 and make list of the changed data and then append such changed data with time stamps (YYYY-MM-DD-HH-MM-SS.SSSSSSSSS) and UUID 

#duck_db-update
IP02.02: OT02.01
OT02.02: duck db


#CSS

IP03:OT02.02
OT03:Python to create CSS to design nicely to be ready for print as A4 portrate format 

#HTML-init
IP04:OT03
OT04:Python to create HTML  on the basis of CSS with dummy numbers

#HTML-populated
IP05:OT04, OT02
OT05:OT04 populated by OT02 with the latest timestamp 


#HTML-trigger-css
IP06: none
OT06: Update marked "Button " css 

#HTML-trigger-html
IP07: OT06, OT05
OT07: "HTML+update-button"

#history-duck_db-update
IP08:OT02.02
OT08: Python to create duck_db-timestamp only which have record on only on timestamp 

#duck_db-timestamps
IP09:OT08
OT09:duck_db-timestamps_only

#css-display-the-list-of-unique-timestamps
IP09.01:OT09
OT09.01:CSS-display-the-list-of-unique-timestamps and select one

#HTML-display-the-list-of-unique-timestamps
IP09.02:OT09.01
OT09.02:OT07+HTML-display-the-list-of-unique-timestamps and select one


#python-duck_db-view-to-have-excel-data-of-the-past-time-to-reflect-one-record-and-create-view-of-reverse
IP10:  OT09.02
OT10: duck_db-view which diplay excel data status at the time for each and refresh html diplay

goal to achieve such function 

1)Initiate and update
IN01>changed by human>click button in OUT07> HTML data will be changed to reflect change by human

2)reverse to the past verse versa very easily
through the process of OT09.02 then selected past-data is displayed



the goal is that create skill to do that when fullpath of project folder which has only one excel.xlsx then do the function from 01-10 and have the goal status in the folder with git and excel is always overwrighted.

---

## AI-Friendly Prompt

**File Purpose:** Pipeline configuration for a version-controlled Excel-to-HTML display system for GladCube (9561) legal documents with DuckDB-backed change tracking and historical rollback.

**Context from Path:**
- Domain: JPR Business Development > Legal > Company-specific
- Project: 9561 GladCube Legal Document Management
- Task Type: Build a Haskell-like compositional data pipeline (Excel → DuckDB → CSS → HTML) with timestamped change tracking and historical version browsing

**Actionable Prompt:**
Build the complete 10-step pipeline system as defined in config.md:
1. **OT01**: Python script to import Excel (.xlsm) into DuckDB with timestamp + UUID
2. **OT02**: DuckDB database creation
3. **OT02.01-02**: Update function comparing Excel vs DuckDB, appending changed rows with timestamps
4. **OT03**: CSS for A4 portrait print-ready layout
5. **OT04**: HTML template with dummy data based on CSS
6. **OT05**: HTML populated with latest DuckDB data
7. **OT06-07**: Update button in HTML to trigger re-import from Excel
8. **OT08-09**: Timestamp-only DuckDB for version history
9. **OT09.01-02**: UI to list and select historical timestamps
10. **OT10**: View to reconstruct Excel data state at any past timestamp

All source files (except Excel and HTML output) go into `.config/` subfolder. Git-tracked. Excel is always the overwritten source-of-truth.

---

## AI Execution Result

### Error: [Errno 13] Permission denied (RESOLVED)

**Cause:** `openpyxl.load_workbook()` fails when Excel has the `.xlsm` file open (write lock on OneDrive).

**Fix applied (2026-02-08):** Added `_safe_open_workbook()` in `ot01_import_excel.py`:
1. First tries normal `openpyxl.load_workbook()`
2. On `PermissionError`, copies file to temp location via `shutil.copy2()`
3. Reads from the temp copy, then deletes it

**Files modified:**
- `.config/scripts/ot01_import_excel.py` - Added `_safe_open_workbook()` + imports
- `.config/scripts/ot02_01_update_compare.py` - Switched to use `_safe_open_workbook()`

**Verification:** `pipeline.py --update` now works regardless of whether Excel has the file open.



### Error #2: Permission denied while Excel open (RESOLVED 2026-02-08 14:40)

**Symptom:** データを更新ボタンでエラー。Excel を開いたまま更新すると Permission denied。

**Root cause:** `_safe_open_workbook()` の初回実装で `finally` ブロック内で temp ファイルを即削除していた。openpyxl がまだファイルを使用中にも関わらず削除するため失敗。

**Fix v2:** 関数の返り値を `tuple[Workbook, temp_path]` に変更。呼び出し元で `wb.close()` 後に `cleanup_temp(temp_path)` を呼ぶ方式に修正。

**Result:** Excel を開いたまま更新成功 — 1件の変更を検出・反映。


### Error #3: Browser still showing Permission denied (RESOLVED 2026-02-08 14:50)

**Symptom:** ブラウザの「データを更新」ボタンで同じ Permission denied エラーが再発。

**Root cause:** 旧 Flask サーバー (PID 56024) が修正前のキャッシュコードで動作中。コード修正後もサーバーを再起動していなかった。

**Fix:** サーバープロセスを kill → `__pycache__` を削除 → サーバー再起動 (PID 58104)。

**Result:** `http://localhost:8561` で修正済みコードが動作。Excel を開いたまま「データを更新」ボタンが正常動作。


### Git Setup (DONE 2026-02-08 15:00)

- `git init` in project_v02/ (scoped to this folder, not parent Obsidian vault)
- Branch `main`: initial commit (15 files, 1740 insertions)
- Branch `CD`: created from main, pushed
- Remote: https://github.com/osamumiyashita/00.legal_company_9561_gladcuve_legal_project_v02
- Both branches pushed with `-u` tracking