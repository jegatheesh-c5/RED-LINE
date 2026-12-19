# Red Line GUI Design Document

## Screen Map
```
+------------------------------------------------------+
| Menu Bar                | Toolbar  | Status Bar     |
|-------------------------|----------|----------------|
| File: Open CSV  Recent  | [Open]   | Last load: ... |
| View: Theme  Refresh    | [Demo]   |                |
| Tools: Settings  Demo   | [Alerts] |                |
| Help: About  Shortcuts  | [Export] |                |
+------------------------------------------------------+
|                         | Navigation|
|          Dashboard      |  [▼]     |
|                         |-----------|
|                         |  Students |
|                         |           |
|                         |  Alerts   |
|                         |           |
|                         |  History  |
|                         |           |
|                         |  Settings |
+-------------------------+-----------+
|                         | Central   |
|  (active view depends    |  on       |
|   on navigation selection)|  selection|
+------------------------------------------------------+
```

## Navigation Panel
- **Dashboard**: Summary cards + charts
- **Students**: Table with search/filter, sortable columns
- **Alerts**: Preview table of proposed alerts, channel selector, dry-run/live toggle
- **History**: Sent alerts history with filters
- **Settings**: Thresholds, cooldown, theme, font, secret warning

## Wireframes

### Main Window (Desktop, 1200x800)
```
+------------------------------------------------------+
| Red Line - Attendance & Defaulter Alert Engine       |
|------------------------------------------------------|
| Menu: File|View|Tools|Help  Toolbar: [Browse...] [Demo]   |
|----------------------------------------------------------------|
| NAVIGATION                                                  |
| [DASHBOARD]  [STUDENTS]  [ALERTS]  [HISTORY]  [SETTINGS]|
|----------------------------------------------------------------|
|                                                        |
|  WELCOME - Open a CSV file to get started               |
|  or  Generate Demo Data                                  |
|                                                        |
|----------------------------------------------------------------|
|                          |  Status Bar                        |
|  Last loaded: --:--:-- |  Progress: [=======>]            |
+------------------------------------------------------+
```

### Dashboard View
```
+------------------------------------------------------+
| Red Line - Dashboard                                 |
|------------------------------------------------------|
| Summary Cards                                      |
|+------------------+------------------+-----------------|
|| Students: 246    || Class Avg: 72.3% || SAFE: 120       |
|| WARNING: 45      ||                  || WARNING: 45     |
|| CRITICAL: 18     ||                  || CRITICAL: 18    |
|+------------------+------------------+-----------------|
|                          |                          |
|  Tier Donut Chart: 75/25 split (SAFE/CRITICAL)       |
|                          |                          |
|  Overall % Histogram:    |  Each bar = subject      |
|  SAFE: 120 (49%)       |  PHYS101: 68%           |
|  WARNING: 45 (18%)     |  MATH101: 71%          |
|  CRITICAL: 18 ( 7%)    |  CHEM101: 63%          |
|                          |                          |
|  Active Leave Streaks: 3 students                     |
|  Drops This Week: 2 students                          |
|                          |                          |
|  Student Table (first 20 rows):                       |
|  ID    Name   Section  %    Worst   Tier   Bunks  Recover|
  S001   Alice   1A      71%   MATH101   WARNING   3       5  |
  S002   Bob      1A      63%   MATH101   CRITICAL    0       7  |
  S003   Carol    1A      78%   N/A       SAFE      8       -  |
|                          |                          |
|  Search: [_____________]  Filter: Tier: [---] Subject: [---] |
+------------------------------------------------------+
```

### Student Panel View
```
+------------------------------------------------------+
| Red Line - Alice (S001) - Student Panel              |
|------------------------------------------------------|
| Per-Subject Attendance                               |
|----------------------------------------------------------------|
| Subject    Attended/Total   %     Tier   Bunks  Recover|
|----------------------------------------------------------------|
| MATH101       12/16      75%   WARNING    3       5  |
| PHYS101        8/10      80%   SAFE       6       -  |
| CHEM101        5/10      50%   CRITICAL   0       7  |
|----------------------------------------------------------------|
| Trend Chart: Overall % progression with 75% and 65% lines|
|----------------------------------------------------------------|
| Past Alerts for this student:                        |
| Type       Priority  Message                        |
|----------------------------------------------------------------|
| LONG_LEAVE high   3-day streak - attend advisor        |
|----------------------------------------------------------------|
| What-If Simulator                                    |
| Attend: [__]                                     Skip: [__] |
| Projected %: 73% (WARNING)                          |
|----------------------------------------------------------------|
|  Recent Alerts                                       |
| Type       Channel  Sent  Result                    |
|----------------------------------------------------------------|
| SUDDEN_DROP console  yes   sent                       |
|----------------------------------------------------------------|
|  [SEND ALERTS]  [FLUSH OUTBOX]  [CLOSE]               |
+------------------------------------------------------+
```

