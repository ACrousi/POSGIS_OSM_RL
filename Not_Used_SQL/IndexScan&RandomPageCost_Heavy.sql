-- [SQL 4 - Heavy] 索引掃描與隨機讀取壓力測試
-- 加重版：
-- 1. 移除 LIMIT 10：這將對所有符合條件的建築物進行 kNN 搜尋。
-- 2. 擴大範圍：隨機中心點外擴 10km (20km x 20km)。
-- 3. 這樣的查詢量會對 Random I/O 造成巨大壓力。

WITH center AS (
    -- 隨機選一個便利商店作為中心點
    SELECT way FROM planet_osm_point WHERE shop = 'convenience' ORDER BY osm_id DESC LIMIT 1
),
target_stores AS (
    SELECT osm_id, way, name
    FROM planet_osm_point
    WHERE shop = 'convenience'
)
SELECT 
    b.osm_id,
    s.nearest_store_name,
    s.distance_meters
FROM 
    planet_osm_polygon b,
    center c
CROSS JOIN LATERAL (
    SELECT 
        ts.name AS nearest_store_name, 
        ST_Distance(b.way, ts.way) AS distance_meters
    FROM target_stores ts
    ORDER BY b.way <-> ts.way
    LIMIT 1
) s
WHERE 
    b.building IS NOT NULL
    -- 擴大範圍至 20km x 20km (ST_Expand 10000)
    AND b.way && ST_Expand(c.way, 10000);
