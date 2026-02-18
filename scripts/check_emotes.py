# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb>=1.0"]
# ///
import re, duckdb
con = duckdb.connect("docs/data/beachhead.duckdb", read_only=True)
rows = con.execute("SELECT post FROM ibf_posts WHERE post LIKE '%<img%' LIMIT 10").fetchall()
for r in rows:
    imgs = re.findall(r'<img[^>]*>', r[0][:1000])
    for img in imgs[:5]:
        print(img)
    print('---')
