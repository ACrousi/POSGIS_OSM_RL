-- [SQL 3] 陷阱題：學校與公園的空間交集
-- 資料量中等。如果 random_page_cost 設太低 (1.1)，Postgres 可能會堅持走索引 (Nested Loop)，
-- 但實際上因為資料分散，這時候做 Hash Join (Seq Scan) 反而更快。

WITH center AS (
    -- 隨機選一個學校作為中心點
    SELECT way FROM planet_osm_polygon WHERE amenity = 'school' ORDER BY osm_id DESC LIMIT 1
)
SELECT 
    s.name AS school_name,
    p.name AS park_name
FROM 
    planet_osm_polygon s,
    planet_osm_polygon p,
    center c
WHERE 
    s.amenity = 'school' 
    AND p.leisure = 'park'
    AND ST_Intersects(s.way, p.way) -- 空間交集
    -- 限制範圍在隨機學校周圍 40km x 40km
    AND s.way && ST_Expand(c.way, 20000);