### Alerts Panel View
```
+------------------------------------------------------+
| Red Line - Proposed Alerts                           |
|------------------------------------------------------|
| Mode: [ ] Dry run  [x] Live                          |
|----------------------------------------------------------------|
| Preview                                              |
|----------------------------------------------------------------|
|   Student   Type     Priority  Message Preview       Ch  |
|----------------------------------------------------------------|
|   S001      LONG_LEAVE high   3-day streak           console |
|   S002      SUDDEN_DROP medium  5pp drop              console |
|   S003      TIER_WARNING    low                       sms-log    |
|----------------------------------------------------------------|
|  Channel: [console___]                               |
|  [Dry Run]  [SEND ALERTS (live confirmation required)] |
|  [Flush Outbox]  [Cancel]                            |
+------------------------------------------------------+
```

### Settings Dialog
```
+------------------------------------------------------+
| Red Line - Settings                                  |
|------------------------------------------------------|
| Thresholds                                           |
|+------------------+------------------+-----------------|
|| Warn: [65]       || Safe: [75]       || 0 < Warn < Safe ≤ 100 |
||                  ||                  ||                 |
|| Drop Sensitivity: [5] ||                  || pp points          |
|+------------------+------------------+-----------------|
| ntfy Server URL:   [https://ntfy.sh]                 |
| Alert Cooldown:    [7] days                         |
| Theme:             [light]                          |
| Font Size:         [12]                             |
|----------------------+------------------+-----------------|
|  ATTENDGUARD_SECRET  is missing! Set env var to use   |
|  Live alert sending.                               |
|  [ Save ]  [ Cancel ]                              |
+------------------------------------------------------+
```

## State Diagram
```
+----------------------+        +----------------------+        +----------------------+
|   Main Application   |        |   Loading State      |        |   Error State        |
|   (Idle)               |  queue   |  (progress bar)      |  after   |  (dialog + retry)    |
|---------------------->|--------->|--------------------->|--------->|--------------------->|
|  (no file)           |          |  (no file selected)  |          |  (user dismisses)    |
+----------------------+        +----------------------+        +----------------------+
         |                           |                              ^
         |                           |                              |
         |                           v                              |
         |                    +----------------------+              |
         |                    |   Data Processed     |              |
         |                    |   (results in queue) |              |
         |                    +----------------------+              |
         |                           |                              |
         |                           |                              |
         v                           v                              v
   +----------------------+        +----------------------+        +----------------------+
   |   Dashboard View     |        |   Validation Dialog  |        |   Error Dialog       |
   |   (open/reflow)     |        |  (results table)     |        |  (with Copy Details)|
   +----------------------+        +----------------------+        +----------------------+
```

## Color/Tokens

### Tier Colors (with text labels)
| Tier   | Hex Color   | Text Label   | Contrast |
|--------|-------------|--------------|----------|
| SAFE   | #2ecc71 (green) | SAFE         | 4.5:1 vs white |
| WARNING| #f39c12 (orange) | WARNING      | 4.5:1 vs white |
| CRITICAL| #e74c3c (red) | CRITICAL     | 4.5:1 vs white |

### Semantic Colors
- `alert.high` background: rgba(231, 76, 60, 0.1) with CRITICAL text
- `alert.medium` background: rgba(243, 156, 18, 0.1) with SUDDEN_DROP text
- `alert.low` background: rgba(241, 196, 15, 0.1) with TIER_WARNING text
- `progress.bar`: #3498db (matte blue)
- `status.bar`bg: #ecf0f1 (light gray)

### Typography
- Base font: 11pt System, scalable (Ctrl+/ / Ctrl-)
- Headings: 13pt bold
- Tier badges: 10pt semi-bold
- Small print: 9pt (hints, footnotes)

### Spacing
- Card padding: 12px
- Button minimum: 80x32px
- Treeview row height: 25px
- Treeview padding: 5px左右

## Accessibility
- Logical tab order through all interactive elements
- Keyboard-only operation: all actions reachable without mouse
- Tier shown by **both** text label and color (never color alone)
- Minimum contrast 4.5:1 for all text/background combinations
- Scalable fonts: Ctrl+/- adjusts all sizes
- Focus rings on all focusable elements
- `esc` closes open dialogs/menus
- `F5` refreshes current view

## Drag-and-Drop
- CSV files can be dragged from OS file manager onto the "Open CSV" button/area
- Drop highlight: dashed rectangle with "Drop CSV here"
- On drop, same behavior as file dialog
- If OS doesn't support DnD (graceful fallback to dialog)
- Show progress during drop processing

## Empty States
- **No CSV loaded**: "Open a CSV file or generate demo data to begin"
- **No alerts**: "No proposed alerts. Verify data and thresholds."
- **No student data**: "Select a student from the table to view details."
- **No history**: "No alerts sent yet. Run alerts to generate history."
- Each empty state has a descriptive message and a primary action button.

## Charts
- **Tier Donut**: Slices for SAFE/WARNING/CRITICAL with counts and percentages
- **Overall % Histogram**: Bars per subject with count labels on top
- **Trend Line**: Line chart of overall % over dates with horizontal lines at 75% and 65%
- All charts: resize with window, maintain aspect ratio, text labels for values
- No chart relies on color alone to convey information

## Progress Indicator
- During file loading: determinate bar if total rows known, indeterminate if not
- Shows "Loading N rows from..."
- Cancel button appears if processing takes > 5s
- On cancel: current operation aborts, UI returns to idle state
- Last-load timestamp stored and displayed: "Last loaded: 2:34 PM"