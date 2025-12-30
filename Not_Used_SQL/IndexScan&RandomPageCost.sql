-- 測試優化 Index Scan 和 Random Page Cost
-- random_page_cost（設太高會不愛用索引）、effective_cache_size。
-- 邏輯： 為隨機選定區域內的每一棟建築物 找出距離最近的一家便利商店，並算出距離。

WITH center AS (
    -- 隨機選一個便利商店作為中心點
    SELECT way FROM planet_osm_point WHERE shop = 'convenience' ORDER BY osm_id DESC LIMIT 1
),
target_stores AS (
    -- 預先定義商店，減少干擾變因，專注在 I/O 成本測試
    SELECT osm_id, way, name
    FROM planet_osm_point
    WHERE shop = 'convenience'
    -- 移除特定字串比對，改成通用便利商店搜尋
)
SELECT 
    b.osm_id,
    s.nearest_store_name,
    s.distance_meters
FROM 
    planet_osm_polygon b,
    center c
-- 使用 LATERAL JOIN 強迫對每一列建築物進行子查詢 (這對 Random I/O 非常敏感)
CROSS JOIN LATERAL (
    SELECT 
        ts.name AS nearest_store_name, 
        ST_Distance(b.way, ts.way) AS distance_meters
    FROM target_stores ts
    -- <-> 是 PostGIS 的 kNN 運算符，它極度依賴 Index Scan
    ORDER BY b.way <-> ts.way
    LIMIT 1
) s
WHERE 
    b.building IS NOT NULL
    -- 縮小範圍：中心點周圍 1km x 1km (ST_Expand 500)
    AND b.way && ST_Expand(c.way, 500)
-- 限制計算數量
LIMIT 10;