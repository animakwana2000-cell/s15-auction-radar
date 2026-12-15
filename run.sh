#!/bin/zsh
# Hourly sweep step 1: scrape Yahoo! Auctions JP into ./site, then print the publish_files list.
# Run by the "s15-auction-radar-sweep" scheduled task, which then publishes ./site to the artifact.
set -u
DIR="$HOME/Documents/S15 Garage/auction-radar"
cd "$DIR" || exit 1
echo "=== $(date) ===" >> radar.log
/usr/bin/python3 scrape.py >> radar.log 2>&1 || { echo "SCRAPE FAILED (see radar.log)"; exit 1; }
tail -1 radar.log
/usr/bin/python3 -c "
import os,json
s='$DIR/site'
fs=['index.html','listings.json']+['thumbs/'+f for f in sorted(os.listdir(s+'/thumbs'))]
print(json.dumps([{'as':f,'path':s+'/'+f} for f in fs]))"
