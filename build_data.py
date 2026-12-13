"""Builds businesses.parquet: Texas businesses with a phone, website and social profile (Overture Maps)."""
import duckdb

db = duckdb.connect()
db.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
release = db.execute("SELECT latest FROM 'https://stac.overturemaps.org/catalog.json'").fetchone()[0]
src = f"s3://overturemaps-us-west-2/release/{release}/theme=places/type=place/*"

db.execute(f"""
COPY (
  SELECT id, names.primary AS name,
         concat_ws(' ', basic_category, taxonomy.primary) AS category,
         addresses[1].locality AS city, websites[1] AS website, phones[1] AS phone,
         array_to_string(phones[2:4], ', ') AS alt_phones,
         array_to_string(emails, ', ') AS email,
         array_to_string(socials, ' ') AS socials
  FROM read_parquet('{src}')
  WHERE bbox.xmin BETWEEN -106.7 AND -93.5 AND bbox.ymin BETWEEN 25.8 AND 36.6
    AND addresses[1].country = 'US' AND addresses[1].region = 'TX'
    AND len(phones) > 0 AND len(websites) > 0 AND len(socials) > 0
    AND confidence >= 0.6
    AND coalesce(operating_status, 'open') <> 'permanently_closed'
) TO 'businesses.parquet' (FORMAT parquet, COMPRESSION zstd)
""")
print(release, db.execute("SELECT count(*) FROM 'businesses.parquet'").fetchone()[0], "businesses saved")
