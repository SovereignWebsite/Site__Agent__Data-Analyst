# Restart
1. bash tools/setup-signing.sh cl-1.data-analyst@SovereignWebsite.dinis <session url>; publish key if not live.
2. Read the brief: Site__Agent__Maestro__Claude__1 site/factory/dinis-cruz/cl-1/studio/estate-debrief-brief.md.
3. python3 -I tools/collect.py --fetch   (clones public sources into /tmp/claude-0/src, rebuilds data/).
4. Check data/excluded.md, commit, deliver to the cell's dev branch.
