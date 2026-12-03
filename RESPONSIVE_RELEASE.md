# Responsive frontend update
Baseline: acceptance-rrg-fixed ZIP. Backend and acquisition unchanged.
Auto and Dashboard use equal columns, stacked below 768 CSS pixels. Focus and Expanded select one chart; Stacked shows all. Popovers contain selection and chart settings. Legends are opt-in; hover and shared highlights remain. Asset quilt sorts by class and subcategory, with a separate class column, not collapsible group headers. Pairwise benchmark traces are shown only for highlighted exposures in absolute mode; the main benchmark uses its own initial date, explicitly disclosed.

## Verification
17 passed, 1 skipped (navigation: missing PyArrow/Streamlit). CSS tests verify rule presence only, not actual browser rendering. AC21–25 and AC29–30 partial; AC26–28 not browser tested. Automatic mobile tab switching, viewport-height chart sizing, pinned/collapsible quilt hierarchy, full mobile filter drawer, and real-device verification remain outstanding. No deployment performed. Existing legacy snapshot and coverage issues are not fixed by this presentation release.

Deploy by replacing files from the ZIP while preserving repository history. Run dashboard UI regression workflow, then verify widths 320, 390, 768, 1024, 1366, 1920 and 2560 in browser responsive mode. Verify navigation, selection, resize persistence, no page overflow, chart readability, and touch interactions. Do not mark responsive acceptance criteria passed until browser evidence exists.
