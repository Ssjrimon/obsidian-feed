# OBSIDIAN OSINT feed refresh — 2027-01-01 morning (America/Chicago)

- Collector: 264 events; 63 of 66 sources returned items.
- First run returned items from 59 of 66 sources. The Guardian, BleepingComputer and ReliefWeb now serve their public RSS when requested with an identifying user agent. ReliefWeb Headlines falls back to ReliefWeb's public `updates/rss.xml?view=headlines` feed.
- Empty fetch results are now recorded with an error instead of appearing healthy.
- `collector/test_sources.py` tests current app feeds, collector feeds and candidate feeds for parsing, freshness and conditional requests. Candidates are not added to the published event collection.
- Still failing: Times of Israel (403), NHK World (404), NATO (404).
- Imagery: refreshed with public STAC catalogs, 30-day window, for four confirmed events. Each has a before scene; no after scene was available yet. Removed obsolete catalogs for regions with no current watch points.
- Weekly source-health note: skipped (Friday).
