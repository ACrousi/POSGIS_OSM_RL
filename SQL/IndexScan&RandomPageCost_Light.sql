-- 測試優化 Index Scan 和 Random Page Cost (Light Version)
-- random_page_cost（設太高會不愛用索引）、effective_cache_size。
-- 邏輯： 為隨機選定區域內的每一棟建築物 找出距離最近的一家便利商店，並算出距離。
-- 優化：縮小範圍至 2km x 2km，且 LIMIT 降至 5，大幅減少運算量。

WITH center AS (
    -- 隨機選一個便利商店作為中心點
    SELECT way FROM planet_osm_point WHERE shop = 'convenience' ORDER BY osm_id DESC LIMIT 1
),
target_stores AS (
    -- 預先定義商店 (通用化: 移除特定品牌過濾)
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
    center c -- Implicit cross join to get the center
-- 使用 LATERAL JOIN 強迫對每一列建築物進行子查詢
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
    -- 縮小範圍：中心點周圍 2km x 2km (ST_Expand 1000m)
    AND b.way && ST_Expand(c.way, 1000)
-- 限制計算數量
LIMIT 5;
