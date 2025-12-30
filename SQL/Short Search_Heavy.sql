-- [SQL 1 - Heavy] 中大範圍搜尋：都會區路網
-- 加重版：原本只有大安森林公園周邊 (2km寬)，現在擴大為 10km 寬
-- 資料量增加，測試在這種中型 Range Query 下，Parallel Scan 是否被正確啟動
WITH center AS (
    -- 隨機選一條主要道路作為中心
    SELECT way FROM planet_osm_line WHERE highway IN ('primary', 'trunk') ORDER BY osm_id DESC LIMIT 1
)
SELECT name, highway, ST_AsText(l.way)
FROM planet_osm_line l, center c
WHERE 
    -- 擴大範圍 (10km x 10km) -> ST_Expand 5000
    l.way && ST_Expand(c.way, 5000)
    AND l.highway IS NOT NULL;
